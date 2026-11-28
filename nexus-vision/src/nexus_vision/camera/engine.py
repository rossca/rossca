"""Camera Engine: owns the capture thread and the device handle.

* Capture runs on a dedicated thread; nothing here touches the UI.
* Frames are offered to registered sinks (the frame pipeline) and never queued
  without bound.
* Read failures trigger reconnection with exponential backoff.
* The requested format is applied once at open; whatever the device actually
  delivers is reported verbatim in :class:`CameraStatusChanged` - the engine
  never resizes or silently substitutes the capture resolution.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from nexus_vision.camera.source import CameraOpenError, CaptureFormat, FrameSource
from nexus_vision.core.types import Frame
from nexus_vision.events.bus import EventBus
from nexus_vision.events.types import CameraState, CameraStatusChanged

log = logging.getLogger(__name__)

SourceFactory = Callable[[int], FrameSource]
FrameSink = Callable[[Frame], object]


class CameraEngine:
    name = "camera-engine"

    def __init__(
        self,
        bus: EventBus,
        source_factory: SourceFactory,
        *,
        max_consecutive_failures: int = 10,
        reconnect: bool = True,
        backoff_initial: float = 0.5,
        backoff_max: float = 8.0,
        on_frame_captured: Callable[[Frame], None] | None = None,
    ) -> None:
        self._bus = bus
        self._source_factory = source_factory
        self._max_failures = max_consecutive_failures
        self._reconnect = reconnect
        self._backoff_initial = backoff_initial
        self._backoff_max = backoff_max
        self._on_frame_captured = on_frame_captured
        self._sinks: list[FrameSink] = []
        self._sinks_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._state = CameraState.IDLE
        self._device_index: int | None = None
        self._actual: CaptureFormat | None = None
        self._lifecycle_lock = threading.Lock()

    # -- Service protocol -------------------------------------------------
    def start(self) -> None:
        """The engine is started on demand via :meth:`open`; nothing to do here."""

    def stop(self, timeout: float = 5.0) -> None:
        self.close(timeout)

    # -- Public API ---------------------------------------------------------
    @property
    def state(self) -> CameraState:
        return self._state

    @property
    def actual_format(self) -> CaptureFormat | None:
        return self._actual

    @property
    def device_index(self) -> int | None:
        return self._device_index

    def add_sink(self, sink: FrameSink) -> None:
        with self._sinks_lock:
            self._sinks.append(sink)

    def remove_sink(self, sink: FrameSink) -> None:
        with self._sinks_lock:
            if sink in self._sinks:
                self._sinks.remove(sink)

    def open(self, device_index: int, requested: CaptureFormat) -> None:
        """Start streaming from ``device_index``. Returns immediately; progress is
        reported through :class:`CameraStatusChanged` events."""
        with self._lifecycle_lock:
            self._close_locked(5.0)
            self._stop.clear()
            self._device_index = device_index
            self._thread = threading.Thread(
                target=self._run,
                args=(device_index, requested),
                name=f"camera-{device_index}",
                daemon=True,
            )
            self._thread.start()

    def close(self, timeout: float = 5.0) -> None:
        with self._lifecycle_lock:
            self._close_locked(timeout)

    # -- Internals --------------------------------------------------------
    def _close_locked(self, timeout: float) -> None:
        thread = self._thread
        if thread is None:
            return
        self._stop.set()
        thread.join(timeout)
        if thread.is_alive():
            # A driver stuck in read(): the thread is a daemon and will release
            # the handle when read() returns. Report rather than hide it.
            log.error("Camera thread did not stop within %.1fs", timeout)
        self._thread = None
        self._set_state(CameraState.STOPPED, "Camera stopped")

    def _set_state(self, state: CameraState, message: str = "") -> None:
        self._state = state
        fmt = self._actual
        self._bus.publish(
            CameraStatusChanged(
                state=state,
                device_index=self._device_index,
                message=message,
                actual_width=fmt.width if fmt else None,
                actual_height=fmt.height if fmt else None,
                actual_fps=fmt.fps if fmt else None,
            )
        )

    def _run(self, device_index: int, requested: CaptureFormat) -> None:
        backoff = self._backoff_initial
        seq = 0
        first_attempt = True
        while not self._stop.is_set():
            source = self._source_factory(device_index)
            try:
                self._set_state(
                    CameraState.OPENING if first_attempt else CameraState.RECONNECTING,
                    f"Opening camera {device_index}",
                )
                first_attempt = False
                try:
                    self._actual = source.open(requested)
                except CameraOpenError as exc:
                    log.warning("%s", exc)
                    if not self._reconnect:
                        self._set_state(CameraState.ERROR, str(exc))
                        return
                    self._set_state(CameraState.RECONNECTING, f"{exc}; retrying in {backoff:.1f}s")
                    if self._stop.wait(backoff):
                        return
                    backoff = min(backoff * 2, self._backoff_max)
                    continue

                backoff = self._backoff_initial
                self._set_state(CameraState.STREAMING, format_message(requested, self._actual))
                seq = self._stream(source, device_index, seq)
                if self._stop.is_set():
                    return
                if not self._reconnect:
                    self._set_state(CameraState.ERROR, "Camera stopped delivering frames")
                    return
                self._set_state(CameraState.RECONNECTING, "Camera stopped delivering frames")
                if self._stop.wait(backoff):
                    return
            except Exception as exc:  # never let the capture thread die silently
                log.exception("Unexpected camera error")
                self._set_state(CameraState.ERROR, f"Unexpected camera error: {exc}")
                if not self._reconnect or self._stop.wait(backoff):
                    return
                backoff = min(backoff * 2, self._backoff_max)
            finally:
                source.close()

    def _stream(self, source: FrameSource, device_index: int, seq: int) -> int:
        failures = 0
        while not self._stop.is_set():
            img = source.read()
            if img is None:
                failures += 1
                if failures >= self._max_failures:
                    return seq
                continue
            failures = 0
            seq += 1
            frame = Frame(
                seq=seq,
                image=img,
                captured_at=time.perf_counter(),
                wall_time=time.time(),
                device_index=device_index,
            )
            if self._on_frame_captured is not None:
                self._on_frame_captured(frame)
            with self._sinks_lock:
                sinks = list(self._sinks)
            for sink in sinks:
                try:
                    sink(frame)
                except Exception:
                    log.exception("Frame sink %r failed", sink)
        return seq


def format_message(requested: CaptureFormat, actual: CaptureFormat | None) -> str:
    """Describe the negotiated format, calling out any difference explicitly."""
    req = f"{requested.width}x{requested.height}@{requested.fps:g}"
    if actual is None:
        return f"Requested {req}"
    act = f"{actual.width}x{actual.height}@{actual.fps:g}"
    if (actual.width, actual.height) != (requested.width, requested.height):
        return f"Device delivers {act} (requested {req}); resolution not supported as requested"
    return f"Streaming {act}"
