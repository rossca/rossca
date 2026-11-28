import time

import numpy as np

from conftest import wait_until
from nexus_vision.core.pipeline import FramePipeline, resize_for_processing
from nexus_vision.core.types import Frame
from nexus_vision.performance.metrics import LatencyTracker, RateCounter
from nexus_vision.performance.monitor import PerformanceMonitor


def frame(seq: int, w: int = 64, h: int = 48) -> Frame:
    return Frame(seq, np.zeros((h, w, 3), np.uint8), time.perf_counter(), time.time(), 0)


class Slow:
    name = "slow"

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.seen: list[int] = []

    def process(self, f: Frame) -> None:
        time.sleep(self.delay)
        self.seen.append(f.seq)


class Fast:
    name = "fast"

    def __init__(self) -> None:
        self.seen: list[int] = []

    def process(self, f: Frame) -> None:
        self.seen.append(f.seq)


class Crashy:
    name = "crashy"

    def process(self, f: Frame) -> None:
        raise ValueError("model exploded")


def test_slow_consumer_does_not_block_submit_or_others() -> None:
    mon = PerformanceMonitor()
    pipe = FramePipeline(mon)
    slow, fast = Slow(0.05), Fast()
    pipe.add_consumer(slow)
    pipe.add_consumer(fast)
    pipe.start()
    t0 = time.perf_counter()
    for i in range(1, 201):
        pipe.submit(frame(i))
        time.sleep(0.001)
    submit_time = time.perf_counter() - t0
    assert wait_until(lambda: fast.seen and fast.seen[-1] == 200)
    pipe.stop()
    assert submit_time < 1.0  # never waited on the 50 ms consumer
    assert len(slow.seen) < 60  # dropped stale frames instead of queueing 200
    assert slow.seen == sorted(slow.seen)
    snap = mon.snapshot()
    assert {c.name for c in snap.consumers} == {"slow", "fast"}
    assert next(c for c in snap.consumers if c.name == "slow").dropped > 100


def test_per_consumer_rate_limit() -> None:
    pipe = FramePipeline()
    c = Fast()
    pipe.add_consumer(c, max_fps=10)
    pipe.start()
    end = time.perf_counter() + 0.55
    i = 0
    while time.perf_counter() < end:
        i += 1
        pipe.submit(frame(i))
        time.sleep(0.002)
    pipe.stop()
    assert 4 <= len(c.seen) <= 8


def test_consumer_errors_are_isolated() -> None:
    pipe = FramePipeline()
    good = Fast()
    pipe.add_consumer(Crashy())
    pipe.add_consumer(good)
    pipe.start()
    for i in range(1, 6):
        pipe.submit(frame(i))
        time.sleep(0.01)
    assert wait_until(lambda: good.seen and good.seen[-1] == 5)
    pipe.stop()
    assert pipe.consumer_names() == []


def test_resize_for_processing_keeps_original() -> None:
    img = np.zeros((1080, 1920, 3), np.uint8)
    small = resize_for_processing(img, 960)
    assert small.shape == (540, 960, 3)
    assert img.shape == (1080, 1920, 3)
    assert resize_for_processing(img, None) is img
    assert resize_for_processing(img, 4000) is img


def test_rate_counter() -> None:
    rc = RateCounter(window=10)
    for i in range(31):
        rc.tick(now=i / 30)
    assert abs(rc.rate(now=1.0) - 30.0) < 0.01
    assert rc.rate(now=100.0) == 0.0


def test_latency_tracker() -> None:
    lt = LatencyTracker()
    assert lt.stats() == (0.0, 0.0, 0.0)
    for ms in range(1, 101):
        lt.add_seconds(ms / 1000)
    mean, p95, mx = lt.stats()
    assert abs(mean - 50.5) < 1e-6 and 94 <= p95 <= 96 and abs(mx - 100) < 1e-6


def test_monitor_samples_resources() -> None:
    mon = PerformanceMonitor(sample_interval=0.05)
    mon.start()
    time.sleep(0.2)
    snap = mon.snapshot()
    mon.stop()
    assert snap.rss_mb > 0
    assert snap.gpu_percent is None  # not measured => never fabricated
