"""BaseSpider abstract class with metaclass registry."""

from __future__ import annotations

import abc
import logging
from typing import Any, ClassVar, Dict, List, Optional, Type

from .types import Request, Response, Item, SpiderState

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Metaclass that auto-registers spider subclasses
# ---------------------------------------------------------------------------

class SpiderRegistry(type(abc.ABC)):
    """Metaclass that collects every ``BaseSpider`` subclass into a registry."""

    _registry: ClassVar[Dict[str, Type["BaseSpider"]]] = {}

    def __init__(cls, name: str, bases: tuple, namespace: dict) -> None:  # type: ignore[override]
        super().__init__(name, bases, namespace)
        if name != "BaseSpider":
            SpiderRegistry._registry[name] = cls  # type: ignore[assignment]

    @classmethod
    def get_registry(mcs) -> Dict[str, Type["BaseSpider"]]:
        """Return a copy of the spider registry."""
        return dict(mcs._registry)


class BaseSpider(abc.ABC, metaclass=SpiderRegistry):
    """Abstract base class for all spiders.

    Subclass and implement at least :meth:`start_requests` and/or
    :meth:`parse`.  Lifecycle hooks are called by the engine:

    * :meth:`on_start`   — before crawling begins
    * :meth:`on_response` — for every successful response
    * :meth:`on_error`   — for every failed request
    * :meth:`on_complete` — after all requests are done
    """

    # Override in subclasses
    name: ClassVar[str] = "base"
    allowed_domains: ClassVar[List[str]] = []
    start_urls: ClassVar[List[str]] = []

    __slots__ = ("state", "_stats")

    def __init__(self) -> None:
        self.state: SpiderState = SpiderState.IDLE
        self._stats: Dict[str, Any] = {}

    # --- Lifecycle hooks (override as needed) ---

    async def on_start(self) -> None:
        """Called once before crawling starts."""
        self.state = SpiderState.RUNNING

    async def on_response(self, response: Response) -> Optional[Item]:
        """Called for every successful response. Return an Item or None."""
        return None

    async def on_error(self, request: Request, error: Exception) -> None:
        """Called when a request fails."""
        logger.error("Error fetching %s: %s", request.url, error)

    async def on_complete(self) -> None:
        """Called after all requests have been processed."""
        self.state = SpiderState.STOPPED

    # --- Abstract / override ---

    def start_requests(self) -> List[Request]:
        """Return the initial list of seed requests."""
        return [Request(url=url) for url in self.start_urls]

    async def parse(self, response: Response) -> List[Request]:
        """Parse *response* and return follow-up requests (and/or call on_response)."""
        return []

    # --- Utility ---

    def is_allowed_domain(self, url: str) -> bool:
        """Check if *url*'s domain is in ``allowed_domains``."""
        if not self.allowed_domains:
            return True
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
        return any(domain.endswith(d) for d in self.allowed_domains)
