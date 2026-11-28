"""Event types published on the bus."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class CameraState(StrEnum):
    IDLE = "idle"
    OPENING = "opening"
    STREAMING = "streaming"
    RECONNECTING = "reconnecting"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(frozen=True)
class CameraStatusChanged:
    state: CameraState
    device_index: int | None
    message: str = ""
    # What the device actually delivered (may differ from what was requested).
    actual_width: int | None = None
    actual_height: int | None = None
    actual_fps: float | None = None
