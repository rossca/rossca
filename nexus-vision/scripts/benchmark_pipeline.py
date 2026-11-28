"""Pipeline micro-benchmark using the synthetic source (no camera, no models).

Measures what the *framework* costs: capture-thread throughput, fan-out latency
to consumers, drop behaviour under a slow consumer, and the cost of producing a
downscaled processing copy. It says nothing about real camera or model
performance - those baselines must be recorded on the target machine.

    python scripts/benchmark_pipeline.py --width 1920 --height 1080 --seconds 10
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nexus_vision.camera.engine import CameraEngine
from nexus_vision.camera.source import CaptureFormat, SyntheticSource
from nexus_vision.core.pipeline import FramePipeline, resize_for_processing
from nexus_vision.core.types import Frame
from nexus_vision.events.bus import EventBus
from nexus_vision.performance.monitor import PerformanceMonitor


class Resize:
    name = "resize_960"

    def process(self, f: Frame) -> None:
        resize_for_processing(f.image, 960)


class Sleepy:
    name = "slow_50ms"

    def process(self, f: Frame) -> None:
        time.sleep(0.05)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--seconds", type=float, default=10)
    args = ap.parse_args()

    mon = PerformanceMonitor(sample_interval=0.5)
    pipe = FramePipeline(mon)
    pipe.add_consumer(Resize())
    pipe.add_consumer(Sleepy())
    cam = CameraEngine(
        EventBus(), lambda _i: SyntheticSource(), on_frame_captured=lambda _f: mon.capture.tick()
    )
    cam.add_sink(pipe.submit)
    mon.start()
    pipe.start()
    cam.open(0, CaptureFormat(args.width, args.height, args.fps))
    time.sleep(args.seconds)
    snap = mon.snapshot()
    cam.close()
    pipe.stop()
    mon.stop()
    result = {
        "machine": platform.platform(),
        "python": platform.python_version(),
        "capture": f"{args.width}x{args.height}@{args.fps:g} synthetic",
        "capture_fps": round(snap.capture_fps, 2),
        "process_cpu_percent": round(snap.process_cpu_percent, 1),
        "rss_mb": round(snap.rss_mb, 1),
        "consumers": [
            {
                "name": c.name,
                "fps": round(c.fps, 2),
                "latency_mean_ms": round(c.latency_mean_ms, 2),
                "latency_p95_ms": round(c.latency_p95_ms, 2),
                "dropped": c.dropped,
            }
            for c in snap.consumers
        ],
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
