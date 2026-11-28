"""Privacy Manager: single source of truth for "is the camera on?" and for the
local-only data policy. The UI binds its always-visible camera indicator here."""

from __future__ import annotations

import threading
from collections.abc import Callable

from nexus_vision.core.config import PrivacySettings
from nexus_vision.events.bus import EventBus
from nexus_vision.events.types import CameraState, CameraStatusChanged

ACTIVE_STATES = {CameraState.OPENING, CameraState.STREAMING, CameraState.RECONNECTING}


class PrivacyManager:
    name = "privacy-manager"

    def __init__(self, bus: EventBus, settings: PrivacySettings) -> None:
        self.settings = settings
        self._camera_active = False
        self._lock = threading.Lock()
        self._listeners: list[Callable[[bool], None]] = []
        self._sub = bus.subscribe(CameraStatusChanged, self._on_camera)

    def start(self) -> None:
        pass

    def stop(self, timeout: float = 5.0) -> None:
        self._sub.cancel()

    @property
    def camera_active(self) -> bool:
        with self._lock:
            return self._camera_active

    @property
    def recording_enabled(self) -> bool:
        """Continuous recording does not exist in this build. Snapshots are off
        unless the user enables them explicitly."""
        return False

    def on_camera_active_changed(self, cb: Callable[[bool], None]) -> None:
        self._listeners.append(cb)

    def _on_camera(self, ev: CameraStatusChanged) -> None:
        active = ev.state in ACTIVE_STATES
        with self._lock:
            changed = active != self._camera_active
            self._camera_active = active
        if changed:
            for cb in list(self._listeners):
                cb(active)
