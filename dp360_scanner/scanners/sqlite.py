"""SQLite сканер — встроенный в stdlib, без доп зависимостей."""
from __future__ import annotations

import sqlite3
from typing import Iterator
from urllib.parse import urlparse

from dp360_scanner.scanners.base import BaseScanner, Column


class SqliteScanner(BaseScanner):
    def _path(self) -> str:
        # sqlite:///absolute/path → /absolute/path
        # sqlite:///./relative — поддержим как relative
        u = urlparse(self.target)
        if u.netloc:
            # sqlite://./path тоже возможен
            return (u.netloc + u.path).rstrip("/")
        return u.path

    def iter_columns(self) -> Iterator[Column]:
        path = self._path()
        conn = sqlite3.connect(path)
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
            tables = [r[0] for r in cur.fetchall()]

            for table in tables:
                cur.execute(f"PRAGMA table_info('{table}')")
                cols = [r[1] for r in cur.fetchall()]
                for col in cols:
                    try:
                        cur.execute(
                            f'SELECT "{col}" FROM "{table}" '
                            f"ORDER BY RANDOM() LIMIT ?",
                            (self.sample_size,),
                        )
                        rows = cur.fetchall()
                    except sqlite3.Error:
                        continue
                    yield Column(
                        asset=f"main.{table}.{col}",
                        name=col,
                        sample_values=[r[0] for r in rows],
                    )
        finally:
            conn.close()
