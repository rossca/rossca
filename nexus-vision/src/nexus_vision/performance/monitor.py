"""Performance Monitor: aggregates pipeline metrics and process resource usage.

GPU utilization is reported as ``None`` (not measured) until a vendor-neutral
source is integrated; the UI must show "not measured", never a guess.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

import psutil

from nexus_vision.performance.metrics import LatencyTracker, RateCounter

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConsumerStats:
    name: str
    fps: float
    latency_mean_ms: float
    latency_p95_ms: float
    dropped: int


@dataclass(frozen=True)
class PerformanceSnapshot:
    timestamp: float
    capture_fps: float
    frames_captured: int
    frames_dropped: int
    process_cpu_percent: float
    system_cpu_percent: float
    rss_mb: float
    gpu_percent: float | None = None
    consumers: tuple[ConsumerStats, ...] = field(default_factory=tuple)
    timings_ms: dict[str, float] = field(default_factory=dict)


class PerformanceMonitor:
    name = "performance-monitor"

    def __init__(self, sample_interval: float = 1.0) -> None:
        self.sample_interval = sample_interval
        self.capture = RateCounter()
        self._consumers: dict[str, tuple[RateCounter, LatencyTracker]] = {}
        self._dropped: dict[str, int] = {}
        self._timings: dict[str, float] = {}
        self._lock = threading.Lock()
        self._proc = psutil.Process()
        self._cpu = (0.0, 0.0)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.capture_dropped = 0

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._proc.cpu_percent(None)
        psutil.cpu_percent(None)
        self._thread = threading.Thread(target=self._sample_loop, name="perf-monitor", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def record_consumer(self, name: str, latency_s: float) -> None:
        with self._lock:
            pair = self._consumers.setdefault(name, (RateCounter(), LatencyTracker()))
        pair[0].tick()
        pair[1].add_seconds(latency_s)

    def set_consumer_dropped(self, name: str, dropped: int) -> None:
        with self._lock:
            self._dropped[name] = dropped

    def record_timing(self, key: str, seconds: float) -> None:
        """One-off timings such as model initialization or DB response time."""
        with self._lock:
            self._timings[key] = seconds * 1000.0

    def snapshot(self) -> PerformanceSnapshot:
        with self._lock:
            consumers = tuple(
                ConsumerStats(
                    name=n,
                    fps=rc.rate(),
                    latency_mean_ms=lt.stats()[0],
                    latency_p95_ms=lt.stats()[1],
                    dropped=self._dropped.get(n, 0),
                )
                for n, (rc, lt) in self._consumers.items()
            )
            timings = dict(self._timings)
        proc_cpu, sys_cpu = self._cpu
        try:
            rss = self._proc.memory_info().rss / (1024 * 1024)
        except psutil.Error:
            rss = 0.0
        return PerformanceSnapshot(
            timestamp=time.time(),
            capture_fps=self.capture.rate(),
            frames_captured=self.capture.total,
            frames_dropped=self.capture_dropped + sum(c.dropped for c in consumers),
            process_cpu_percent=proc_cpu,
            system_cpu_percent=sys_cpu,
            rss_mb=rss,
            gpu_percent=None,
            consumers=consumers,
            timings_ms=timings,
        )

    def _sample_loop(self) -> None:
        while not self._stop.wait(self.sample_interval):
            try:
                # Normalise process CPU to 0-100 % of the whole machine.
                ncpu = psutil.cpu_count() or 1
                self._cpu = (self._proc.cpu_percent(None) / ncpu, psutil.cpu_percent(None))
            except psutil.Error:
                log.debug("CPU sampling failed", exc_info=True)
