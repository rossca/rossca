"""ONNX Runtime session factory that reports the provider actually in use."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class InferenceSession:
    session: Any
    requested_provider: str
    active_provider: str

    @property
    def fell_back(self) -> bool:
        return self.requested_provider != self.active_provider


def create_session(model_path: Path, provider: str = "CPUExecutionProvider") -> InferenceSession:
    """Create a session preferring ``provider`` with CPU fallback.

    ``active_provider`` comes from the session itself, so callers (and the UI)
    always report the real execution device.
    """
    import onnxruntime as ort

    providers = (
        [provider] if provider == "CPUExecutionProvider" else [provider, "CPUExecutionProvider"]
    )
    opts = ort.SessionOptions()
    if provider == "DmlExecutionProvider":
        opts.enable_mem_pattern = False
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=providers)
    active = sess.get_providers()[0]
    if active != provider:
        log.warning("Requested %s but session runs on %s", provider, active)
    return InferenceSession(sess, provider, active)
