"""Frame sources. The engine talks only to the :class:`FrameSource` protocol so
capture backends (OpenCV, Media Foundation via native code, files, synthetic)
can be swapped without touching the engine or the UI."""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from nexus_vision.core.types import ImageArray

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CaptureFormat:
    width: int
    height: int
    fps: float


class FrameSource(Protocol):
    def open(self, requested: CaptureFormat) -> CaptureFormat:
        """Open the device and return the format it *actually* delivers.
        Raises :class:`CameraOpenError` on failure."""
        ...

    def read(self) -> ImageArray | None:
        """Blocking read of one frame; ``None`` signals a read failure."""
        ...

    def close(self) -> None:
        """Release the device handle. Must be idempotent."""
        ...


class CameraOpenError(RuntimeError):
    pass


def resolve_backend(name: str) -> int:
    import cv2

    if name == "auto":
        if sys.platform == "win32":
            return int(cv2.CAP_MSMF)
        if sys.platform.startswith("linux"):
            return int(cv2.CAP_V4L2)
        return int(cv2.CAP_ANY)
    return int(
        {
            "msmf": cv2.CAP_MSMF,
            "dshow": cv2.CAP_DSHOW,
            "v4l2": cv2.CAP_V4L2,
            "any": cv2.CAP_ANY,
        }[name]
    )


class OpenCVSource:
    """Webcam capture through OpenCV ``VideoCapture``."""

    def __init__(self, device_index: int, backend: str = "auto") -> None:
        self.device_index = device_index
        self.backend = backend
        self._cap: object | None = None

    def open(self, requested: CaptureFormat) -> CaptureFormat:
        import cv2

        cap = cv2.VideoCapture(self.device_index, resolve_backend(self.backend))
        if not cap.isOpened():
            cap.release()
            raise CameraOpenError(f"Camera {self.device_index} could not be opened")
        # MJPG is required by most USB webcams to reach 1080p30 over USB 2.0.
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))  # type: ignore[attr-defined]
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, requested.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, requested.height)
        cap.set(cv2.CAP_PROP_FPS, requested.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        ok, img = cap.read()
        if not ok or img is None:
            cap.release()
            raise CameraOpenError(f"Camera {self.device_index} opened but delivered no frame")
        actual = CaptureFormat(
            width=int(img.shape[1]),
            height=int(img.shape[0]),
            fps=float(cap.get(cv2.CAP_PROP_FPS) or 0.0),
        )
        self._cap = cap
        return actual

    def read(self) -> ImageArray | None:
        cap = self._cap
        if cap is None:
            return None
        ok, img = cap.read()  # type: ignore[attr-defined]
        return img if ok else None

    def close(self) -> None:
        cap, self._cap = self._cap, None
        if cap is not None:
            cap.release()  # type: ignore[attr-defined]


class SyntheticSource:
    """Deterministic generated frames for tests, demos and CI (no camera needed).

    ``fail_after`` makes reads fail after N frames to simulate an unplugged device;
    ``open_failures`` makes the first N opens fail to exercise reconnection.
    """

    def __init__(
        self,
        fail_after: int | None = None,
        open_failures: int = 0,
        native: CaptureFormat | None = None,
        realtime: bool = True,
    ) -> None:
        self.fail_after = fail_after
        self.open_failures = open_failures
        self.native = native
        self.realtime = realtime
        self.open_calls = 0
        self.close_calls = 0
        self.is_open = False
        self._fmt = CaptureFormat(640, 480, 30.0)
        self._count = 0
        self._next_t = 0.0
        self._bg: ImageArray | None = None

    def open(self, requested: CaptureFormat) -> CaptureFormat:
        self.open_calls += 1
        if self.open_calls <= self.open_failures:
            raise CameraOpenError("synthetic open failure")
        self._fmt = self.native or requested
        self._count = 0
        self._next_t = time.perf_counter()
        self.is_open = True
        return self._fmt

    def read(self) -> ImageArray | None:
        if not self.is_open:
            return None
        if self.fail_after is not None and self._count >= self.fail_after:
            return None
        if self.realtime:
            self._next_t += 1.0 / self._fmt.fps
            delay = self._next_t - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
        img = self._background().copy()
        w, h = self._fmt.width, self._fmt.height
        size = max(8, h // 12)
        x = (self._count * 8) % max(1, w - size)
        y = h // 2 - size // 2
        img[y : y + size, x : x + size] = (255, 200, 0)  # moving marker (BGR)
        self._count += 1
        return img

    def _background(self) -> ImageArray:
        """Static test pattern, generated once per format."""
        key = (self._fmt.width, self._fmt.height)
        if self._bg is None or self._bg.shape[:2] != key[::-1]:
            w, h = key
            ramp = np.linspace(20, 70, w, dtype=np.float32)
            bg = np.empty((h, w, 3), dtype=np.uint8)
            bg[:, :, 0] = ramp.astype(np.uint8)[None, :] + 10
            bg[:, :, 1] = (ramp * 0.4).astype(np.uint8)[None, :]
            bg[:, :, 2] = 12
            step = max(16, w // 24)
            bg[::step, :] = (90, 70, 40)
            bg[:, ::step] = (90, 70, 40)
            self._bg = bg
        return self._bg

    def close(self) -> None:
        self.close_calls += 1
        self.is_open = False
