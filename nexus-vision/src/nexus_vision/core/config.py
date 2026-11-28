"""Typed, validated, locally persisted settings."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1


class CameraSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_index: int | None = None
    width: int = Field(1920, ge=160, le=7680)
    height: int = Field(1080, ge=120, le=4320)
    fps: int = Field(30, ge=1, le=240)
    backend: Literal["auto", "msmf", "dshow", "v4l2", "any"] = "auto"
    buffer_size: int = Field(4, ge=1, le=64)
    reconnect: bool = True


class PipelineSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Processing resolution used for inference; the capture resolution is never
    # changed to match it. ``None`` means "use the capture resolution".
    processing_width: int | None = Field(960, ge=64)
    preview_max_fps: int = Field(30, ge=1, le=240)


class UiSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reduced_motion: bool = False
    window_geometry: str | None = None


class PrivacySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Spec §13: nothing is recorded or uploaded unless the user opts in.
    save_snapshots: bool = False
    allow_network_model_downloads: bool = False


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = SCHEMA_VERSION
    camera: CameraSettings = Field(default_factory=CameraSettings)
    pipeline: PipelineSettings = Field(default_factory=PipelineSettings)
    ui: UiSettings = Field(default_factory=UiSettings)
    privacy: PrivacySettings = Field(default_factory=PrivacySettings)


class SettingsStore:
    """Loads and atomically saves :class:`Settings` as JSON.

    A corrupt or invalid file is preserved as ``*.invalid`` and defaults are used,
    so a bad edit can never prevent the application from starting.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return Settings.model_validate(data)
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            backup = self.path.with_suffix(".invalid")
            log.warning("Settings file invalid (%s); moved to %s, using defaults", exc, backup)
            try:
                os.replace(self.path, backup)
            except OSError:
                log.exception("Could not preserve invalid settings file")
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = settings.model_dump_json(indent=2)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
