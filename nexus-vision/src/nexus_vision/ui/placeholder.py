"""Honest placeholder for sections that are planned but not implemented."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from nexus_vision.ui.widgets import Card


class PlannedPage(QWidget):
    def __init__(self, title: str, phase: str, summary: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        heading = QLabel(title)
        heading.setObjectName("PageTitle")
        root.addWidget(heading)
        card = Card("Status: planned")
        badge = QLabel(f"Not implemented yet - scheduled for {phase}")
        badge.setObjectName("Badge")
        text = QLabel(summary)
        text.setObjectName("Dim")
        text.setWordWrap(True)
        card.body.addWidget(badge)
        card.body.addWidget(text)
        root.addWidget(card)
        root.addStretch(1)
