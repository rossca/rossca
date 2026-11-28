import threading

from conftest import wait_until
from nexus_vision.camera.engine import CameraEngine, format_message
from nexus_vision.camera.source import CaptureFormat, SyntheticSource
from nexus_vision.core.types import Frame
from nexus_vision.events.bus import EventBus
from nexus_vision.events.types import CameraState, CameraStatusChanged

REQ = CaptureFormat(320, 240, 60.0)


def make(source_factory, **kw):  # type: ignore[no-untyped-def]
    bus = EventBus()
    events: list[CameraStatusChanged] = []
    bus.subscribe(CameraStatusChanged, events.append)
    engine = CameraEngine(bus, source_factory, backoff_initial=0.01, backoff_max=0.05, **kw)
    return engine, events


def test_streams_frames_and_releases_device() -> None:
    src = SyntheticSource()
    engine, events = make(lambda _i: src)
    frames: list[Frame] = []
    engine.add_sink(frames.append)
    engine.open(0, REQ)
    assert wait_until(lambda: len(frames) >= 10)
    engine.close()
    assert engine.state is CameraState.STOPPED
    assert src.close_calls >= 1 and not src.is_open
    states = [e.state for e in events]
    assert states[0] is CameraState.OPENING
    assert CameraState.STREAMING in states
    assert states[-1] is CameraState.STOPPED
    seqs = [f.seq for f in frames]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    assert frames[0].width == 320 and frames[0].height == 240


def test_reports_actual_format_without_changing_it() -> None:
    native = CaptureFormat(640, 480, 30.0)
    engine, events = make(lambda _i: SyntheticSource(native=native))
    frames: list[Frame] = []
    engine.add_sink(frames.append)
    engine.open(0, CaptureFormat(1920, 1080, 30.0))
    assert wait_until(lambda: len(frames) >= 2)
    engine.close()
    streaming = next(e for e in events if e.state is CameraState.STREAMING)
    assert (streaming.actual_width, streaming.actual_height) == (640, 480)
    assert "requested 1920x1080" in streaming.message
    assert frames[0].width == 640  # delivered as-is, not resized


def test_format_message_match() -> None:
    assert format_message(REQ, REQ).startswith("Streaming 320x240")


def test_reconnects_after_disconnect() -> None:
    sources: list[SyntheticSource] = []

    def factory(_i: int) -> SyntheticSource:
        s = SyntheticSource(fail_after=5 if not sources else None)
        sources.append(s)
        return s

    engine, events = make(factory, max_consecutive_failures=2)
    frames: list[Frame] = []
    engine.add_sink(frames.append)
    engine.open(0, REQ)
    assert wait_until(lambda: len(sources) >= 2 and len(frames) >= 15)
    engine.close()
    assert CameraState.RECONNECTING in [e.state for e in events]
    assert all(not s.is_open for s in sources)
    # Sequence numbers keep increasing across reconnects.
    assert frames[-1].seq > 15 - 1


def test_retries_failed_open_with_backoff() -> None:
    src = SyntheticSource(open_failures=3)
    engine, _events = make(lambda _i: src)
    got = threading.Event()
    engine.add_sink(lambda _f: got.set())
    engine.open(0, REQ)
    assert got.wait(5)
    engine.close()
    assert src.open_calls == 4


def test_no_reconnect_reports_error() -> None:
    engine, events = make(lambda _i: SyntheticSource(open_failures=99), reconnect=False)
    engine.open(0, REQ)
    assert wait_until(lambda: any(e.state is CameraState.ERROR for e in events))
    engine.close()


def test_failing_sink_does_not_stop_capture() -> None:
    engine, _ = make(lambda _i: SyntheticSource())
    good: list[Frame] = []

    def bad(_f: Frame) -> None:
        raise RuntimeError("sink failure")

    engine.add_sink(bad)
    engine.add_sink(good.append)
    engine.open(0, REQ)
    assert wait_until(lambda: len(good) >= 5)
    engine.close()


def test_reopen_switches_device_and_close_is_idempotent() -> None:
    opened: list[int] = []

    def factory(i: int) -> SyntheticSource:
        opened.append(i)
        return SyntheticSource()

    engine, _ = make(factory)
    frames: list[Frame] = []
    engine.add_sink(frames.append)
    engine.open(0, REQ)
    assert wait_until(lambda: len(frames) >= 2)
    engine.open(1, REQ)
    assert wait_until(lambda: any(f.device_index == 1 for f in frames))
    engine.close()
    engine.close()
    assert opened == [0, 1]
    assert threading.active_count() < 50
