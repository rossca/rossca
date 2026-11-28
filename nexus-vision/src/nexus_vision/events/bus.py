"""In-process, thread-safe publish/subscribe event bus.

Handlers run synchronously on the publisher's thread, so they must be fast.
UI code must not touch widgets from a handler; it should forward to the Qt
thread (see ``nexus_vision.ui.bridge``). A failing handler is logged and
isolated - it never breaks the publisher or other subscribers.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

log = logging.getLogger(__name__)

E = TypeVar("E")
Handler = Callable[[Any], None]


@dataclass(frozen=True)
class Subscription:
    event_type: type[Any]
    handler: Handler
    _bus: EventBus = field(repr=False, compare=False)

    def cancel(self) -> None:
        self._bus.unsubscribe(self)


class EventBus:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._handlers: dict[type[Any], list[Handler]] = {}

    def subscribe(self, event_type: type[E], handler: Callable[[E], None]) -> Subscription:
        with self._lock:
            self._handlers.setdefault(event_type, []).append(handler)
        return Subscription(event_type, handler, self)

    def unsubscribe(self, sub: Subscription) -> None:
        with self._lock:
            handlers = self._handlers.get(sub.event_type, [])
            if sub.handler in handlers:
                handlers.remove(sub.handler)

    def publish(self, event: object) -> None:
        with self._lock:
            # Dispatch to handlers registered for the exact type and its bases.
            targets: list[Handler] = []
            for cls in type(event).__mro__:
                targets.extend(self._handlers.get(cls, ()))
        for handler in targets:
            try:
                handler(event)
            except Exception:
                log.exception("Event handler %r failed for %s", handler, type(event).__name__)
