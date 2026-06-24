"""pyngine — lightweight async web scraping/crawling framework."""

__version__ = "0.1.0"
__author__ = "ratrima"

from .types import Request, Response, Item, CrawlStats, HttpMethod, ExportFormat
from .spider import BaseSpider
from .engine import CrawlEngine, create_engine
from .bloom import BloomFilter
from .rate_limiter import RateLimiter
from .proxy import ProxyRotator
from .middleware import MiddlewarePipeline, BaseMiddleware
from .pipeline import JsonExporter, CsvExporter, SqliteExporter, create_exporter
from .link_extractor import extract_links, normalise_url
from .robots import can_fetch

__all__ = [
    "__version__",
    "Request", "Response", "Item", "CrawlStats", "HttpMethod", "ExportFormat",
    "BaseSpider",
    "CrawlEngine", "create_engine",
    "BloomFilter",
    "RateLimiter",
    "ProxyRotator",
    "MiddlewarePipeline", "BaseMiddleware",
    "JsonExporter", "CsvExporter", "SqliteExporter", "create_exporter",
    "extract_links", "normalise_url",
    "can_fetch",
]
