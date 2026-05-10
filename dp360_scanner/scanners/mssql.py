"""MS SQL Server сканер через pymssql.

Установка драйвера: `pip install dp360-scanner[mssql]`.

target формат: `mssql://user:pass@host:1433/dbname`.
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import unquote, urlparse

from dp360_scanner.scanners.base import BaseScanner, Column


class MssqlScanner(BaseScanner):
    def _connect(self):
        try:
            import pymssql
        except ImportError as e:
            raise RuntimeError(
                "Нужен pymssql: pip install 'dp360-scanner[mssql]'"
            ) from e
        u = urlparse(self.target)
        return pymssql.connect(
            server=u.hostname or "localhost",
            port=u.port or 1433,
            user=unquote(u.username or ""),
            password=unquote(u.password or ""),
            database=(u.path or "/").lstrip("/"),
            charset="UTF-8",
        )

    def iter_columns(self) -> Iterator[Column]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
                  FROM INFORMATION_SCHEMA.COLUMNS
                 WHERE TABLE_SCHEMA NOT IN ('sys','INFORMATION_SCHEMA','db_owner','db_accessadmin')
              ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION
            """)
            cols = cur.fetchall()

            for schema, table, column in cols:
                quoted = f"[{schema}].[{table}]"
                col_q = f"[{column}]"
                try:
                    cur2 = conn.cursor()
                    cur2.execute(
                        f"SELECT TOP {int(self.sample_size)} {col_q} FROM {quoted} "
                        f"ORDER BY NEWID()"
                    )
                    rows = cur2.fetchall()
                except Exception:
                    continue
                yield Column(
                    asset=f"{schema}.{table}.{column}",
                    name=column,
                    sample_values=[r[0] for r in rows],
                )
        finally:
            conn.close()
