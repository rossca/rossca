from nexus_vision.hardware.capability import (
    HardwareCapabilityService,
    HardwareReport,
    ProbeStatus,
    ProviderResult,
)
from nexus_vision.hardware.report_cli import format_report


def test_cpu_provider_verified_with_real_inference() -> None:
    report = HardwareCapabilityService(timed_runs=3).probe()
    cpu = next(r for r in report.results if r.provider == "CPUExecutionProvider")
    assert cpu.status is ProbeStatus.VERIFIED
    assert cpu.inference_ms is not None and cpu.inference_ms > 0
    assert report.best_provider() in {r.provider for r in report.verified()}


def test_background_probe() -> None:
    svc = HardwareCapabilityService(timed_runs=2)
    svc.start()
    report = svc.wait(30)
    svc.stop()
    assert report is not None


def _report(*results: ProviderResult) -> HardwareReport:
    return HardwareReport("p", "m", "cpu", 1, "x", tuple(r.provider for r in results), results)


def test_gpu_not_claimed_when_gpu_probe_failed() -> None:
    report = _report(
        ProviderResult("CPUExecutionProvider", ProbeStatus.VERIFIED, "cpu"),
        ProviderResult("DmlExecutionProvider", ProbeStatus.FAILED, "gpu", "fell back"),
    )
    assert report.best_provider() == "CPUExecutionProvider"
    assert not report.gpu_acceleration_verified()
    assert "not verified - CPU inference" in format_report(report)


def test_gpu_selected_only_when_verified() -> None:
    report = _report(
        ProviderResult("CPUExecutionProvider", ProbeStatus.VERIFIED, "cpu"),
        ProviderResult("DmlExecutionProvider", ProbeStatus.VERIFIED, "gpu"),
    )
    assert report.best_provider() == "DmlExecutionProvider"
    assert report.gpu_acceleration_verified()


def test_fallback_is_detected(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Simulate a provider that silently falls back to CPU at session creation."""
    import onnxruntime as ort

    real = ort.InferenceSession

    class FakeSession:
        def __init__(self, model, sess_options=None, providers=None):  # type: ignore[no-untyped-def]
            self._inner = real(model, sess_options=sess_options, providers=["CPUExecutionProvider"])

        def get_providers(self):  # type: ignore[no-untyped-def]
            return ["CPUExecutionProvider"]

        def run(self, *a, **k):  # type: ignore[no-untyped-def]
            return self._inner.run(*a, **k)

    monkeypatch.setattr(
        ort, "get_available_providers", lambda: ["DmlExecutionProvider", "CPUExecutionProvider"]
    )
    monkeypatch.setattr(ort, "InferenceSession", FakeSession)
    report = HardwareCapabilityService(timed_runs=1).probe()
    dml = next(r for r in report.results if r.provider == "DmlExecutionProvider")
    assert dml.status is ProbeStatus.FAILED
    assert "fell back" in dml.detail
    assert not report.gpu_acceleration_verified()
