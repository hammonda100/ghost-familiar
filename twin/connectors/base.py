"""Connector interface."""

from abc import ABC, abstractmethod
from typing import Any


class Connector(ABC):
    @abstractmethod
    def read(self, query: str) -> list[dict]:
        ...

    @abstractmethod
    def write(self, path: str, content: str, mode: str = "append") -> str:
        ...

    @abstractmethod
    def search(self, query: str) -> list[dict]:
        ...

    @abstractmethod
    def subscribe(self, callback):
        ...