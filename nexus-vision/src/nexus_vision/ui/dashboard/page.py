"""Overview page: system status at a glance."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from nexus_vision.bootstrap import AppContext
from nexus_vision.events.types import CameraStatusChanged
from nexus_vision.hardware.capability import HardwareReport
from nexus_vision.hardware.report_cli import format_report
from nexus_vision.ui.bridge import QtEventBridge
from nexus_vision.ui.widgets import Card, StatCard


class OverviewPage(QWidget):
    def __init__(
        self, ctx: AppContext, bridge: QtEventBridge, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        title = QLabel("Overview")
        title.setObjectName("PageTitle")
        sub = QLabel("All processing runs locally on this computer. Nothing is uploaded.")
        sub.setObjectName("Dim")
        root.addWidget(title)
        root.addWidget(sub)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.camera_card = StatCard("Camera", "Off")
        self.inference_card = StatCard("Inference device", "Probing...")
        self.cpu_card = StatCard("CPU (process)", "-")
        self.ram_card = StatCard("Memory", "-")
        self.gpu_card = StatCard("GPU utilisation", "n/a", "not measured in this build")
        self.modules_card = StatCard("AI modules", "0 active", "Planned from Phase 3")
        cards = (
            self.camera_card,
            self.inference_card,
            self.cpu_card,
            self.ram_card,
            self.gpu_card,
            self.modules_card,
        )
        for i, c in enumerate(cards):
            grid.addWidget(c, i // 3, i % 3)
        root.addLayout(grid)

        self.hw_card = Card("Hardware capability report")
        self.hw_text = QLabel("Running real inference probes...")
        self.hw_text.setObjectName("Dim")
        self.hw_text.setStyleSheet(
            "font-family: Consolas, 'DejaVu Sans Mono', monospace; font-size: 12px;"
        )
        self.hw_text.setWordWrap(True)
        self.hw_card.body.addWidget(self.hw_text)
        root.addWidget(self.hw_card)
        root.addStretch(1)

        bridge.camera_status.connect(self._on_camera)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._hw_shown = False

    def _on_camera(self, ev: CameraStatusChanged) -> None:
        self.camera_card.set(ev.state.value.capitalize(), ev.message)

    def _tick(self) -> None:
        snap = self.ctx.monitor.snapshot()
        self.cpu_card.set(
            f"{snap.process_cpu_percent:.0f}%", f"system {snap.system_cpu_percent:.0f}%"
        )
        self.ram_card.set(f"{snap.rss_mb:.0f} MB", "resident set size")
        report = self.ctx.hardware.report
        if report is not None and not self._hw_shown:
            self.show_report(report)

    def show_report(self, report: HardwareReport) -> None:
        self._hw_shown = True
        best = report.best_provider().replace("ExecutionProvider", "")
        if report.gpu_acceleration_verified():
            self.inference_card.set(best, "GPU inference verified by probe")
        else:
            self.inference_card.set("CPU", "no GPU provider passed verification")
        self.hw_text.setText(format_report(report))
