from nexus_vision.core.config import PrivacySettings
from nexus_vision.events.bus import EventBus
from nexus_vision.events.types import CameraState, CameraStatusChanged
from nexus_vision.privacy.manager import PrivacyManager


def test_camera_active_tracking() -> None:
    bus = EventBus()
    pm = PrivacyManager(bus, PrivacySettings())
    changes: list[bool] = []
    pm.on_camera_active_changed(changes.append)
    assert not pm.camera_active
    bus.publish(CameraStatusChanged(CameraState.OPENING, 0))
    bus.publish(CameraStatusChanged(CameraState.STREAMING, 0))
    assert pm.camera_active
    bus.publish(CameraStatusChanged(CameraState.STOPPED, 0))
    assert not pm.camera_active
    assert changes == [True, False]
    assert pm.recording_enabled is False
