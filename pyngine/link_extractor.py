"""URL extraction and normalisation utilities."""

from __future__ import annotations

import re
from typing import List, Optional, Set
from urllib.parse import urljoin, urlparse, urlunparse, parse_qs, urlencode

from .types import Response

_LINK_RE = re.compile(
    r"""(?:href|src|action)\s*=\s*["']([^"'#][^"']*?)["']""",
    re.IGNORECASE,
)

_EXTS_TO_SKIP = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".eot",
    ".pdf", ".zip", ".tar", ".gz", ".mp3", ".mp4",
})


def normalise_url(url: str) -> str:
    """Normalise *url* — lowercase scheme/host, strip fragments, sort query."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower().rstrip(".")
    path = parsed.path or "/"

    # Remove default ports
    if (scheme == "http" and netloc.endswith(":80")) or (
        scheme == "https" and netloc.endswith(":443")
    ):
        netloc = netloc.rsplit(":", 1)[0]

    # Sort query params for canonical form
    qs = urlencode(sorted(parse_qs(parsed.query, keep_blank_values=True).items()))
    return urlunparse((scheme, netloc, path, "", qs, ""))


def extract_links(response: Response) -> List[str]:
    """Extract and normalise all links from *response*'s text body.

    Args:
        response: A pyngine Response.

    Returns:
        Deduplicated list of absolute URLs.
    """
    base = response.url
    found: Set[str] = set()

    for match in _LINK_RE.finditer(response.text):
        href = match.group(1).strip()
        abs_url = urljoin(base, href)
        parsed = urlparse(abs_url)

        # Only http(s)
        if parsed.scheme not in ("http", "https"):
            continue

        # Skip binary-like extensions
        path_lower = parsed.path.lower()
        if any(path_lower.endswith(ext) for ext in _EXTS_TO_SKIP):
            continue

        normalised = normalise_url(abs_url)
        found.add(normalised)

    return list(found)
