"""Async HTTP client with connection pooling via aiohttp."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, Optional

import aiohttp

from .types import HttpMethod, Request, Response
from .retry import retry

logger = logging.getLogger(__name__)


class AsyncHttpClient:
    """Lightweight async HTTP client wrapping ``aiohttp.ClientSession``.

    Manages a shared connection pool and converts between pyngine's
    ``Request``/``Response`` types and aiohttp's native objects.

    Args:
        timeout: Per-request timeout in seconds.
        max_connections: Global connection pool limit.
        max_per_host: Per-host connection limit.
    """

    __slots__ = ("_timeout", "_max_connections", "_max_per_host", "_session")

    def __init__(
        self,
        timeout: float = 30.0,
        max_connections: int = 100,
        max_per_host: int = 10,
    ) -> None:
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._max_connections = max_connections
        self._max_per_host = max_per_host
        self._session: Optional[aiohttp.ClientSession] = None

    async def open(self) -> None:
        """Create the underlying aiohttp session."""
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(
                limit=self._max_connections,
                limit_per_host=self._max_per_host,
            )
            self._session = aiohttp.ClientSession(
                timeout=self._timeout,
                connector=connector,
            )

    async def close(self) -> None:
        """Close the underlying aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    async def __aenter__(self) -> "AsyncHttpClient":
        await self.open()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    @retry(max_retries=3, base_delay=1.0)
    async def fetch(
        self,
        request: Request,
        proxy: Optional[str] = None,
    ) -> Response:
        """Execute *request* and return a pyngine ``Response``.

        Args:
            request: The request to execute.
            proxy: Optional proxy URL.

        Returns:
            A ``Response`` dataclass.

        Raises:
            aiohttp.ClientError: On network errors after retries.
        """
        if self._session is None:
            await self.open()
        assert self._session is not None

        t0 = time.monotonic()
        async with self._session.request(
            method=request.method.value,
            url=request.url,
            headers=request.headers or None,
            data=request.body,
            proxy=proxy,
            allow_redirects=True,
        ) as resp:
            body = await resp.read()
            text = body.decode(resp.charset or "utf-8", errors="replace")
            elapsed = time.monotonic() - t0

            headers = dict(resp.headers)
            return Response(
                url=str(resp.url),
                status=resp.status,
                headers=headers,
                body=body,
                text=text,
                request=request,
                meta=request.meta.copy(),
                elapsed=elapsed,
            )
