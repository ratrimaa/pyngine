"""Result exporters — JSON, CSV, SQLite."""

from __future__ import annotations

import abc
import asyncio
import csv
import io
import json
import logging
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Generator, List, Optional

from .types import ExportFormat, Item

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Streaming generator helper
# ---------------------------------------------------------------------------

def chunked(items: List[Any], size: int) -> Generator[List[Any], None, None]:
    """Yield successive *size*-length chunks from *items*."""
    for i in range(0, len(items), size):
        yield items[i : i + size]


# ---------------------------------------------------------------------------
# Base exporter
# ---------------------------------------------------------------------------

class BaseExporter(abc.ABC):
    """Abstract base class for result exporters."""

    def __init__(self, path: str) -> None:
        self.path = Path(path)

    @abc.abstractmethod
    async def open(self) -> None: ...

    @abc.abstractmethod
    async def write(self, item: Item) -> None: ...

    @abc.abstractmethod
    async def close(self) -> None: ...

    async def __aenter__(self) -> "BaseExporter":
        await self.open()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()


# ---------------------------------------------------------------------------
# JSON Lines exporter
# ---------------------------------------------------------------------------

class JsonExporter(BaseExporter):
    """Writes one JSON object per line (JSONL format).

    Args:
        path: Output file path.
        indent: JSON indentation (None for compact).
    """

    def __init__(self, path: str, indent: Optional[int] = None) -> None:
        super().__init__(path)
        self._indent = indent
        self._file: Optional[Any] = None

    async def open(self) -> None:
        self._file = await asyncio.to_thread(open, self.path, "w", encoding="utf-8")

    async def write(self, item: Item) -> None:
        assert self._file is not None
        line = json.dumps(item.data, default=str, ensure_ascii=False)
        await asyncio.to_thread(self._file.write, line + "\n")

    async def close(self) -> None:
        if self._file:
            await asyncio.to_thread(self._file.close)
            self._file = None


# ---------------------------------------------------------------------------
# CSV exporter
# ---------------------------------------------------------------------------

class CsvExporter(BaseExporter):
    """Writes items as CSV rows.

    Args:
        path: Output file path.
        fieldnames: Column names. Inferred from first item if omitted.
    """

    def __init__(self, path: str, fieldnames: Optional[List[str]] = None) -> None:
        super().__init__(path)
        self._fieldnames = fieldnames
        self._file: Optional[Any] = None
        self._writer: Optional[Any] = None

    async def open(self) -> None:
        self._file = await asyncio.to_thread(open, self.path, "w", newline="", encoding="utf-8")
        if self._fieldnames:
            self._writer = csv.DictWriter(self._file, fieldnames=self._fieldnames)
            await asyncio.to_thread(self._writer.writeheader)

    async def write(self, item: Item) -> None:
        assert self._file is not None
        if self._writer is None:
            self._fieldnames = list(item.data.keys())
            self._writer = csv.DictWriter(self._file, fieldnames=self._fieldnames)
            await asyncio.to_thread(self._writer.writeheader)
        await asyncio.to_thread(self._writer.writerow, item.data)

    async def close(self) -> None:
        if self._file:
            await asyncio.to_thread(self._file.close)
            self._file = None


# ---------------------------------------------------------------------------
# SQLite exporter
# ---------------------------------------------------------------------------

class SqliteExporter(BaseExporter):
    """Writes items into a SQLite table.

    Args:
        path: Database file path.
        table: Table name.
    """

    def __init__(self, path: str, table: str = "items") -> None:
        super().__init__(path)
        self._table = table
        self._conn: Optional[sqlite3.Connection] = None

    async def open(self) -> None:
        def _open() -> sqlite3.Connection:
            conn = sqlite3.connect(str(self.path))
            conn.execute("PRAGMA journal_mode=WAL")
            return conn

        self._conn = await asyncio.to_thread(_open)

    async def write(self, item: Item) -> None:
        assert self._conn is not None
        keys = list(item.data.keys())
        cols = ", ".join(f'"{k}"' for k in keys)
        placeholders = ", ".join("?" * len(keys))
        sql = f'INSERT OR IGNORE INTO "{self._table}" ({cols}) VALUES ({placeholders})'

        # Auto-create table from first item
        def _ensure_and_insert() -> None:
            cur = self._conn.cursor()  # type: ignore[union-attr]
            col_defs = ", ".join(f'"{k}" TEXT' for k in keys)
            cur.execute(
                f'CREATE TABLE IF NOT EXISTS "{self._table}" ({col_defs})'
            )
            cur.execute(sql, [str(item.data[k]) for k in keys])
            self._conn.commit()  # type: ignore[union-attr]

        await asyncio.to_thread(_ensure_and_insert)

    async def close(self) -> None:
        if self._conn:
            await asyncio.to_thread(self._conn.close)
            self._conn = None


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_exporter(fmt: ExportFormat, path: str, **kwargs: Any) -> BaseExporter:
    """Create an exporter instance based on *fmt*."""
    mapping = {
        ExportFormat.JSON: JsonExporter,
        ExportFormat.CSV: CsvExporter,
        ExportFormat.SQLITE: SqliteExporter,
    }
    cls = mapping.get(fmt)
    if cls is None:
        raise ValueError(f"Unsupported format: {fmt}")
    return cls(path, **kwargs)
