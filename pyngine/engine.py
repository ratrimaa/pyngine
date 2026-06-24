"""CrawlEngine — main orchestrator that ties everything together."""

from __future__ import annotations

import asyncio
import logging
import signal
from contextlib import asynccontextmanager, suppress
from typing import Any, AsyncIterator, Dict, List, Optional, Type

from .bloom import BloomFilter
from .http import AsyncHttpClient
from .link_extractor import extract_links, normalise_url
from .middleware import MiddlewarePipeline, UserAgentMiddleware
from .pipeline import BaseExporter, JsonExporter
from .proxy import ProxyRotator
from .rate_limiter import RateLimiter
from .robots import can_fetch
from .spider import BaseSpider
from .types import CrawlStats, Item, ProxyInfo, Request, Response, SpiderState

logger = logging.getLogger(__name__)


class CrawlEngine:
    """Async crawl engine that orchestrates spiders, requests, and results.

    Args:
        concurrency: Maximum concurrent workers.
        rate_limit: Requests per second per domain.
        proxies: Optional list of proxy URLs.
        bloom_capacity: Expected URL count for dedup bloom filter.
        user_agent: User-Agent string.
        respect_robots: Whether to honour robots.txt.
        exporters: Result exporters (defaults to JSON stdout).
    """

    def __init__(
        self,
        concurrency: int = 10,
        rate_limit: float = 10.0,
        proxies: Optional[List[str]] = None,
        bloom_capacity: int = 1_000_000,
        user_agent: str = "pyngine/0.1.0",
        respect_robots: bool = True,
        exporters: Optional[List[BaseExporter]] = None,
    ) -> None:
        self._concurrency = concurrency
        self._rate_limiter = RateLimiter(rate=rate_limit)
        self._bloom = BloomFilter(expected_items=bloom_capacity)
        self._user_agent = user_agent
        self._respect_robots = respect_robots
        self._stats = CrawlStats()

        # Proxy rotation
        self._proxy_rotator: Optional[ProxyRotator] = None
        if proxies:
            proxy_infos = [ProxyInfo(url=p) for p in proxies]
            self._proxy_rotator = ProxyRotator(proxy_infos)

        # HTTP client
        self._http = AsyncHttpClient()

        # Middleware
        self._middleware = MiddlewarePipeline([UserAgentMiddleware(user_agent)])

        # Exporters
        self._exporters: List[BaseExporter] = exporters or []

        # Internal queues / state
        self._request_queue: asyncio.Queue[Optional[Request]] = asyncio.Queue()
        self._spiders: List[BaseSpider] = []
        self._shutdown_event = asyncio.Event()
        self._active_tasks: int = 0

    # --- Public API ---

    def add_spider(self, spider: BaseSpider) -> None:
        """Register a spider with the engine."""
        self._spiders.append(spider)

    def add_exporter(self, exporter: BaseExporter) -> None:
        """Register a result exporter."""
        self._exporters.append(exporter)

    @property
    def stats(self) -> CrawlStats:
        """Return current crawl statistics."""
        return self._stats

    async def run(self) -> CrawlStats:
        """Run all registered spiders until completion or shutdown.

        Returns:
            Final crawl statistics.
        """
        # Install signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._handle_signal, sig)

        # Open resources
        await self._http.open()
        for exp in self._exporters:
            await exp.open()

        try:
            # Kick off spiders
            for spider in self._spiders:
                await spider.on_start()
                for req in spider.start_requests():
                    await self._enqueue(req)

            # Spawn workers
            workers = [
                asyncio.create_task(self._worker(i))
                for i in range(self._concurrency)
            ]

            # Wait for queue to drain or shutdown
            await self._request_queue.join()

            # Signal workers to stop
            for _ in workers:
                await self._request_queue.put(None)
            await asyncio.gather(*workers, return_exceptions=True)

            # Notify spiders
            for spider in self._spiders:
                await spider.on_complete()

        finally:
            for exp in self._exporters:
                await exp.close()
            await self._http.close()

        return self._stats

    # --- Internal ---

    def _handle_signal(self, sig: signal.Signals) -> None:
        logger.warning("Received %s — shutting down gracefully", sig.name)
        self._shutdown_event.set()

    async def _enqueue(self, request: Request) -> None:
        """Enqueue a request if not duplicate."""
        if not request.dont_filter:
            normalised = normalise_url(request.url)
            if normalised in self._bloom:
                return
            self._bloom.add(normalised)

        if self._respect_robots:
            allowed = await can_fetch(request.url, self._user_agent, self._http._session)
            if not allowed:
                logger.debug("Blocked by robots.txt: %s", request.url)
                return

        await self._request_queue.put(request)

    async def _worker(self, worker_id: int) -> None:
        """Worker coroutine that processes requests from the queue."""
        while not self._shutdown_event.is_set():
            try:
                request = await asyncio.wait_for(
                    self._request_queue.get(), timeout=0.5
                )
            except asyncio.TimeoutError:
                continue

            if request is None:
                self._request_queue.task_done()
                break

            try:
                await self._rate_limiter.acquire(request.url)

                # Get proxy
                proxy_url: Optional[str] = None
                if self._proxy_rotator:
                    proxy = self._proxy_rotator.next()
                    proxy_url = proxy.url if proxy else None

                # Process request through middleware
                request = await self._middleware.process_request(request)

                # Fetch
                response = await self._http.fetch(request, proxy=proxy_url)
                self._stats.requests_made += 1
                self._stats.bytes_downloaded += len(response.body)

                if response.ok:
                    self._stats.responses_ok += 1
                    # Process response through middleware
                    response = await self._middleware.process_response(response)
                    # Dispatch to spider
                    await self._dispatch_response(response)
                else:
                    self._stats.responses_error += 1
                    logger.warning("HTTP %d for %s", response.status, response.url)

                if self._proxy_rotator and proxy:
                    self._proxy_rotator.report_success(proxy)

            except Exception as exc:
                self._stats.responses_error += 1
                self._stats._errors.append(str(exc))
                if self._proxy_rotator and proxy:
                    self._proxy_rotator.report_failure(proxy)
                for spider in self._spiders:
                    await spider.on_error(request, exc)
            finally:
                self._request_queue.task_done()

    async def _dispatch_response(self, response: Response) -> None:
        """Route *response* to the owning spider."""
        for spider in self._spiders:
            if spider.is_allowed_domain(response.url):
                item = await spider.on_response(response)
                if item:
                    await self._export_item(item)
                # Follow-up requests
                follow_ups = await spider.parse(response)
                for req in follow_ups:
                    await self._enqueue(req)

    async def _export_item(self, item: Item) -> None:
        """Write *item* to all registered exporters."""
        self._stats.items_scraped += 1
        for exp in self._exporters:
            await exp.write(item)


# ---------------------------------------------------------------------------
# Convenience context manager
# ---------------------------------------------------------------------------

@asynccontextmanager
async def create_engine(**kwargs: Any) -> AsyncIterator[CrawlEngine]:
    """Create and yield a :class:`CrawlEngine` as an async context manager.

    Usage::

        async with create_engine(concurrency=20) as engine:
            engine.add_spider(MySpider())
            stats = await engine.run()
    """
    engine = CrawlEngine(**kwargs)
    yield engine
