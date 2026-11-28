"""Minimal dependency-injection container.

Deliberately small: services are registered as singletons or factories keyed by
their interface type. Services implementing :class:`Service` are started in
registration order and stopped in reverse order.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, TypeVar, cast

from nexus_vision.core.lifecycle import Service

T = TypeVar("T")
log = logging.getLogger(__name__)


class ContainerError(RuntimeError):
    pass


class Container:
    def __init__(self) -> None:
        self._factories: dict[type[Any], Callable[[Container], Any]] = {}
        self._instances: dict[type[Any], Any] = {}
        self._order: list[type[Any]] = []
        self._started: list[Service] = []

    def register_instance(self, key: type[T], instance: T) -> None:
        self._ensure_new(key)
        self._instances[key] = instance
        self._order.append(key)

    def register_factory(self, key: type[T], factory: Callable[[Container], T]) -> None:
        self._ensure_new(key)
        self._factories[key] = factory
        self._order.append(key)

    def resolve(self, key: type[T]) -> T:
        if key in self._instances:
            return cast(T, self._instances[key])
        factory = self._factories.get(key)
        if factory is None:
            raise ContainerError(f"No registration for {key.__name__}")
        instance = factory(self)
        self._instances[key] = instance
        return cast(T, instance)

    def start_all(self) -> None:
        for key in self._order:
            obj = self.resolve(key)
            if isinstance(obj, Service) and obj not in self._started:
                log.info("Starting service %s", obj.name)
                obj.start()
                self._started.append(obj)

    def stop_all(self, timeout: float = 5.0) -> None:
        """Stop started services in reverse order. Errors are logged, never raised,
        so one faulty service cannot prevent the others from releasing resources."""
        while self._started:
            svc = self._started.pop()
            try:
                log.info("Stopping service %s", svc.name)
                svc.stop(timeout)
            except Exception:
                log.exception("Service %s failed to stop cleanly", svc.name)

    def _ensure_new(self, key: type[Any]) -> None:
        if key in self._factories or key in self._instances:
            raise ContainerError(f"{key.__name__} already registered")
