"""CSV-папка сканер: рекурсивно обходит директорию, читает первые N строк
каждого .csv файла, для каждой колонки — sample_size первых значений.

Кодировка: пробуем utf-8, потом cp1251 (часто для российских 1С-выгрузок).
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse, unquote

from dp360_scanner.scanners.base import BaseScanner, Column


_ENCODINGS = ("utf-8", "cp1251", "cp866")


class CsvFolderScanner(BaseScanner):
    def _path(self) -> Path:
        u = urlparse(self.target)
        # file:///abs/path → /abs/path; file://./relative → ./relative
        raw = u.netloc + u.path if u.netloc else u.path
        return Path(unquote(raw))

    def _open(self, path: Path):
        for enc in _ENCODINGS:
            try:
                return open(path, "r", encoding=enc, newline=""), enc
            except UnicodeDecodeError:
                continue
        raise RuntimeError(f"Не удалось декодировать {path} ни в одной из кодировок {_ENCODINGS}")

    def iter_columns(self) -> Iterator[Column]:
        root = self._path()
        if not root.exists():
            raise FileNotFoundError(f"Путь не найден: {root}")
        files = list(root.rglob("*.csv")) if root.is_dir() else [root]

        for file in files:
            try:
                fh, _ = self._open(file)
            except Exception:
                continue
            try:
                # Sniff delimiter — попытка автоопределения по первой строке
                first_chunk = fh.read(4096)
                fh.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(first_chunk, delimiters=",;\t|")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(fh, dialect=dialect)
                if not reader.fieldnames:
                    continue

                # Сэмплируем sample_size строк
                samples: dict[str, list] = {f: [] for f in reader.fieldnames if f}
                for i, row in enumerate(reader):
                    if i >= self.sample_size:
                        break
                    for col, val in row.items():
                        if col in samples:
                            samples[col].append(val)
                fh.close()

                rel = file.relative_to(root) if root.is_dir() else file.name
                for col_name, vals in samples.items():
                    yield Column(
                        asset=f"{rel}:{col_name}",
                        name=col_name,
                        sample_values=vals,
                    )
            except Exception:
                fh.close()
                continue
