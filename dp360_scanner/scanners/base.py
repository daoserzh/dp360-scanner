"""Abstract scanner: потоковый интерфейс для всех источников."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Iterator


class Column:
    """Описание одной колонки источника.

    asset — уникальный путь, который попадёт в DP360 как `data_field`.
      DB:    "schema.table.column"
      файл:  "filename.csv:column" (двоеточие чтобы не путать с FQN таблицы)
    """

    def __init__(self, asset: str, name: str, sample_values: Iterable):
        self.asset = asset
        self.name = name
        self.sample_values = list(sample_values)


class BaseScanner(ABC):
    """Базовый сканер. Реализации читают локально, ничего не отправляют."""

    def __init__(self, target: str, sample_size: int = 100):
        self.target = target
        self.sample_size = sample_size

    @abstractmethod
    def iter_columns(self) -> Iterator[Column]:
        """Итерация по всем колонкам/полям источника. Сэмплирование значений
        происходит здесь же — sample_values уже заполнены при выдаче."""
        raise NotImplementedError

    def close(self) -> None:
        pass
