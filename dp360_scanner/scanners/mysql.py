"""MySQL сканер через pymysql."""
from __future__ import annotations

from typing import Iterator
from urllib.parse import urlparse

import pymysql

from dp360_scanner.scanners.base import BaseScanner, Column


class MysqlScanner(BaseScanner):
    def _connect(self) -> pymysql.Connection:
        u = urlparse(self.target)
        return pymysql.connect(
            host=u.hostname or "localhost",
            port=u.port or 3306,
            user=u.username or "",
            password=u.password or "",
            database=(u.path or "/").lstrip("/") or None,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.Cursor,
        )

    def iter_columns(self) -> Iterator[Column]:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_schema, table_name, column_name
                      FROM information_schema.columns
                     WHERE table_schema NOT IN ('mysql', 'information_schema',
                                                 'performance_schema', 'sys')
                  ORDER BY table_schema, table_name, ordinal_position
                """)
                cols = cur.fetchall()

            for schema, table, column in cols:
                qualified = f"`{schema}`.`{table}`"
                col_q = f"`{column}`"
                try:
                    with conn.cursor() as cur:
                        # MySQL не имеет TABLESAMPLE — берём ORDER BY RAND() LIMIT.
                        # На больших таблицах дорого; для MVP принимаем.
                        cur.execute(
                            f"SELECT {col_q} FROM {qualified} ORDER BY RAND() LIMIT %s",
                            (self.sample_size,),
                        )
                        rows = cur.fetchall()
                except pymysql.Error:
                    continue

                yield Column(
                    asset=f"{schema}.{table}.{column}",
                    name=column,
                    sample_values=[r[0] for r in rows],
                )
        finally:
            conn.close()
