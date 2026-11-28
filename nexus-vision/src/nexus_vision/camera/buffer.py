"""Bounded frame containers. Nothing in the pipeline queues frames without limit."""

from __future__ import annotations

import threading
from collections import deque
from typing import Generic, TypeVar

T = TypeVar("T")


class BoundedBuffer(Generic[T]):
    """Fixed-capacity FIFO that drops the *oldest* item when full.

    Dropping the oldest item is the right backpressure policy for live video:
    consumers always see the freshest frames and latency cannot grow without bound.
    """

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._items: deque[T] = deque()
        self._cond = threading.Condition()
        self._dropped = 0
        self._closed = False

    def put(self, item: T) -> bool:
        """Insert ``item``. Returns ``False`` if an old item had to be dropped."""
        with self._cond:
            dropped = False
            if len(self._items) >= self.capacity:
                self._items.popleft()
                self._dropped += 1
                dropped = True
            self._items.append(item)
            self._cond.notify()
            return not dropped

    def get(self, timeout: float | None = None) -> T | None:
        """Pop the oldest item, waiting up to ``timeout``. ``None`` on timeout/close."""
        with self._cond:
            if not self._items and not self._closed:
                self._cond.wait(timeout)
            if self._items:
                return self._items.popleft()
            return None

    def peek_latest(self) -> T | None:
        with self._cond:
            return self._items[-1] if self._items else None

    def clear(self) -> None:
        with self._cond:
            self._items.clear()

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()

    def reopen(self) -> None:
        with self._cond:
            self._closed = False

    @property
    def dropped(self) -> int:
        with self._cond:
            return self._dropped

    def __len__(self) -> int:
        with self._cond:
            return len(self._items)


class LatestSlot(BoundedBuffer[T]):
    """Single-item buffer: holds only the most recent value."""

    def __init__(self) -> None:
        super().__init__(1)
