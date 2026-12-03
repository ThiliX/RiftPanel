"""Thread-safe LRU cache bounded by bytes rather than item count."""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Hashable
from typing import Generic, Protocol, TypeVar


class _Costed(Protocol):
    @property
    def cost(self) -> int: ...


V = TypeVar("V", bound=_Costed)


class LruCache(Generic[V]):
    def __init__(self, max_cost: int) -> None:
        self._max_cost = max_cost
        self._items: OrderedDict[Hashable, V] = OrderedDict()
        self._cost = 0
        self._lock = threading.Lock()

    @property
    def total_cost(self) -> int:
        return self._cost

    def __len__(self) -> int:
        return len(self._items)

    def get(self, key: Hashable) -> V | None:
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key: Hashable, value: V) -> None:
        if value.cost > self._max_cost:
            return
        with self._lock:
            old = self._items.pop(key, None)
            if old is not None:
                self._cost -= old.cost
            self._items[key] = value
            self._cost += value.cost
            self._trim()

    def resize(self, max_cost: int) -> None:
        with self._lock:
            self._max_cost = max_cost
            self._trim()

    def _trim(self) -> None:
        while self._cost > self._max_cost:
            _, evicted = self._items.popitem(last=False)
            self._cost -= evicted.cost

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._cost = 0
