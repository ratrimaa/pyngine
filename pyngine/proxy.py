"""Proxy rotation with health checking."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import List, Optional

from .types import ProxyInfo

logger = logging.getLogger(__name__)


class ProxyRotator:
    """Round-robin proxy rotator with health tracking.

    Args:
        proxies: List of ProxyInfo objects.
        max_failures: Failures before marking unhealthy.
        cooldown: Seconds before retrying an unhealthy proxy.
    """

    __slots__ = ("_proxies", "_max_failures", "_cooldown", "_index")

    def __init__(
        self,
        proxies: List[ProxyInfo],
        max_failures: int = 3,
        cooldown: float = 60.0,
    ) -> None:
        self._proxies = proxies
        self._max_failures = max_failures
        self._cooldown = cooldown
        self._index = 0

    def next(self) -> Optional[ProxyInfo]:
        """Return the next healthy proxy, or None if none available."""
        if not self._proxies:
            return None

        now = time.monotonic()
        n = len(self._proxies)
        for _ in range(n):
            proxy = self._proxies[self._index % n]
            self._index += 1

            # Re-enable proxies whose cooldown expired
            if not proxy.is_healthy and (now - proxy.last_used) > self._cooldown:
                proxy.is_healthy = True
                proxy.fail_count = 0

            if proxy.is_healthy:
                proxy.last_used = now
                return proxy

        logger.warning("All proxies unhealthy")
        return None

    def report_failure(self, proxy: ProxyInfo) -> None:
        """Record a failure for *proxy*."""
        proxy.fail_count += 1
        if proxy.fail_count >= self._max_failures:
            proxy.is_healthy = False
            proxy.last_used = time.monotonic()
            logger.warning("Proxy %s marked unhealthy", proxy.url)

    def report_success(self, proxy: ProxyInfo) -> None:
        """Record a successful use of *proxy*."""
        proxy.fail_count = 0
        proxy.is_healthy = True
