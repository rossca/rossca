"""Qt application startup."""

from __future__ import annotations

import logging
import sys

from nexus_vision.bootstrap import build_context
from nexus_vision.camera.discovery import CameraDevice
from nexus_vision.camera.source import FrameSource, SyntheticSource
from nexus_vision.core.config import SettingsStore
from nexus_vision.core.logging_setup import configure_logging
from nexus_vision.core.paths import config_path, log_dir

log = logging.getLogger(__name__)


def run(synthetic: bool = False) -> int:
    from PySide6.QtWidgets import QApplication

    from nexus_vision.ui.main_window import MainWindow
    from nexus_vision.ui.theme import stylesheet

    configure_logging(log_dir())
    app = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(app, QApplication)
    app.setApplicationName("NEXUS VISION")
    app.setStyleSheet(stylesheet())

    factory = None
    discoverer = None
    if synthetic:

        def synthetic_factory(_index: int) -> FrameSource:
            return SyntheticSource()

        factory = synthetic_factory

        def synthetic_discoverer() -> list[CameraDevice]:
            return [CameraDevice(0, "Synthetic test feed", 640, 480)]

        discoverer = synthetic_discoverer

    ctx = build_context(SettingsStore(config_path()), factory)
    ctx.container.start_all()
    window = MainWindow(ctx, discoverer)
    window.show()
    log.info("NEXUS VISION started (synthetic=%s)", synthetic)
    code = app.exec()
    ctx.shutdown()  # idempotent; covers exits that bypass closeEvent
    return int(code)
