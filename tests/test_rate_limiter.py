"""Tests for the TokenBucket and RateLimiter."""

import asyncio
import time
import pytest
from pyngine.rate_limiter import TokenBucket, RateLimiter


class TestTokenBucket:
    @pytest.mark.asyncio
    async def test_acquire_burst(self) -> None:
        """Should allow burst tokens without delay."""
        bucket = TokenBucket(rate=100, burst=5)
        t0 = time.monotonic()
        for _ in range(5):
            await bucket.acquire()
        elapsed = time.monotonic() - t0
        assert elapsed < 0.5  # should be near-instant

    @pytest.mark.asyncio
    async def test_rate_limiting(self) -> None:
        """Should throttle beyond burst."""
        bucket = TokenBucket(rate=2, burst=1)  # 2/sec, burst 1
        await bucket.acquire()  # instant
        t0 = time.monotonic()
        await bucket.acquire()  # must wait ~0.5s
        elapsed = time.monotonic() - t0
        assert elapsed >= 0.3


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_per_domain(self) -> None:
        """Different domains should not block each other."""
        limiter = RateLimiter(rate=100, burst=10)
        await limiter.acquire("http://a.com/page1")
        await limiter.acquire("http://b.com/page1")  # should not block

    def test_invalid_bucket(self) -> None:
        with pytest.raises(ValueError):
            TokenBucket(rate=-1, burst=1)
