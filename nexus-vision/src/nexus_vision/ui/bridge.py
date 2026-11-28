"""Moves events from worker threads onto the Qt GUI thread."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from nexus_vision.events.bus import EventBus, Subscription
from nexus_vision.events.types import CameraStatusChanged


class QtEventBridge(QObject):
    # Signals emitted from other threads are delivered via queued connections.
    camera_status = Signal(object)

    def __init__(self, bus: EventBus) -> None:
        super().__init__()
        self._subs: list[Subscription] = [
            bus.subscribe(CameraStatusChanged, self.camera_status.emit),
        ]

    def detach(self) -> None:
        for sub in self._subs:
            sub.cancel()
        self._subs.clear()
