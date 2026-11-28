"""Typed data models shared across engines."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

ImageArray = npt.NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class Frame:
    """A captured frame. ``image`` is BGR uint8 (OpenCV convention) and must be
    treated as read-only by consumers; it is shared, not copied."""

    seq: int
    image: ImageArray
    captured_at: float  # time.perf_counter() at capture
    wall_time: float  # time.time() at capture
    device_index: int
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def width(self) -> int:
        return int(self.image.shape[1])

    @property
    def height(self) -> int:
        return int(self.image.shape[0])
