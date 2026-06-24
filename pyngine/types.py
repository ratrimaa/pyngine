"""Type definitions, dataclasses, enums, and protocols for pyngine."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import (
    Any,
    AsyncIterator,
    Callable,
    Coroutine,
    Dict,
    List,
    Optional,
    Protocol,
    Sequence,
    Union,
)
from multidict import CIMultiDictProxy


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class HttpMethod(Enum):
    """HTTP method enumeration."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    HEAD = "HEAD"
    PATCH = "PATCH"


class SpiderState(Enum):
    """Lifecycle state of a spider."""
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    STOPPED = auto()
    ERROR = auto()


class ExportFormat(Enum):
    """Supported export formats."""
    JSON = "json"
    CSV = "csv"
    SQLITE = "sqlite"


# ---------------------------------------------------------------------------
# Descriptors for validation
# ---------------------------------------------------------------------------

class PositiveInt:
    """Descriptor that validates a value is a positive integer."""

    def __init__(self, name: str = "") -> None:
        self.name = name

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __get__(self, obj: Any, objtype: type) -> int:
        if obj is None:
            return self  # type: ignore[return-value]
        return obj.__dict__.get(self.name, 0)

    def __set__(self, obj: Any, value: int) -> None:
        if not isinstance(value, int) or value <= 0:
            raise ValueError(f"{self.name} must be a positive integer, got {value!r}")
        obj.__dict__[self.name] = value


class BoundedFloat:
    """Descriptor that validates a float within [lo, hi]."""

    def __init__(self, name: str = "", lo: float = 0.0, hi: float = 1.0) -> None:
        self.name = name
        self.lo = lo
        self.hi = hi

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __get__(self, obj: Any, objtype: type) -> float:
        if obj is None:
            return self  # type: ignore[return-value]
        return obj.__dict__.get(self.name, self.lo)

    def __set__(self, obj: Any, value: float) -> None:
        if not isinstance(value, (int, float)) or not (self.lo <= value <= self.hi):
            raise ValueError(
                f"{self.name} must be between {self.lo} and {self.hi}, got {value!r}"
            )
        obj.__dict__[self.name] = float(value)


# ---------------------------------------------------------------------------
# Protocols (duck typing)
# ---------------------------------------------------------------------------

class SupportsExport(Protocol):
    """Protocol for result exporters."""

    async def open(self) -> None: ...

    async def write(self, item: Dict[str, Any]) -> None: ...

    async def close(self) -> None: ...


class SupportsMiddleware(Protocol):
    """Protocol for middleware components."""

    async def process_request(self, request: "Request") -> "Request": ...

    async def process_response(self, response: "Response") -> "Response": ...


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class Request:
    """Represents an HTTP request."""

    url: str
    method: HttpMethod = HttpMethod.GET
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[bytes] = None
    meta: Dict[str, Any] = field(default_factory=dict)
    callback: Optional[str] = None
    errback: Optional[str] = None
    priority: int = 0
    dont_filter: bool = False
    created_at: float = field(default_factory=time.monotonic)


@dataclass(slots=True)
class Response:
    """Represents an HTTP response."""

    url: str
    status: int
    headers: Dict[str, str]
    body: bytes
    text: str
    request: Optional[Request] = None
    meta: Dict[str, Any] = field(default_factory=dict)
    elapsed: float = 0.0

    @property
    def ok(self) -> bool:
        """Return True if status is 2xx."""
        return 200 <= self.status < 300

    def __post_init__(self) -> None:
        if self.meta is None:
            self.meta = {}


@dataclass
class CrawlStats:
    """Statistics for a crawl run."""
    requests_made: int = 0
    responses_ok: int = 0
    responses_error: int = 0
    items_scraped: int = 0
    bytes_downloaded: int = 0
    start_time: float = field(default_factory=time.monotonic)
    _errors: List[str] = field(default_factory=list)

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self.start_time

    @property
    def requests_per_second(self) -> float:
        e = self.elapsed
        return self.requests_made / e if e > 0 else 0.0


@dataclass
class ProxyInfo:
    """Information about a proxy server."""
    url: str
    username: Optional[str] = None
    password: Optional[str] = None
    is_healthy: bool = True
    fail_count: int = 0
    last_used: float = 0.0
    latency: float = 0.0

    def __post_init__(self) -> None:
        if not self.url.startswith(("http://", "https://", "socks")):
            raise ValueError(f"Invalid proxy URL: {self.url}")


@dataclass
class Item:
    """Generic scraped item."""
    data: Dict[str, Any] = field(default_factory=dict)
    source_url: str = ""
    spider_name: str = ""
    scraped_at: float = field(default_factory=time.monotonic)
