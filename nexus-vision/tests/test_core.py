import json
from pathlib import Path

import pytest

from nexus_vision.core.config import Settings, SettingsStore
from nexus_vision.core.container import Container, ContainerError
from nexus_vision.events.bus import EventBus


def test_settings_roundtrip(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "s.json")
    s = Settings()
    s.camera.width = 1280
    s.ui.reduced_motion = True
    store.save(s)
    loaded = store.load()
    assert loaded.camera.width == 1280
    assert loaded.ui.reduced_motion is True


def test_settings_defaults_are_private(tmp_path: Path) -> None:
    s = SettingsStore(tmp_path / "missing.json").load()
    assert s.privacy.save_snapshots is False
    assert s.privacy.allow_network_model_downloads is False
    assert (s.camera.width, s.camera.height) == (1920, 1080)


def test_invalid_settings_preserved_and_defaults_used(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"camera": {"width": -5}}))
    s = SettingsStore(path).load()
    assert s.camera.width == 1920
    assert path.with_suffix(".invalid").exists()


def test_corrupt_json(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("{not json")
    assert SettingsStore(path).load() == Settings()


class _Svc:
    def __init__(self, name: str, log: list[str], fail_stop: bool = False) -> None:
        self.name, self.log, self.fail_stop = name, log, fail_stop

    def start(self) -> None:
        self.log.append(f"start:{self.name}")

    def stop(self, timeout: float = 5.0) -> None:
        self.log.append(f"stop:{self.name}")
        if self.fail_stop:
            raise RuntimeError("boom")


class A(_Svc): ...


class B(_Svc): ...


def test_container_lifecycle_order_and_error_isolation() -> None:
    log: list[str] = []
    c = Container()
    c.register_instance(A, A("a", log, fail_stop=True))
    c.register_factory(B, lambda _c: B("b", log))
    c.start_all()
    c.stop_all()
    assert log == ["start:a", "start:b", "stop:b", "stop:a"]


def test_container_duplicate_and_missing() -> None:
    c = Container()
    c.register_instance(int, 1)
    with pytest.raises(ContainerError):
        c.register_instance(int, 2)
    with pytest.raises(ContainerError):
        c.resolve(str)


def test_event_bus_dispatch_and_isolation() -> None:
    bus = EventBus()
    got: list[object] = []

    class Base: ...

    class Child(Base): ...

    bus.subscribe(Base, got.append)
    bus.subscribe(Child, lambda _e: (_ for _ in ()).throw(RuntimeError("bad handler")))
    sub = bus.subscribe(Child, got.append)
    ev = Child()
    bus.publish(ev)
    assert got == [ev, ev]
    sub.cancel()
    bus.publish(ev)
    assert len(got) == 3
