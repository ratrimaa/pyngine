# 🕷️ pyngine

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Async](https://img.shields.io/badge/async-asyncio-orange.svg)](https://docs.python.org/3/library/asyncio.html)

**Lightweight async web scraping/crawling framework for Python.**

Built with `aiohttp` for high-performance concurrent crawling, featuring rate limiting, proxy rotation, bloom-filter deduplication, robots.txt compliance, and a Rich-powered CLI.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔄 Async HTTP Engine | `aiohttp` with connection pooling |
| ⏱️ Rate Limiter | Per-domain token bucket algorithm |
| 🔀 Proxy Rotation | Round-robin with health checking |
| 🔁 Retry | Exponential backoff with configurable retries |
| 🔌 Middleware Pipeline | Request/response interceptors |
| 🕸️ Spider ABC | Lifecycle hooks with auto-registry metaclass |
| 📦 Result Pipeline | Export to JSON Lines, CSV, SQLite |
| 🔗 Link Extractor | URL normalization and dedup |
| 🤖 robots.txt | Automatic compliance checking |
| 📊 CLI | Rich progress bars and statistics tables |
| 🌸 Bloom Filter | Space-efficient URL deduplication |
| ⚡ Concurrent Workers | Configurable worker pool |
| 🛑 Graceful Shutdown | SIGINT/SIGTERM signal handling |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      CLI (cli.py)                       │
├─────────────────────────────────────────────────────────┤
│                   CrawlEngine (engine.py)               │
│  ┌──────────┐  ┌──────────┐  ┌───────────────────────┐ │
│  │ Scheduler│  │ Workers  │  │   Signal Handler      │ │
│  │  Queue   │  │ (N coro) │  │  SIGINT / SIGTERM     │ │
│  └────┬─────┘  └────┬─────┘  └───────────────────────┘ │
│       │              │                                   │
│  ┌────▼──────────────▼──────────────────────────────┐   │
│  │              Middleware Pipeline                  │   │
│  │   Request ──► [UA] [Custom] ──► Response         │   │
│  └────┬─────────────────────────────────────────┬───┘   │
│       │                                         │       │
│  ┌────▼─────────┐  ┌──────────┐  ┌─────────────▼─────┐ │
│  │ Rate Limiter │  │  Proxy   │  │   Bloom Filter    │ │
│  │ Token Bucket │  │ Rotator  │  │   (dedup)         │ │
│  └────┬─────────┘  └────┬─────┘  └───────────────────┘ │
│       │                 │                                │
│  ┌────▼─────────────────▼──────────────────────────┐    │
│  │           AsyncHttpClient (aiohttp)              │    │
│  │        Connection Pool + Retry + Backoff         │    │
│  └────┬────────────────────────────────────────────┘    │
│       │                                                  │
│  ┌────▼─────────┐  ┌──────────┐  ┌───────────────────┐ │
│  │   Spider     │  │ robots   │  │  Link Extractor   │ │
│  │  (ABC/meta)  │  │ checker  │  │  (normalization)  │ │
│  └────┬─────────┘  └──────────┘  └───────────────────┘ │
│       │                                                  │
│  ┌────▼──────────────────────────────────────────────┐  │
│  │             Result Pipeline                       │  │
│  │    JSON Lines  │  CSV  │  SQLite                  │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Install

```bash
pip install -e .
```

### Write a Spider

```python
import asyncio
import re
from pyngine import BaseSpider, CrawlEngine, Request, Response, Item, JsonExporter


class QuotesSpider(BaseSpider):
    name = "QuotesSpider"
    allowed_domains = ["quotes.toscrape.com"]
    start_urls = ["https://quotes.toscrape.com/"]

    async def on_response(self, response: Response) -> Item | None:
        quotes = re.findall(r'<span class="text" itemprop="text">(.*?)</span>', response.text)
        authors = re.findall(r'<small class="author" itemprop="author">(.*?)</small>', response.text)
        for quote, author in zip(quotes, authors):
            return Item(data={"quote": quote, "author": author}, source_url=response.url)
        return None

    async def parse(self, response: Response) -> list[Request]:
        next_links = re.findall(r'<li class="next"><a href="(.*?)"', response.text)
        from urllib.parse import urljoin
        return [Request(url=urljoin(response.url, h)) for h in next_links]


async def main():
    engine = CrawlEngine(concurrency=5, rate_limit=2.0)
    engine.add_exporter(JsonExporter("quotes.jsonl"))
    engine.add_spider(QuotesSpider())
    stats = await engine.run()
    print(f"Scraped {stats.items_scraped} items")

asyncio.run(main())
```

### Use the CLI

```bash
# List registered spiders
pyngine list

# Run a spider
pyngine run QuotesSpider -c 10 -r 5 --export json -o results
```

---

## 🧩 Advanced Python Concepts Demonstrated

| Concept | Where |
|---------|-------|
| `asyncio` + async context managers | `engine.py`, `http.py`, `pipeline.py` |
| Abstract Base Classes (ABC) | `spider.py`, `middleware.py`, `pipeline.py` |
| Dataclasses with `__post_init__` | `types.py` (`Response`, `ProxyInfo`) |
| Descriptors for validation | `types.py` (`PositiveInt`, `BoundedFloat`) |
| Decorators (`@retry`) | `retry.py` |
| Type hints throughout | All modules |
| Generators for streaming | `pipeline.py` (`chunked()`) |
| Metaclass for registry | `spider.py` (`SpiderRegistry`) |
| `__slots__` | `bloom.py`, `rate_limiter.py`, `http.py`, etc. |
| `contextlib` | `engine.py` (`asynccontextmanager`) |
| `weakref` cache | `robots.py` |
| `Enum` | `types.py` (`HttpMethod`, `SpiderState`, `ExportFormat`) |
| `Protocol` (duck typing) | `types.py` (`SupportsExport`, `SupportsMiddleware`) |

---

## 📁 Project Structure

```
pyngine/
├── pyngine/
│   ├── __init__.py         # Public API exports
│   ├── engine.py           # CrawlEngine — main orchestrator
│   ├── spider.py           # BaseSpider ABC + metaclass registry
│   ├── http.py             # AsyncHttpClient with connection pool
│   ├── rate_limiter.py     # Token bucket rate limiter
│   ├── proxy.py            # ProxyRotator with health checks
│   ├── retry.py            # Retry decorator with backoff
│   ├── middleware.py        # Middleware pipeline
│   ├── pipeline.py         # Result exporters (JSON, CSV, SQLite)
│   ├── link_extractor.py   # URL extraction and normalization
│   ├── robots.py           # robots.txt checker
│   ├── bloom.py            # Bloom filter for dedup
│   ├── types.py            # Type definitions (dataclasses, enums, protocols)
│   └── cli.py              # CLI with Rich progress
├── examples/
│   ├── basic_spider.py     # Single-site scraping example
│   └── multi_spider.py     # Multiple concurrent spiders
├── tests/
│   ├── test_bloom.py
│   ├── test_rate_limiter.py
│   └── test_types.py
├── setup.py
├── requirements.txt
└── README.md
```

---

## 🧪 Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

Built with [aiohttp](https://docs.aiohttp.org/) and [Rich](https://rich.readthedocs.io/).
