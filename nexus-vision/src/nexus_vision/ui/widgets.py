"""Reusable widgets."""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from nexus_vision.core.types import Frame
from nexus_vision.ui.theme import TOKENS


class Card(QFrame):
    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(8)
        if title:
            label = QLabel(title.upper())
            label.setObjectName("CardTitle")
            self.body.addWidget(label)


class StatCard(Card):
    def __init__(
        self, title: str, value: str = "-", sub: str = "", parent: QWidget | None = None
    ) -> None:
        super().__init__(title, parent)
        self.value = QLabel(value)
        self.value.setObjectName("StatValue")
        self.sub = QLabel(sub)
        self.sub.setObjectName("Dim")
        self.sub.setWordWrap(True)
        self.body.addWidget(self.value)
        self.body.addWidget(self.sub)

    def set(self, value: str, sub: str = "") -> None:
        self.value.setText(value)
        self.sub.setText(sub)


class StatusDot(QWidget):
    """Coloured status indicator. Pulses only while the system is active (e.g.
    capturing) so motion carries meaning; static when reduced motion is on."""

    def __init__(self, parent: QWidget | None = None, size: int = 12) -> None:
        super().__init__(parent)
        self._color = QColor(TOKENS["text_dim"])
        self._active = False
        self._phase = 0.0
        self._reduced_motion = False
        self.setFixedSize(size * 2, size * 2)
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # 20 Hz; trivial cost, independent of camera FPS
        self._timer.timeout.connect(self._advance)

    def set_state(self, color: str, active: bool) -> None:
        self._color = QColor(color)
        self._active = active
        self._update_timer()
        self.update()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = reduced
        self._update_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _update_timer(self) -> None:
        if self._active and not self._reduced_motion:
            self._timer.start()
        else:
            self._timer.stop()
            self._phase = 0.0

    def _advance(self) -> None:
        self._phase = (self._phase + 0.08) % (2 * math.pi)
        self.update()

    def paintEvent(self, _ev: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.width() / 4
        c = self.rect().center().toPointF()
        if self._active:
            halo = QColor(self._color)
            pulse = 0.5 + 0.5 * math.sin(self._phase)
            halo.setAlphaF(0.15 + 0.25 * pulse)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            hr = r * (1.4 + 0.5 * pulse)
            p.drawEllipse(c, hr, hr)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(c, r, r)


class VideoView(QWidget):
    """Draws the most recent frame, aspect-fit. Rendering is pull-based: the
    owner calls :meth:`show_frame` from a timer, so a fast camera can never
    flood the GUI event queue."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 180)
        self._image: QImage | None = None
        self._frame: Frame | None = None  # keeps the numpy buffer alive for QImage
        self._placeholder = "Camera off"
        self.frames_rendered = 0

    def set_placeholder(self, text: str) -> None:
        self._placeholder = text
        if self._image is None:
            self.update()

    def clear(self) -> None:
        self._image = None
        self._frame = None
        self.update()

    def show_frame(self, frame: Frame) -> None:
        if self._frame is not None and frame.seq == self._frame.seq:
            return
        img = frame.image
        if not img.flags["C_CONTIGUOUS"]:
            return
        h, w = img.shape[:2]
        # Zero-copy view over the BGR buffer; the Frame reference keeps it alive.
        self._image = QImage(img.data, w, h, int(img.strides[0]), QImage.Format.Format_BGR888)
        self._frame = frame
        self.frames_rendered += 1
        self.update()

    def paintEvent(self, _ev: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(3, 6, 12))
        if self._image is None:
            p.setPen(QColor(TOKENS["text_dim"]))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._placeholder)
            return
        iw, ih = self._image.width(), self._image.height()
        scale = min(self.width() / iw, self.height() / ih)
        tw, th = iw * scale, ih * scale
        target = QRectF((self.width() - tw) / 2, (self.height() - th) / 2, tw, th)
        p.drawImage(target, self._image)
        p.setPen(QPen(QColor(62, 230, 255, 60), 1))
        p.drawRect(target.adjusted(0, 0, -1, -1))
