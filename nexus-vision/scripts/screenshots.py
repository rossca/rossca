"""Render UI screenshots with the *synthetic* camera feed (no real camera).

QT_QPA_PLATFORM=offscreen python scripts/screenshots.py docs/screenshots
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication

from nexus_vision.bootstrap import build_context
from nexus_vision.camera.discovery import CameraDevice
from nexus_vision.camera.source import CaptureFormat, SyntheticSource
from nexus_vision.core.config import SettingsStore
from nexus_vision.ui.main_window import MainWindow
from nexus_vision.ui.theme import stylesheet


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyleSheet(stylesheet())
    tmp = out / ".settings.json"
    ctx = build_context(SettingsStore(tmp), lambda _i: SyntheticSource())
    ctx.container.start_all()
    win = MainWindow(ctx, lambda: [CameraDevice(0, "Synthetic test feed", 1280, 720)])
    win.resize(1440, 900)
    win.show()
    ctx.hardware.wait(30)
    pump(app, 0.5)
    win.live.res_combo.setCurrentIndex(win.live.res_combo.findData("1280x720"))
    ctx.camera.open(0, CaptureFormat(1280, 720, 30.0))
    pump(app, 2.5)
    for name in ("Overview", "Live Vision", "Visual Memory", "Settings"):
        win.navigate(name)
        pump(app, 0.6)
        win.grab().save(str(out / f"{name.lower().replace(' ', '_')}.png"))
    win.close()
    tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots"))
