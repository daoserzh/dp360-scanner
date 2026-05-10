"""Реестр сканеров: target URI → класс. Чтобы добавить новый источник,
сделать `mscanner.py`, реализовать iter_columns()/sample_values(), и
зарегистрировать в SCANNERS dict.
"""
from urllib.parse import urlparse

from dp360_scanner.scanners.base import BaseScanner
from dp360_scanner.scanners.csv_folder import CsvFolderScanner
from dp360_scanner.scanners.mongo import MongoScanner
from dp360_scanner.scanners.mssql import MssqlScanner
from dp360_scanner.scanners.mysql import MysqlScanner
from dp360_scanner.scanners.postgres import PostgresScanner
from dp360_scanner.scanners.sqlite import SqliteScanner
from dp360_scanner.scanners.xlsx_folder import XlsxFolderScanner


SCANNERS = {
    "postgres": PostgresScanner,
    "postgresql": PostgresScanner,
    "mysql": MysqlScanner,
    "sqlite": SqliteScanner,
    "file": CsvFolderScanner,
    "xlsx": XlsxFolderScanner,
    "mssql": MssqlScanner,
    "mongodb": MongoScanner,
    "mongo": MongoScanner,
}


def make_scanner(target: str, sample_size: int = 100) -> BaseScanner:
    parsed = urlparse(target)
    scheme = parsed.scheme
    cls = SCANNERS.get(scheme)
    if cls is None:
        raise ValueError(
            f"Не поддерживается схема '{scheme}'. Известные: {sorted(SCANNERS.keys())}"
        )
    return cls(target, sample_size=sample_size)


__all__ = ["BaseScanner", "make_scanner", "SCANNERS"]
