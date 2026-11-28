"""Main window: sidebar navigation, page stack and the always-visible camera indicator."""

from __future__ import annotations

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_vision import __version__
from nexus_vision.bootstrap import AppContext
from nexus_vision.events.types import CameraState, CameraStatusChanged
from nexus_vision.ui.bridge import QtEventBridge
from nexus_vision.ui.dashboard.page import OverviewPage
from nexus_vision.ui.live_vision.page import Discoverer, LiveVisionPage
from nexus_vision.ui.placeholder import PlannedPage
from nexus_vision.ui.settings.page import SettingsPage
from nexus_vision.ui.theme import STATE_COLORS, TOKENS
from nexus_vision.ui.widgets import StatusDot

NAV = (
    "Overview",
    "Live Vision",
    "AI Modules",
    "Visual Memory",
    "Automations",
    "Analytics",
    "Plugin Center",
    "Premium",
    "Settings",
)

PLANNED = {
    "AI Modules": (
        "Phases 3-5, 7",
        "Object detection & tracking, hands, face landmarks, pose, "
        "motion zones and on-demand scene understanding.",
    ),
    "Visual Memory": (
        "Phase 6",
        "SQLite event timeline with search, filters, export, retention policies and deletion.",
    ),
    "Automations": (
        "Phase 8",
        "Trigger -> conditions -> actions rules with an allow-listed "
        "action set. No shell execution.",
    ),
    "Analytics": (
        "Phases 6 & 11",
        "Historical metrics and benchmark results. Live metrics "
        "are available on Overview and Live Vision.",
    ),
    "Plugin Center": (
        "Phase 9",
        "Manifest-based plugin SDK, compatibility checker and "
        "out-of-process execution for third-party plugins.",
    ),
    "Premium": (
        "Phase 10",
        "Optional, separately distributed modules with offline license "
        "validation. The open-source core stays fully functional.",
    ),
}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext, discoverer: Discoverer | None = None) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"NEXUS VISION {__version__}")
        self.resize(1440, 900)
        self.bridge = QtEventBridge(ctx.bus)

        root = QWidget()
        root.setObjectName("Root")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        side.setSpacing(2)
        brand = QLabel("NEXUS VISION")
        brand.setObjectName("Brand")
        side.addWidget(brand)

        self.stack = QStackedWidget()
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.pages: dict[str, QWidget] = {}

        self.live = LiveVisionPage(ctx, self.bridge, discoverer)
        self.overview = OverviewPage(ctx, self.bridge)
        self.settings_page = SettingsPage(ctx, self.set_reduced_motion)
        for i, name in enumerate(NAV):
            page: QWidget
            if name == "Overview":
                page = self.overview
            elif name == "Live Vision":
                page = self.live
            elif name == "Settings":
                page = self.settings_page
            else:
                phase, summary = PLANNED[name]
                page = PlannedPage(name, phase, summary)
            self.pages[name] = page
            self.stack.addWidget(page)
            btn = QPushButton(name)
            btn.setObjectName("Nav")
            btn.setCheckable(True)
            self.nav_group.addButton(btn, i)
            side.addWidget(btn)
        self.nav_group.idClicked.connect(self.stack.setCurrentIndex)
        self.nav_group.button(0).setChecked(True)
        side.addStretch(1)

        # Camera indicator: visible from every page (privacy requirement).
        indicator = QHBoxLayout()
        indicator.setContentsMargins(16, 0, 16, 0)
        self.camera_dot = StatusDot(size=8)
        self.camera_label = QLabel("Camera off")
        self.camera_label.setObjectName("Dim")
        indicator.addWidget(self.camera_dot)
        indicator.addWidget(self.camera_label, 1)
        side.addLayout(indicator)
        local = QLabel("Local processing only")
        local.setObjectName("Dim")
        local.setContentsMargins(18, 4, 16, 0)
        side.addWidget(local)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.bridge.camera_status.connect(self._on_camera)
        self.set_reduced_motion(ctx.settings.ui.reduced_motion)
        geom = ctx.settings.ui.window_geometry
        if geom:
            self.restoreGeometry(QByteArray.fromBase64(geom.encode()))

    def navigate(self, name: str) -> None:
        idx = NAV.index(name)
        self.nav_group.button(idx).setChecked(True)
        self.stack.setCurrentIndex(idx)

    def set_reduced_motion(self, reduced: bool) -> None:
        self.camera_dot.set_reduced_motion(reduced)
        self.live.set_reduced_motion(reduced)

    def _on_camera(self, ev: CameraStatusChanged) -> None:
        active = ev.state in (CameraState.STREAMING, CameraState.OPENING, CameraState.RECONNECTING)
        self.camera_dot.set_state(STATE_COLORS[ev.state.value], active)
        self.camera_label.setText("CAMERA ACTIVE" if active else f"Camera {ev.state.value}")
        self.camera_label.setStyleSheet(f"color: {TOKENS['ok']};" if active else "")

    def closeEvent(self, event: QCloseEvent) -> None:
        self.ctx.settings.ui.window_geometry = bytes(self.saveGeometry().toBase64().data()).decode()
        self.bridge.detach()
        self.ctx.shutdown()
        super().closeEvent(event)
