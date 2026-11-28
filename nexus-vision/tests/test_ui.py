"""UI smoke tests (offscreen Qt) using the synthetic camera feed."""

import time

import pytest

pytest.importorskip("PySide6")

from nexus_vision.bootstrap import build_context
from nexus_vision.camera.discovery import CameraDevice
from nexus_vision.camera.source import SyntheticSource
from nexus_vision.core.config import SettingsStore
from nexus_vision.core.paths import config_path
from nexus_vision.events.types import CameraState
from nexus_vision.ui.main_window import NAV, MainWindow


@pytest.fixture
def window(qtbot):  # type: ignore[no-untyped-def]
    ctx = build_context(SettingsStore(config_path()), lambda _i: SyntheticSource())
    ctx.settings.camera.width, ctx.settings.camera.height = 640, 480
    ctx.container.start_all()
    win = MainWindow(ctx, lambda: [CameraDevice(0, "Synthetic", 640, 480)])
    qtbot.addWidget(win)
    win.show()
    yield win
    win.close()


def test_navigation_has_all_sections(window) -> None:  # type: ignore[no-untyped-def]
    assert window.stack.count() == len(NAV) == 9
    for name in NAV:
        window.navigate(name)
        assert window.stack.currentWidget() is window.pages[name]


def test_live_preview_and_ui_stays_responsive(window, qtbot) -> None:  # type: ignore[no-untyped-def]
    window.navigate("Live Vision")
    live = window.live
    qtbot.waitUntil(lambda: live.start_btn.isEnabled(), timeout=3000)
    live.start_camera()
    qtbot.waitUntil(lambda: live.video.frames_rendered >= 10, timeout=5000)
    assert window.camera_label.text() == "CAMERA ACTIVE"
    assert window.ctx.privacy.camera_active

    # Event-loop latency while streaming: a 0-ms timer must fire promptly.
    t0 = time.perf_counter()
    fired: list[float] = []
    from PySide6.QtCore import QTimer

    QTimer.singleShot(0, lambda: fired.append(time.perf_counter() - t0))
    qtbot.waitUntil(lambda: bool(fired), timeout=1000)
    assert fired[0] < 0.1

    live.stop_camera()
    qtbot.waitUntil(lambda: window.ctx.camera.state is CameraState.STOPPED, timeout=3000)
    qtbot.waitUntil(lambda: window.camera_label.text() != "CAMERA ACTIVE", timeout=2000)
    assert not window.ctx.privacy.camera_active


def test_reduced_motion_stops_animation(window, qtbot) -> None:  # type: ignore[no-untyped-def]
    live = window.live
    qtbot.waitUntil(lambda: live.start_btn.isEnabled(), timeout=3000)
    live.start_camera()
    qtbot.waitUntil(lambda: window.camera_dot.is_animating(), timeout=3000)
    window.settings_page.reduced_motion.setChecked(True)
    assert not window.camera_dot.is_animating()
    assert window.ctx.settings.ui.reduced_motion is True
    live.stop_camera()


def test_close_releases_camera_and_saves_settings(qtbot) -> None:  # type: ignore[no-untyped-def]
    src = SyntheticSource()
    ctx = build_context(SettingsStore(config_path()), lambda _i: src)
    ctx.container.start_all()
    win = MainWindow(ctx, lambda: [CameraDevice(0, "Synthetic", 640, 480)])
    qtbot.addWidget(win)
    win.show()
    qtbot.waitUntil(lambda: win.live.start_btn.isEnabled(), timeout=3000)
    win.live.start_camera()
    qtbot.waitUntil(lambda: src.is_open, timeout=3000)
    win.close()
    assert not src.is_open
    assert config_path().exists()


def test_resolution_selection_roundtrips(window) -> None:  # type: ignore[no-untyped-def]
    live = window.live
    assert live.res_combo.currentIndex() >= 0
    assert live.selected_resolution() == (640, 480)
    live.res_combo.setCurrentIndex(live.res_combo.findData("1920x1080"))
    assert live.selected_resolution() == (1920, 1080)


def test_controls_follow_camera_state(window, qtbot) -> None:  # type: ignore[no-untyped-def]
    from nexus_vision.camera.source import CaptureFormat

    live = window.live
    qtbot.waitUntil(live.start_btn.isEnabled, timeout=3000)
    window.ctx.camera.open(0, CaptureFormat(640, 480, 30))  # not via the button
    qtbot.waitUntil(live.stop_btn.isEnabled, timeout=3000)
    assert not live.start_btn.isEnabled() and not live.res_combo.isEnabled()
    live.stop_camera()
    assert live.start_btn.isEnabled() and live.res_combo.isEnabled()
