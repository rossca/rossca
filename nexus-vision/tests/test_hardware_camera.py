"""Physical-camera tests. Skipped by default; run on the target machine with:

pytest -m hardware
"""

import pytest

from conftest import wait_until
from nexus_vision.camera.discovery import discover_cameras
from nexus_vision.camera.engine import CameraEngine
from nexus_vision.camera.source import CaptureFormat, OpenCVSource
from nexus_vision.core.types import Frame
from nexus_vision.events.bus import EventBus
from nexus_vision.events.types import CameraState, CameraStatusChanged

pytestmark = pytest.mark.hardware


def test_first_camera_streams_1080p_and_releases() -> None:
    devices = discover_cameras()
    if not devices:
        pytest.skip("no camera connected")
    bus = EventBus()
    events: list[CameraStatusChanged] = []
    bus.subscribe(CameraStatusChanged, events.append)
    engine = CameraEngine(bus, lambda i: OpenCVSource(i))
    frames: list[Frame] = []
    engine.add_sink(frames.append)
    engine.open(devices[0].index, CaptureFormat(1920, 1080, 30))
    assert wait_until(lambda: len(frames) >= 60, timeout=15)
    engine.close()
    streaming = next(e for e in events if e.state is CameraState.STREAMING)
    print(f"\nDelivered: {streaming.message}")
    # The device must be reopenable, which proves the handle was released.
    again = OpenCVSource(devices[0].index)
    again.open(CaptureFormat(640, 480, 30))
    again.close()
