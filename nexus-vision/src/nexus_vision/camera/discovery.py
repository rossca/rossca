"""Camera discovery.

OpenCV exposes no portable device-enumeration API, so devices are discovered by
probing indices. Friendly device names are not available through OpenCV; a
native Media Foundation enumerator is planned (see docs/ROADMAP.md).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from nexus_vision.camera.source import resolve_backend

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CameraDevice:
    index: int
    name: str
    default_width: int
    default_height: int


def discover_cameras(max_index: int = 6, backend: str = "auto") -> list[CameraDevice]:
    """Probe device indices ``0..max_index-1``. Each probe opens and immediately
    releases the device. Do not call while the engine is streaming from a device."""
    import cv2

    devices: list[CameraDevice] = []
    api = resolve_backend(backend)
    # Probing absent indices is expected to fail; keep OpenCV from logging each miss.
    previous = cv2.utils.logging.getLogLevel()
    cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    for index in range(max_index):
        cap = cv2.VideoCapture(index, api)
        try:
            if not cap.isOpened():
                continue
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            devices.append(CameraDevice(index, f"Camera {index}", w, h))
        except Exception:
            log.exception("Probing camera %d failed", index)
        finally:
            cap.release()
    cv2.utils.logging.setLogLevel(previous)
    return devices
