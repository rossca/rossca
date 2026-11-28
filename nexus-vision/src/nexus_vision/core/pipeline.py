"""Frame Pipeline: fans captured frames out to independent consumers.

Each consumer owns a worker thread and a single-slot buffer. If a consumer is
slower than the camera, intermediate frames are dropped for *that consumer only*
(backpressure); capture and other consumers are unaffected. Each consumer also
has its own minimum interval, so e.g. object detection can run at 15 FPS while
scene understanding runs once every 10 s.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Protocol

import numpy as np

from nexus_vision.camera.buffer import LatestSlot
from nexus_vision.core.types import Frame, ImageArray
from nexus_vision.performance.monitor import PerformanceMonitor

log = logging.getLogger(__name__)


class FrameConsumer(Protocol):
    name: str

    def process(self, frame: Frame) -> None: ...


def resize_for_processing(image: ImageArray, max_width: int | None) -> ImageArray:
    """Return a downscaled *copy* for inference. The captured frame is untouched."""
    if max_width is None or image.shape[1] <= max_width:
        return image
    import cv2

    scale = max_width / image.shape[1]
    size = (max_width, max(1, round(image.shape[0] * scale)))
    out: ImageArray = np.asarray(cv2.resize(image, size, interpolation=cv2.INTER_AREA))
    return out


class _Worker:
    def __init__(
        self, consumer: FrameConsumer, min_interval: float, monitor: PerformanceMonitor | None
    ) -> None:
        self.consumer = consumer
        self.min_interval = min_interval
        self.monitor = monitor
        self.slot: LatestSlot[Frame] = LatestSlot()
        self.stop = threading.Event()
        self.errors = 0
        self.processed = 0
        self.thread = threading.Thread(
            target=self._run, name=f"consumer-{consumer.name}", daemon=True
        )
        self._last_start = 0.0

    def offer(self, frame: Frame) -> None:
        self.slot.put(frame)
        if self.monitor is not None:
            self.monitor.set_consumer_dropped(self.consumer.name, self.slot.dropped)

    def _run(self) -> None:
        while not self.stop.is_set():
            frame = self.slot.get(timeout=0.1)
            if frame is None:
                continue
            wait = self.min_interval - (time.perf_counter() - self._last_start)
            if wait > 0:
                # Frames older than the interval are not useful: wait, then take
                # the freshest available frame instead of the stale one.
                if self.stop.wait(wait):
                    break
                frame = self.slot.get(timeout=0) or frame
            self._last_start = time.perf_counter()
            try:
                self.consumer.process(frame)
                self.processed += 1
            except Exception:
                self.errors += 1
                log.exception("Consumer %s failed on frame %d", self.consumer.name, frame.seq)
            if self.monitor is not None:
                self.monitor.record_consumer(
                    self.consumer.name, time.perf_counter() - frame.captured_at
                )


class FramePipeline:
    name = "frame-pipeline"

    def __init__(self, monitor: PerformanceMonitor | None = None) -> None:
        self._monitor = monitor
        self._workers: dict[str, _Worker] = {}
        self._lock = threading.Lock()
        self._running = False

    def add_consumer(self, consumer: FrameConsumer, max_fps: float | None = None) -> None:
        interval = 0.0 if not max_fps else 1.0 / max_fps
        worker = _Worker(consumer, interval, self._monitor)
        with self._lock:
            if consumer.name in self._workers:
                raise ValueError(f"Consumer {consumer.name!r} already registered")
            self._workers[consumer.name] = worker
            if self._running:
                worker.thread.start()

    def remove_consumer(self, name: str, timeout: float = 2.0) -> None:
        with self._lock:
            worker = self._workers.pop(name, None)
        if worker is not None:
            worker.stop.set()
            worker.slot.close()
            if worker.thread.is_alive():
                worker.thread.join(timeout)

    def submit(self, frame: Frame) -> None:
        """Called on the capture thread. Never blocks."""
        with self._lock:
            workers = list(self._workers.values())
        for worker in workers:
            worker.offer(frame)

    def start(self) -> None:
        with self._lock:
            self._running = True
            for worker in self._workers.values():
                if not worker.thread.is_alive():
                    worker.thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            self._running = False
            names = list(self._workers)
        for name in names:
            self.remove_consumer(name, timeout)

    def consumer_names(self) -> list[str]:
        with self._lock:
            return list(self._workers)
