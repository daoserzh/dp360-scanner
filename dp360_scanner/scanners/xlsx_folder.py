"""XLSX-папка/файл сканер.

Каждый лист обрабатывается как «таблица»: первая строка — заголовки,
дальше до sample_size строк сэмпла на колонку.

asset формат: "filename.xlsx::SheetName:column" — двойное двоеточие чтобы
отличить от пути в CSV (где asset = "file.csv:column").
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator
from urllib.parse import unquote, urlparse

from openpyxl import load_workbook

from dp360_scanner.scanners.base import BaseScanner, Column


class XlsxFolderScanner(BaseScanner):
    def _path(self) -> Path:
        u = urlparse(self.target)
        raw = u.netloc + u.path if u.netloc else u.path
        return Path(unquote(raw))

    def iter_columns(self) -> Iterator[Column]:
        root = self._path()
        if not root.exists():
            raise FileNotFoundError(f"Путь не найден: {root}")
        files = list(root.rglob("*.xlsx")) + list(root.rglob("*.xlsm")) if root.is_dir() else [root]

        for file in files:
            try:
                # data_only=True — читаем вычисленные значения формул, не сами формулы
                wb = load_workbook(file, data_only=True, read_only=True)
            except Exception:
                continue
            try:
                rel = file.relative_to(root) if root.is_dir() else file.name
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    rows_iter = ws.iter_rows(values_only=True)
                    try:
                        header = next(rows_iter)
                    except StopIteration:
                        continue
                    if not header:
                        continue
                    # Колонки без заголовка (None) пропускаем
                    cols = [(i, str(h).strip()) for i, h in enumerate(header) if h is not None]
                    if not cols:
                        continue

                    samples: dict[str, list] = {name: [] for _, name in cols}
                    for row_idx, row in enumerate(rows_iter):
                        if row_idx >= self.sample_size:
                            break
                        for i, name in cols:
                            if i < len(row):
                                samples[name].append(row[i])

                    for name, vals in samples.items():
                        yield Column(
                            asset=f"{rel}::{sheet_name}:{name}",
                            name=name,
                            sample_values=vals,
                        )
            finally:
                wb.close()
