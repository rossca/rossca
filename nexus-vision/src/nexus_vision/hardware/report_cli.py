"""Plain-text hardware report used by ``nexus-vision --probe`` and Phase 0 audits."""

from __future__ import annotations

from nexus_vision.hardware.capability import HardwareCapabilityService, HardwareReport


def format_report(report: HardwareReport) -> str:
    gpu = "VERIFIED" if report.gpu_acceleration_verified() else "not verified - CPU inference"
    lines = [
        f"Platform:        {report.platform}",
        f"Processor:       {report.processor} ({report.cpu_count} logical CPUs)",
        f"onnxruntime:     {report.onnxruntime_version}",
        f"ORT providers:   {', '.join(report.available_providers) or 'none'}",
        "",
        "Provider verification (real inference on bundled probe model):",
    ]
    for r in report.results:
        timing = (
            f" init {r.init_ms:.1f} ms, run {r.inference_ms:.3f} ms"
            if r.inference_ms is not None and r.init_ms is not None
            else ""
        )
        lines.append(f"  [{r.status.value.upper()}] {r.provider} ({r.device_kind}){timing}")
        if r.detail:
            lines.append(f"      {r.detail}")
    lines += [
        "",
        f"Selected provider:       {report.best_provider()}",
        f"GPU acceleration:        {gpu}",
    ]
    for k, v in report.other_runtimes.items():
        lines.append(f"{k + ':':<25}{v}")
    return "\n".join(lines)


def print_report() -> int:
    print(format_report(HardwareCapabilityService().probe()))
    return 0
