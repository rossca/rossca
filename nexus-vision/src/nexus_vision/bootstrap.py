"""Application Bootstrap: wires services together without any UI dependency,
so the same composition is used by the desktop app, tests and benchmarks."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from nexus_vision.camera.buffer import LatestSlot
from nexus_vision.camera.engine import CameraEngine
from nexus_vision.camera.source import CaptureFormat, FrameSource, OpenCVSource
from nexus_vision.core.config import Settings, SettingsStore
from nexus_vision.core.container import Container
from nexus_vision.core.pipeline import FramePipeline
from nexus_vision.core.types import Frame
from nexus_vision.events.bus import EventBus
from nexus_vision.hardware.capability import HardwareCapabilityService
from nexus_vision.performance.monitor import PerformanceMonitor
from nexus_vision.privacy.manager import PrivacyManager

log = logging.getLogger(__name__)


@dataclass
class AppContext:
    container: Container
    settings: Settings
    settings_store: SettingsStore
    bus: EventBus
    camera: CameraEngine
    pipeline: FramePipeline
    monitor: PerformanceMonitor
    hardware: HardwareCapabilityService
    privacy: PrivacyManager
    preview: LatestSlot[Frame]

    def requested_format(self) -> CaptureFormat:
        c = self.settings.camera
        return CaptureFormat(c.width, c.height, float(c.fps))

    def shutdown(self) -> None:
        self.container.stop_all()
        try:
            self.settings_store.save(self.settings)
        except OSError:
            log.exception("Could not save settings on shutdown")


def build_context(
    store: SettingsStore,
    source_factory: Callable[[int], FrameSource] | None = None,
) -> AppContext:
    settings = store.load()
    bus = EventBus()
    monitor = PerformanceMonitor()
    pipeline = FramePipeline(monitor)
    preview: LatestSlot[Frame] = LatestSlot()

    backend = settings.camera.backend

    def default_factory(index: int) -> FrameSource:
        return OpenCVSource(index, backend)

    camera = CameraEngine(
        bus,
        source_factory or default_factory,
        reconnect=settings.camera.reconnect,
        on_frame_captured=lambda _f: monitor.capture.tick(),
    )
    camera.add_sink(preview.put)
    camera.add_sink(pipeline.submit)

    hardware = HardwareCapabilityService()
    privacy = PrivacyManager(bus, settings.privacy)

    container = Container()
    container.register_instance(EventBus, bus)
    container.register_instance(PrivacyManager, privacy)
    container.register_instance(PerformanceMonitor, monitor)
    container.register_instance(HardwareCapabilityService, hardware)
    container.register_instance(FramePipeline, pipeline)
    container.register_instance(CameraEngine, camera)  # stopped first

    return AppContext(
        container=container,
        settings=settings,
        settings_store=store,
        bus=bus,
        camera=camera,
        pipeline=pipeline,
        monitor=monitor,
        hardware=hardware,
        privacy=privacy,
        preview=preview,
    )
