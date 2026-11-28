"""Live Vision page: camera selection, format, start/stop and the live preview."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from nexus_vision.bootstrap import AppContext
from nexus_vision.camera.discovery import CameraDevice, discover_cameras
from nexus_vision.camera.source import CaptureFormat
from nexus_vision.events.types import CameraState, CameraStatusChanged
from nexus_vision.performance.metrics import RateCounter
from nexus_vision.ui.bridge import QtEventBridge
from nexus_vision.ui.theme import STATE_COLORS
from nexus_vision.ui.widgets import Card, StatCard, StatusDot, VideoView

log = logging.getLogger(__name__)

RESOLUTIONS = [(1920, 1080), (1280, 720), (960, 540), (640, 480)]
FPS_OPTIONS = [60, 30, 24, 15]

Discoverer = Callable[[], list[CameraDevice]]


class _DiscoverySignals(QObject):
    done = Signal(list)


class LiveVisionPage(QWidget):
    def __init__(
        self,
        ctx: AppContext,
        bridge: QtEventBridge,
        discoverer: Discoverer | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._discoverer = discoverer or (
            lambda: discover_cameras(backend=ctx.settings.camera.backend)
        )
        self._discovery = _DiscoverySignals()
        self._discovery.done.connect(self._on_devices)
        self._discovering = False
        self.preview_rate = RateCounter()

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        title = QLabel("Live Vision")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        # Controls
        controls = Card("Camera")
        row = QHBoxLayout()
        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(200)
        self.refresh_btn = QPushButton("Refresh")
        self.res_combo = QComboBox()
        for w, h in RESOLUTIONS:
            self.res_combo.addItem(f"{w} x {h}", f"{w}x{h}")
        self.fps_combo = QComboBox()
        for f in FPS_OPTIONS:
            self.fps_combo.addItem(f"{f} FPS", f)
        self.start_btn = QPushButton("Start camera")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("Danger")
        self.stop_btn.setEnabled(False)
        for wdg in (
            QLabel("Device"),
            self.device_combo,
            self.refresh_btn,
            QLabel("Resolution"),
            self.res_combo,
            QLabel("Rate"),
            self.fps_combo,
        ):
            row.addWidget(wdg)
        row.addStretch(1)
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        controls.body.addLayout(row)
        status_row = QHBoxLayout()
        self.status_dot = StatusDot()
        self.status_label = QLabel("Camera off")
        self.status_label.setObjectName("Dim")
        self.status_label.setWordWrap(True)
        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label, 1)
        controls.body.addLayout(status_row)
        root.addWidget(controls)

        self.video = VideoView()
        video_card = Card()
        video_card.body.addWidget(self.video)
        root.addWidget(video_card, 1)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.capture_card = StatCard("Capture FPS")
        self.preview_card = StatCard("Preview FPS")
        self.format_card = StatCard("Delivered format")
        self.drop_card = StatCard("Frames")
        for i, c in enumerate(
            (self.capture_card, self.preview_card, self.format_card, self.drop_card)
        ):
            stats.addWidget(c, 0, i)
        root.addLayout(stats)

        self._apply_settings_to_controls()
        self.refresh_btn.clicked.connect(self.refresh_devices)
        self.start_btn.clicked.connect(self.start_camera)
        self.stop_btn.clicked.connect(self.stop_camera)
        bridge.camera_status.connect(self.on_camera_status)

        # Pull-based preview: rendering rate is capped independently of capture.
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(max(1, int(1000 / ctx.settings.pipeline.preview_max_fps)))
        self.render_timer.timeout.connect(self._render_tick)
        self.render_timer.start()
        self.stats_timer = QTimer(self)
        self.stats_timer.setInterval(500)
        self.stats_timer.timeout.connect(self._update_stats)
        self.stats_timer.start()

        self.refresh_devices()

    # -- Settings -----------------------------------------------------------
    def _apply_settings_to_controls(self) -> None:
        cam = self.ctx.settings.camera
        idx = self.res_combo.findData(f"{cam.width}x{cam.height}")
        if idx < 0:
            self.res_combo.addItem(f"{cam.width} x {cam.height}", f"{cam.width}x{cam.height}")
            idx = self.res_combo.count() - 1
        self.res_combo.setCurrentIndex(idx)
        fidx = self.fps_combo.findData(cam.fps)
        if fidx < 0:
            self.fps_combo.addItem(f"{cam.fps} FPS", cam.fps)
            fidx = self.fps_combo.count() - 1
        self.fps_combo.setCurrentIndex(fidx)

    def selected_resolution(self) -> tuple[int, int]:
        w, h = str(self.res_combo.currentData()).split("x")
        return int(w), int(h)

    def set_reduced_motion(self, reduced: bool) -> None:
        self.status_dot.set_reduced_motion(reduced)

    # -- Discovery (off the GUI thread) -------------------------------------
    def refresh_devices(self) -> None:
        if self._discovering or self.ctx.camera.state is CameraState.STREAMING:
            return
        self._discovering = True
        self.refresh_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.device_combo.clear()
        self.device_combo.addItem("Searching...", None)

        def work() -> None:
            try:
                devices = self._discoverer()
            except Exception:
                log.exception("Camera discovery failed")
                devices = []
            self._discovery.done.emit(devices)

        threading.Thread(target=work, name="camera-discovery", daemon=True).start()

    def _on_devices(self, devices: list[CameraDevice]) -> None:
        self._discovering = False
        self.refresh_btn.setEnabled(True)
        self.device_combo.clear()
        if not devices:
            self.device_combo.addItem("No camera found", None)
            self.start_btn.setEnabled(False)
            return
        for d in devices:
            self.device_combo.addItem(d.name, d.index)
        saved = self.ctx.settings.camera.device_index
        if saved is not None and (i := self.device_combo.findData(saved)) >= 0:
            self.device_combo.setCurrentIndex(i)
        self.start_btn.setEnabled(True)

    # -- Camera control -----------------------------------------------------
    def start_camera(self) -> None:
        index = self.device_combo.currentData()
        if index is None:
            return
        w, h = self.selected_resolution()
        fps = int(self.fps_combo.currentData())
        cam = self.ctx.settings.camera
        cam.device_index, cam.width, cam.height, cam.fps = int(index), w, h, fps
        self.ctx.camera.open(int(index), CaptureFormat(w, h, float(fps)))
        self._set_running_controls(True)

    def stop_camera(self) -> None:
        # close() joins the capture thread; it is bounded by the timeout and a
        # normal read() returns within one frame period.
        self.ctx.camera.close(timeout=2.0)
        self.ctx.preview.clear()
        self.video.clear()
        self._set_running_controls(False)

    def _set_running_controls(self, running: bool) -> None:
        self.start_btn.setEnabled(not running and self.device_combo.currentData() is not None)
        self.stop_btn.setEnabled(running)
        self.refresh_btn.setEnabled(not running and not self._discovering)
        for combo in (self.device_combo, self.res_combo, self.fps_combo):
            combo.setEnabled(not running)

    def on_camera_status(self, ev: CameraStatusChanged) -> None:
        active = ev.state in (CameraState.STREAMING, CameraState.OPENING, CameraState.RECONNECTING)
        self.status_dot.set_state(STATE_COLORS[ev.state.value], active)
        self.status_label.setText(
            f"{ev.state.value.upper()} - {ev.message}" if ev.message else ev.state.value
        )
        self._set_running_controls(active)
        if ev.state in (CameraState.ERROR, CameraState.STOPPED):
            self.video.set_placeholder(
                "Camera off" if ev.state is CameraState.STOPPED else ev.message
            )
            self.video.clear()
        elif ev.state is CameraState.RECONNECTING:
            self.video.set_placeholder("Reconnecting...")

    # -- Timers -------------------------------------------------------------
    def _render_tick(self) -> None:
        if not self.isVisible():
            return
        frame = self.ctx.preview.peek_latest()
        if frame is not None:
            before = self.video.frames_rendered
            self.video.show_frame(frame)
            if self.video.frames_rendered != before:
                self.preview_rate.tick()

    def _update_stats(self) -> None:
        snap = self.ctx.monitor.snapshot()
        self.capture_card.set(f"{snap.capture_fps:.1f}", f"{snap.frames_captured} frames total")
        self.preview_card.set(f"{self.preview_rate.rate():.1f}", "UI render rate (capped)")
        fmt = self.ctx.camera.actual_format
        if fmt is not None and self.ctx.camera.state is CameraState.STREAMING:
            self.format_card.set(f"{fmt.width}x{fmt.height}", f"driver-reported {fmt.fps:g} FPS")
        else:
            self.format_card.set("-", "")
        self.drop_card.set(str(snap.frames_dropped), "dropped by bounded buffers")
