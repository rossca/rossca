"""Settings page (Phase 1 subset)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from nexus_vision.bootstrap import AppContext
from nexus_vision.core.paths import user_data_dir
from nexus_vision.ui.widgets import Card


class SettingsPage(QWidget):
    def __init__(
        self,
        ctx: AppContext,
        on_reduced_motion: Callable[[bool], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        s = ctx.settings
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        ui_card = Card("Interface")
        self.reduced_motion = QCheckBox("Reduce motion (disable animated indicators)")
        self.reduced_motion.setChecked(s.ui.reduced_motion)
        self.reduced_motion.toggled.connect(self._on_rm)
        self._cb = on_reduced_motion
        ui_card.body.addWidget(self.reduced_motion)
        root.addWidget(ui_card)

        cam_card = Card("Camera & pipeline")
        form = QFormLayout()
        self.backend = QComboBox()
        for b in ("auto", "msmf", "dshow", "v4l2", "any"):
            self.backend.addItem(b, b)
        self.backend.setCurrentIndex(self.backend.findData(s.camera.backend))
        self.backend.currentIndexChanged.connect(
            lambda _i: setattr(s.camera, "backend", self.backend.currentData())
        )
        self.processing_width = QSpinBox()
        self.processing_width.setRange(0, 3840)
        self.processing_width.setSingleStep(160)
        self.processing_width.setSpecialValueText("capture resolution")
        self.processing_width.setValue(s.pipeline.processing_width or 0)
        self.processing_width.valueChanged.connect(
            lambda v: setattr(s.pipeline, "processing_width", v or None)
        )
        self.reconnect = QCheckBox("Reconnect automatically after camera errors")
        self.reconnect.setChecked(s.camera.reconnect)
        self.reconnect.toggled.connect(lambda v: setattr(s.camera, "reconnect", v))
        form.addRow("Capture backend (restart camera)", self.backend)
        form.addRow("Inference processing width", self.processing_width)
        form.addRow("", self.reconnect)
        cam_card.body.addLayout(form)
        hint = QLabel(
            "Processing width only affects the copy given to AI modules. "
            "The camera's capture resolution is never changed implicitly."
        )
        hint.setObjectName("Dim")
        hint.setWordWrap(True)
        cam_card.body.addWidget(hint)
        root.addWidget(cam_card)

        priv = Card("Privacy & data")
        for line in (
            "Camera frames are processed in memory and are never uploaded.",
            "Continuous recording: not available. Snapshots: off.",
            f"Local data folder: {user_data_dir()}",
        ):
            lab = QLabel(line)
            lab.setObjectName("Dim")
            lab.setWordWrap(True)
            priv.body.addWidget(lab)
        root.addWidget(priv)

        save = QPushButton("Save settings")
        save.clicked.connect(lambda: ctx.settings_store.save(ctx.settings))
        save.setFixedWidth(160)
        root.addWidget(save)
        root.addStretch(1)

    def _on_rm(self, value: bool) -> None:
        self.ctx.settings.ui.reduced_motion = value
        self._cb(value)
