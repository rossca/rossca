"""Service lifecycle contract shared by every long-running component."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Service(Protocol):
    """A component with an explicit start/stop lifecycle.

    ``stop`` must be idempotent, must release every OS resource the service
    holds (device handles, threads, files) and must return within ``timeout``.
    """

    name: str

    def start(self) -> None: ...

    def stop(self, timeout: float = 5.0) -> None: ...
