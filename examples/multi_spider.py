"""Example: running multiple spiders concurrently with pyngine."""

import asyncio
import re
from urllib.parse import urljoin

from pyngine import (
    BaseSpider,
    CrawlEngine,
    Request,
    Response,
    Item,
    JsonExporter,
    CsvExporter,
)


class BooksSpider(BaseSpider):
    """Scrape book titles from books.toscrape.com."""

    name = "BooksSpider"
    allowed_domains = ["books.toscrape.com"]
    start_urls = ["https://books.toscrape.com/"]

    async def on_response(self, response: Response) -> Item | None:
        titles = re.findall(r'<h3><a href=".*?" title="(.*?)">', response.text)
        if titles:
            return Item(
                data={"books": titles},
                source_url=response.url,
                spider_name=self.name,
            )
        return None

    async def parse(self, response: Response) -> list[Request]:
        next_links = re.findall(
            r'<li class="next"><a href="(.*?)"', response.text
        )
        return [
            Request(url=urljoin(response.url, href))
            for href in next_links
        ]


class HackerNewsSpider(BaseSpider):
    """Scrape top stories from Hacker News (front page only)."""

    name = "HNSpider"
    allowed_domains = ["news.ycombinator.com"]
    start_urls = ["https://news.ycombinator.com/"]

    async def on_response(self, response: Response) -> Item | None:
        titles = re.findall(
            r'<span class="titleline"><a[^>]*>(.*?)</a>', response.text
        )
        if titles:
            return Item(
                data={"stories": titles[:10]},
                source_url=response.url,
                spider_name=self.name,
            )
        return None


async def main() -> None:
    engine = CrawlEngine(concurrency=5, rate_limit=3.0)
    engine.add_spider(BooksSpider())
    engine.add_spider(HackerNewsSpider())

    stats = await engine.run()
    print(f"Total items: {stats.items_scraped}")


if __name__ == "__main__":
    asyncio.run(main())
