"""CLI interface using Rich for progress display."""

from __future__ import annotations

import argparse
import asyncio
import importlib
import sys
import time
from typing import List, Optional

try:
    from rich.console import Console
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
    from rich.table import Table
    from rich.panel import Panel
    from rich import print as rprint
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

from .engine import CrawlEngine, create_engine
from .pipeline import JsonExporter, CsvExporter, SqliteExporter
from .spider import BaseSpider, SpiderRegistry
from .types import CrawlStats, ExportFormat


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pyngine",
        description="pyngine — lightweight async web crawling framework",
    )
    sub = parser.add_subparsers(dest="command", help="Available commands")

    # --- run ---
    run_p = sub.add_parser("run", help="Run a spider")
    run_p.add_argument("spider", help="Spider class name (e.g. MySpider)")
    run_p.add_argument("-c", "--concurrency", type=int, default=10)
    run_p.add_argument("-r", "--rate-limit", type=float, default=10.0)
    run_p.add_argument("--proxies", nargs="*", default=None)
    run_p.add_argument("--export", choices=["json", "csv", "sqlite"], default="json")
    run_p.add_argument("-o", "--output", default="output")
    run_p.add_argument("--no-robots", action="store_true")

    # --- list ---
    sub.add_parser("list", help="List registered spiders")

    # --- version ---
    sub.add_parser("version", help="Show version")

    return parser


def _print_stats(stats: CrawlStats) -> None:
    """Pretty-print crawl statistics."""
    if HAS_RICH:
        table = Table(title="Crawl Statistics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Requests Made", str(stats.requests_made))
        table.add_row("Responses OK", str(stats.responses_ok))
        table.add_row("Responses Error", str(stats.responses_error))
        table.add_row("Items Scraped", str(stats.items_scraped))
        table.add_row("Bytes Downloaded", f"{stats.bytes_downloaded:,}")
        table.add_row("Elapsed", f"{stats.elapsed:.1f}s")
        table.add_row("Req/s", f"{stats.requests_per_second:.1f}")
        Console().print(table)
    else:
        print(f"\n{'='*40}")
        print(f" Requests Made:    {stats.requests_made}")
        print(f" Responses OK:     {stats.responses_ok}")
        print(f" Responses Error:  {stats.responses_error}")
        print(f" Items Scraped:    {stats.items_scraped}")
        print(f" Bytes Downloaded: {stats.bytes_downloaded:,}")
        print(f" Elapsed:          {stats.elapsed:.1f}s")
        print(f" Req/s:            {stats.requests_per_second:.1f}")
        print(f"{'='*40}\n")


def main(argv: Optional[List[str]] = None) -> None:
    """Entry point for the ``pyngine`` CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "version":
        from . import __version__
        print(f"pyngine {__version__}")
        return

    if args.command == "list":
        registry = SpiderRegistry.get_registry()
        if not registry:
            print("No spiders registered.")
            return
        for name in sorted(registry):
            print(f"  {name}")
        return

    if args.command == "run":
        registry = SpiderRegistry.get_registry()
        if args.spider not in registry:
            print(f"Unknown spider: {args.spider}")
            print(f"Available: {', '.join(sorted(registry))}")
            sys.exit(1)

        spider_cls = registry[args.spider]

        # Set up exporter
        fmt_map = {"json": ExportFormat.JSON, "csv": ExportFormat.CSV, "sqlite": ExportFormat.SQLITE}
        fmt = fmt_map[args.export]
        ext = {"json": ".jsonl", "csv": ".csv", "sqlite": ".db"}[args.export]
        from .pipeline import create_exporter
        exporter = create_exporter(fmt, args.output + ext)

        asyncio.run(
            _run_spider(
                spider_cls,
                concurrency=args.concurrency,
                rate_limit=args.rate_limit,
                proxies=args.proxies,
                exporter=exporter,
                respect_robots=not args.no_robots,
            )
        )
        return

    parser.print_help()


async def _run_spider(
    spider_cls: type,
    concurrency: int,
    rate_limit: float,
    proxies: Optional[List[str]],
    exporter: object,
    respect_robots: bool,
) -> None:
    """Run a spider with optional Rich progress display."""
    engine = CrawlEngine(
        concurrency=concurrency,
        rate_limit=rate_limit,
        proxies=proxies,
        respect_robots=respect_robots,
        exporters=[exporter],  # type: ignore[list-item]
    )
    engine.add_spider(spider_cls())

    if HAS_RICH:
        console = Console()
        console.print(Panel(f"[bold]Running spider:[/] {spider_cls.name}", style="blue"))

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed} requests"),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Crawling…", total=None)

            # Poll stats in background
            async def _update_progress() -> None:
                while not engine._shutdown_event.is_set():
                    progress.update(task, completed=engine.stats.requests_made)
                    await asyncio.sleep(0.2)

            updater = asyncio.create_task(_update_progress())
            stats = await engine.run()
            updater.cancel()
            with suppress(asyncio.CancelledError):
                await updater

        _print_stats(stats)
    else:
        stats = await engine.run()
        _print_stats(stats)


if __name__ == "__main__":
    main()
