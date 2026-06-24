"""robots.txt compliance checker with in-memory caching."""

from __future__ import annotations

import asyncio
import logging
import time
import weakref
from typing import Dict, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import aiohttp

logger = logging.getLogger(__name__)

# Weak-value cache so entries can be GC'd when no longer referenced
_robots_cache: weakref.WeakValueDictionary[str, "CachedRobots"] = (
    weakref.WeakValueDictionary()
)

_CACHE_TTL = 3600  # seconds


class CachedRobots:
    """Cache wrapper around ``RobotFileParser``."""

    __slots__ = ("parser", "fetched_at")

    def __init__(self, parser: RobotFileParser, fetched_at: float) -> None:
        self.parser = parser
        self.fetched_at = fetched_at

    @property
    def expired(self) -> bool:
        return (time.monotonic() - self.fetched_at) > _CACHE_TTL


async def _fetch_robots_txt(
    session: aiohttp.ClientSession, domain_url: str
) -> RobotFileParser:
    """Fetch and parse robots.txt for *domain_url*."""
    robots_url = domain_url.rstrip("/") + "/robots.txt"
    parser = RobotFileParser()
    try:
        async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status == 200:
                text = await resp.text()
                parser.parse(text.splitlines())
            else:
                # Allow everything if robots.txt not found
                parser.allow_all = True
    except Exception:
        logger.debug("Could not fetch robots.txt for %s, allowing all", domain_url)
        parser.allow_all = True
    return parser


async def can_fetch(
    url: str,
    user_agent: str = "*",
    session: Optional[aiohttp.ClientSession] = None,
) -> bool:
    """Check whether *url* is allowed by robots.txt.

    Results are cached in a ``WeakValueDictionary``.

    Args:
        url: The URL to check.
        user_agent: User-agent string to identify as.
        session: Optional aiohttp session (one is created if absent).

    Returns:
        True if crawling is allowed.
    """
    parsed = urlparse(url)
    domain_url = f"{parsed.scheme}://{parsed.netloc}"
    cache_key = domain_url

    cached = _robots_cache.get(cache_key)
    if cached is None or cached.expired:
        own_session = session is None
        if own_session:
            session = aiohttp.ClientSession()
        try:
            parser = await _fetch_robots_txt(session, domain_url)  # type: ignore[arg-type]
            cached = CachedRobots(parser, time.monotonic())
            _robots_cache[cache_key] = cached
        finally:
            if own_session and session:
                await session.close()

    return cached.parser.can_fetch(user_agent, url)
