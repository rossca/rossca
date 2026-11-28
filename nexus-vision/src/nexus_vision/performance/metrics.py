"""Lightweight, thread-safe measurement primitives."""

from __future__ import annotations

import threading
import time
from collections import deque


class RateCounter:
    """Events per second over a sliding time window."""

    def __init__(self, window: float = 2.0) -> None:
        self.window = window
        self._stamps: deque[float] = deque()
        self._lock = threading.Lock()
        self.total = 0

    def tick(self, now: float | None = None) -> None:
        t = time.perf_counter() if now is None else now
        with self._lock:
            self._stamps.append(t)
            self.total += 1
            self._trim(t)

    def rate(self, now: float | None = None) -> float:
        t = time.perf_counter() if now is None else now
        with self._lock:
            self._trim(t)
            n = len(self._stamps)
            if n < 2:
                return 0.0
            span = self._stamps[-1] - self._stamps[0]
            return (n - 1) / span if span > 0 else 0.0

    def _trim(self, now: float) -> None:
        cutoff = now - self.window
        while self._stamps and self._stamps[0] < cutoff:
            self._stamps.popleft()


class LatencyTracker:
    """Rolling latency statistics in milliseconds."""

    def __init__(self, size: int = 240) -> None:
        self._samples: deque[float] = deque(maxlen=size)
        self._lock = threading.Lock()

    def add_seconds(self, seconds: float) -> None:
        with self._lock:
            self._samples.append(seconds * 1000.0)

    def stats(self) -> tuple[float, float, float]:
        """Return (mean, p95, max) in ms; zeros when empty."""
        with self._lock:
            data = sorted(self._samples)
        if not data:
            return 0.0, 0.0, 0.0
        p95 = data[min(len(data) - 1, round(0.95 * (len(data) - 1)))]
        return sum(data) / len(data), p95, data[-1]
