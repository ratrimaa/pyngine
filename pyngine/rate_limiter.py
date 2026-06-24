"""Per-domain token-bucket rate limiter."""

from __future__ import annotations

import asyncio
import time
from typing import Dict
from urllib.parse import urlparse


class TokenBucket:
    """Async token-bucket for a single domain.

    Args:
        rate: Tokens added per second.
        burst: Maximum burst size.
    """

    __slots__ = ("_rate", "_burst", "_tokens", "_last_refill", "_lock")

    def __init__(self, rate: float, burst: int) -> None:
        if rate <= 0:
            raise ValueError(f"rate must be positive, got {rate!r}")
        if burst <= 0:
            raise ValueError(f"burst must be positive, got {burst!r}")
        self._rate = rate
        self._burst = burst
        self._tokens = float(burst)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
        self._last_refill = now

    async def acquire(self) -> None:
        """Wait until a token is available, then consume it."""
        while True:
            async with self._lock:
                self._refill()
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
            await asyncio.sleep(0.05)


class RateLimiter:
    """Per-domain rate limiter using token buckets.

    Args:
        rate: Requests per second per domain.
        burst: Maximum burst per domain.
    """

    __slots__ = ("_rate", "_burst", "_buckets")

    def __init__(self, rate: float = 10.0, burst: int = 20) -> None:
        self._rate = rate
        self._burst = burst
        self._buckets: Dict[str, TokenBucket] = {}

    def _get_bucket(self, url: str) -> TokenBucket:
        domain = urlparse(url).netloc
        if domain not in self._buckets:
            self._buckets[domain] = TokenBucket(self._rate, self._burst)
        return self._buckets[domain]

    async def acquire(self, url: str) -> None:
        """Wait for rate-limit clearance for *url*'s domain."""
        await self._get_bucket(url).acquire()
