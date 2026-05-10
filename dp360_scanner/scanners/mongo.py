"""MongoDB сканер через pymongo.

Установка: `pip install dp360-scanner[mongo]`.

target: `mongodb://user:pass@host:27017/dbname`.

asset формат: `dbname.collection.field` (для вложенных полей —
`dbname.collection.parent.child`).
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import urlparse

from dp360_scanner.scanners.base import BaseScanner, Column


_SYSTEM_COLLECTIONS = {"system.profile", "system.indexes", "system.users"}


class MongoScanner(BaseScanner):
    def _client(self):
        try:
            from pymongo import MongoClient
        except ImportError as e:
            raise RuntimeError(
                "Нужен pymongo: pip install 'dp360-scanner[mongo]'"
            ) from e
        return MongoClient(self.target, serverSelectionTimeoutMS=5000)

    def _db_name(self) -> str:
        u = urlparse(self.target)
        return (u.path or "/").lstrip("/") or "test"

    def iter_columns(self) -> Iterator[Column]:
        client = self._client()
        try:
            db = client[self._db_name()]
            for coll_name in db.list_collection_names():
                if coll_name in _SYSTEM_COLLECTIONS or coll_name.startswith("system."):
                    continue
                coll = db[coll_name]
                # Сэмплируем sample_size документов, агрегируем поля
                docs = list(coll.aggregate([{"$sample": {"size": self.sample_size}}]))
                if not docs:
                    docs = list(coll.find().limit(self.sample_size))

                # Собираем top-level поля (вложенные dict разворачиваем в dot-path).
                field_samples: dict[str, list] = {}
                for d in docs:
                    for path, val in _flatten(d):
                        field_samples.setdefault(path, []).append(val)

                for path, vals in field_samples.items():
                    yield Column(
                        asset=f"{self._db_name()}.{coll_name}.{path}",
                        name=path.split(".")[-1],
                        sample_values=vals,
                    )
        finally:
            client.close()


def _flatten(d: dict, prefix: str = "") -> Iterator[tuple[str, object]]:
    """Развёртка вложенных dict в dot-path. Списки и не-dict — leaf."""
    for k, v in d.items():
        if k == "_id":
            continue
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            yield from _flatten(v, path)
        else:
            yield path, v
