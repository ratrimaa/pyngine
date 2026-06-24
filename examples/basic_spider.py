"""Example: basic single-site spider using pyngine."""

import asyncio
from pyngine import BaseSpider, CrawlEngine, Request, Response, Item, JsonExporter


class QuotesSpider(BaseSpider):
    """Scrape quotes from quotes.toscrape.com."""

    name = "QuotesSpider"
    allowed_domains = ["quotes.toscrape.com"]
    start_urls = ["https://quotes.toscrape.com/"]

    async def on_start(self) -> None:
        print(f"[{self.name}] Starting crawl...")
        await super().on_start()

    async def on_response(self, response: Response) -> Item | None:
        """Extract quotes from the page."""
        import re
        quotes = re.findall(
            r'<span class="text" itemprop="text">(.*?)</span>',
            response.text,
        )
        authors = re.findall(
            r'<small class="author" itemprop="author">(.*?)</small>',
            response.text,
        )

        for quote, author in zip(quotes, authors):
            return Item(
                data={"quote": quote, "author": author},
                source_url=response.url,
                spider_name=self.name,
            )
        return None

    async def parse(self, response: Response) -> list[Request]:
        """Follow pagination links."""
        import re
        next_links = re.findall(
            r'<li class="next"><a href="(.*?)">',
            response.text,
        )
        requests = []
        for href in next_links:
            from urllib.parse import urljoin
            url = urljoin(response.url, href)
            if self.is_allowed_domain(url):
                requests.append(Request(url=url))
        return requests

    async def on_complete(self) -> None:
        print(f"[{self.name}] Crawl complete!")
        await super().on_complete()


async def main() -> None:
    exporter = JsonExporter("quotes.jsonl")
    engine = CrawlEngine(
        concurrency=5,
        rate_limit=2.0,
        exporters=[exporter],
    )
    engine.add_spider(QuotesSpider())
    stats = await engine.run()
    print(f"Scraped {stats.items_scraped} items in {stats.elapsed:.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
