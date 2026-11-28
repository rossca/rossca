# Phase 0 acceptance report: architecture and environment audit

**Date:** 2026-11-28 · **Result:** Accepted, with open items carried into Phase 1/3

## Scope

* Define the modular architecture and the repository layout.
* Choose the runtime and verify dependency compatibility.
* Design hardware capability detection with no assumed GPU.

## Deliverables

| Item | Location |
|---|---|
| Architecture | `docs/ARCHITECTURE.md` |
| Dependency matrix and locks | `docs/DEPENDENCY_MATRIX.md`, `requirements/*.lock.txt` |
| Repository skeleton matching spec §14 | `src/nexus_vision/**`, `models/`, `assets/`, `plugins/`, `tests/`, `docs/`, `scripts/`, `installer/` |
| Hardware probe | `nexus-vision --probe` |

## Environment audit (build machine, not the target)

The audit ran in a Linux x86_64 CI container with 4 vCPUs and no GPU.
Output of `nexus-vision --probe` there:

```
onnxruntime:     1.32.0
ORT providers:   AzureExecutionProvider, CPUExecutionProvider
  [VERIFIED] CPUExecutionProvider (cpu)
Selected provider:       CPUExecutionProvider
GPU acceleration:        not verified - CPU inference
```

`AzureExecutionProvider` is ignored because it is a remote-inference provider
and does not accelerate anything locally.

## Findings

1. Python 3.12 is the right baseline. Every required package, and MediaPipe,
   has Windows x64 wheels for it.
2. On Windows, the AMD GPU paths are DirectML (`onnxruntime-directml`) and
   Windows ML (`onnxruntime-windowsml`). ROCm/MIGraphX are not available for
   consumer Radeon cards on Windows.
3. MediaPipe pulls in `opencv-contrib-python`, which conflicts with the headless
   OpenCV wheel. This must be resolved before Phase 4.

## Open items (must be done on the target machine)

* [ ] Run `nexus-vision --probe` on the Ryzen 7 7800X3D / Radeon PC and attach
      the output here. DirectML must show `[VERIFIED]` before any GPU claim is made.
* [ ] Run `nexus-vision --list-cameras` and record the webcam's delivered formats.
