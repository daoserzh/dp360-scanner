"""PostgreSQL сканер. Использует psycopg3, sync — для простоты и
совместимости с Docker-агентом (один процесс, без event loop).
"""
from __future__ import annotations

from typing import Iterator

import psycopg

from dp360_scanner.scanners.base import BaseScanner, Column


# Системные схемы — пропускаем
_SYSTEM_SCHEMAS = {"pg_catalog", "information_schema", "pg_toast"}


class PostgresScanner(BaseScanner):
    def iter_columns(self) -> Iterator[Column]:
        with psycopg.connect(self.target) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_schema, table_name, column_name
                      FROM information_schema.columns
                     WHERE table_schema NOT IN %s
                  ORDER BY table_schema, table_name, ordinal_position
                """, (tuple(_SYSTEM_SCHEMAS),))
                cols = cur.fetchall()

            for schema, table, column in cols:
                qualified_table = f'"{schema}"."{table}"'
                quoted_col = f'"{column}"'
                # TABLESAMPLE даёт случайные строки; для маленьких таблиц
                # fallback на LIMIT (TABLESAMPLE BERNOULLI(1) может дать 0 строк).
                with conn.cursor() as cur:
                    try:
                        cur.execute(
                            f"SELECT {quoted_col} FROM {qualified_table} "
                            f"TABLESAMPLE BERNOULLI(1) LIMIT %s",
                            (self.sample_size,),
                        )
                        rows = cur.fetchall()
                        if not rows:
                            cur.execute(f"SELECT {quoted_col} FROM {qualified_table} LIMIT %s",
                                        (self.sample_size,))
                            rows = cur.fetchall()
                    except psycopg.Error:
                        # таблица недоступна (permission, view-only, etc.) — пропуск
                        conn.rollback()
                        continue

                yield Column(
                    asset=f"{schema}.{table}.{column}",
                    name=column,
                    sample_values=[r[0] for r in rows],
                )
