"""Hardware Capability Service.

GPU acceleration is *detected and verified*, never assumed:

1. List the execution providers the installed onnxruntime build exposes.
2. For each candidate, create a session restricted to that provider, confirm the
   session actually bound to it (``get_providers()``), run a real inference on a
   bundled probe model, and compare the output against the CPU reference.
3. Only providers that pass all three checks are reported as ``verified``.

The CPU provider is the numerical reference and the guaranteed fallback.
"""

from __future__ import annotations

import importlib.metadata
import logging
import platform
import threading
import time
from dataclasses import dataclass, field
from enum import StrEnum
from importlib import resources
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

# Preference order when several providers verify successfully.
PROVIDER_PREFERENCE = (
    "DmlExecutionProvider",  # DirectML: vendor-neutral GPU path on Windows
    "MIGraphXExecutionProvider",  # AMD ROCm stack (mostly Linux)
    "ROCMExecutionProvider",
    "CUDAExecutionProvider",
    "OpenVINOExecutionProvider",
    "CPUExecutionProvider",
)
# Providers that are not compute accelerators for our purposes.
IGNORED_PROVIDERS = {"AzureExecutionProvider"}
DEVICE_KIND = {
    "CPUExecutionProvider": "cpu",
    "DmlExecutionProvider": "gpu",
    "MIGraphXExecutionProvider": "gpu",
    "ROCMExecutionProvider": "gpu",
    "CUDAExecutionProvider": "gpu",
    "OpenVINOExecutionProvider": "cpu/gpu/npu",
}


class ProbeStatus(StrEnum):
    VERIFIED = "verified"
    FAILED = "failed"
    NOT_AVAILABLE = "not_available"
    NOT_EVALUATED = "not_evaluated"


@dataclass(frozen=True)
class ProviderResult:
    provider: str
    status: ProbeStatus
    device_kind: str
    detail: str = ""
    init_ms: float | None = None
    inference_ms: float | None = None  # median of timed runs after warm-up
    max_abs_error: float | None = None


@dataclass(frozen=True)
class HardwareReport:
    platform: str
    machine: str
    processor: str
    cpu_count: int | None
    onnxruntime_version: str | None
    available_providers: tuple[str, ...]
    results: tuple[ProviderResult, ...]
    other_runtimes: dict[str, str] = field(default_factory=dict)

    def verified(self) -> list[ProviderResult]:
        return [r for r in self.results if r.status is ProbeStatus.VERIFIED]

    def best_provider(self) -> str:
        verified = {r.provider for r in self.verified()}
        for name in PROVIDER_PREFERENCE:
            if name in verified:
                return name
        return "CPUExecutionProvider"

    def gpu_acceleration_verified(self) -> bool:
        return any(r.device_kind == "gpu" for r in self.verified())


def _probe_model_path() -> Path:
    return Path(str(resources.files("nexus_vision.resources").joinpath("probe.onnx")))


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


class HardwareCapabilityService:
    name = "hardware-capability"

    def __init__(self, timed_runs: int = 20, tolerance: float = 1e-3) -> None:
        self.timed_runs = timed_runs
        self.tolerance = tolerance
        self._report: HardwareReport | None = None
        self._lock = threading.Lock()
        self._done = threading.Event()
        self._thread: threading.Thread | None = None

    # Service protocol: probing runs in the background so startup is not blocked.
    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self.probe, name="hw-probe", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def wait(self, timeout: float | None = None) -> HardwareReport | None:
        self._done.wait(timeout)
        return self._report

    @property
    def report(self) -> HardwareReport | None:
        with self._lock:
            return self._report

    def probe(self) -> HardwareReport:
        try:
            report = self._probe()
        except Exception as exc:  # report, never crash the app
            log.exception("Hardware probe failed")
            report = HardwareReport(
                platform=platform.platform(),
                machine=platform.machine(),
                processor=platform.processor(),
                cpu_count=None,
                onnxruntime_version=None,
                available_providers=(),
                results=(
                    ProviderResult("onnxruntime", ProbeStatus.FAILED, "n/a", f"probe error: {exc}"),
                ),
            )
        with self._lock:
            self._report = report
        self._done.set()
        for r in report.results:
            log.info("Provider %s: %s %s", r.provider, r.status, r.detail)
        return report

    def _probe(self) -> HardwareReport:
        import os

        import onnxruntime as ort

        available = tuple(ort.get_available_providers())
        model = str(_probe_model_path())
        x = np.random.default_rng(7).standard_normal((8, 128), dtype=np.float32)

        results: list[ProviderResult] = []
        reference: np.ndarray | None = None
        cpu = self._run_provider(ort, model, "CPUExecutionProvider", x, None)
        results.append(cpu[0])
        reference = cpu[1]

        for provider in available:
            if provider == "CPUExecutionProvider" or provider in IGNORED_PROVIDERS:
                continue
            results.append(self._run_provider(ort, model, provider, x, reference)[0])

        return HardwareReport(
            platform=platform.platform(),
            machine=platform.machine(),
            processor=platform.processor() or "unknown",
            cpu_count=os.cpu_count(),
            onnxruntime_version=str(ort.__version__),
            available_providers=available,
            results=tuple(results),
            other_runtimes=self._other_runtimes(),
        )

    def _run_provider(
        self,
        ort: object,
        model: str,
        provider: str,
        x: np.ndarray,
        reference: np.ndarray | None,
    ) -> tuple[ProviderResult, np.ndarray | None]:
        kind = DEVICE_KIND.get(provider, "unknown")
        try:
            opts = ort.SessionOptions()  # type: ignore[attr-defined]
            opts.log_severity_level = 3
            if provider == "DmlExecutionProvider":
                # Required by the DirectML provider.
                opts.enable_mem_pattern = False
                opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL  # type: ignore[attr-defined]
            t0 = time.perf_counter()
            sess = ort.InferenceSession(  # type: ignore[attr-defined]
                model, sess_options=opts, providers=[provider]
            )
            init_ms = (time.perf_counter() - t0) * 1000
            bound = sess.get_providers()
            if not bound or bound[0] != provider:
                return (
                    ProviderResult(
                        provider, ProbeStatus.FAILED, kind, f"session fell back to {bound}", init_ms
                    ),
                    None,
                )
            out = np.asarray(sess.run(None, {"x": x})[0])  # warm-up
            timings = []
            for _ in range(self.timed_runs):
                t = time.perf_counter()
                sess.run(None, {"x": x})
                timings.append((time.perf_counter() - t) * 1000)
            median = float(np.median(timings))
            err = 0.0 if reference is None else float(np.max(np.abs(out - reference)))
            if not np.all(np.isfinite(out)) or err > self.tolerance:
                return (
                    ProviderResult(
                        provider,
                        ProbeStatus.FAILED,
                        kind,
                        f"output mismatch vs CPU reference (max abs err {err:.2e})",
                        init_ms,
                        median,
                        err,
                    ),
                    None,
                )
            detail = "real inference verified" + ("" if reference is None else " against CPU")
            return ProviderResult(
                provider, ProbeStatus.VERIFIED, kind, detail, init_ms, median, err
            ), out
        except Exception as exc:
            return ProviderResult(
                provider, ProbeStatus.FAILED, kind, f"{type(exc).__name__}: {exc}"
            ), None

    @staticmethod
    def _other_runtimes() -> dict[str, str]:
        info: dict[str, str] = {}
        mp = _package_version("mediapipe")
        info["mediapipe"] = (
            f"installed {mp}; hardware delegate not probed yet" if mp else "not installed"
        )
        # Windows ML (Windows App SDK) integration is evaluated in a later phase;
        # we report it explicitly rather than implying support.
        winml = _package_version("onnxruntime-windowsml")
        info["windows_ml"] = (
            f"onnxruntime-windowsml {winml} installed; providers it exposes are probed above"
            if winml
            else "not installed (evaluation planned for Phase 3)"
        )
        return info
