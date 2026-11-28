# Phase 1 acceptance report: camera engine and desktop foundation

**Date:** 2026-11-28 · **Result:** Accepted for automated gates · **Manual
verification on the target Windows machine: pending**

## Implemented

* `CameraEngine`: threaded capture, reconnection with exponential backoff,
  idempotent close, device switching, status events that report the delivered format.
* `OpenCVSource` (MSMF on Windows by default, DSHOW selectable; MJPG requested)
  and `SyntheticSource` (test and demo feed).
* Camera discovery off the GUI thread.
* `FramePipeline`: one worker per consumer, 1-slot drop-oldest buffers, per-consumer max FPS.
* `PerformanceMonitor`, `HardwareCapabilityService`, `PrivacyManager`, DI container,
  typed settings with atomic save and corrupt-file recovery.
* Desktop shell: 9-section navigation, Overview, Live Vision, Settings, an
  always-visible camera indicator, and a reduced-motion setting.

## Automated verification (run on 2026-11-28, Linux, Python 3.12.3, offscreen Qt)

| Gate | Result |
|---|---|
| `pytest` | 39 passed, 0 failed |
| `ruff check` + `ruff format --check` | pass |
| `mypy --strict` (61 files) | pass |
| Locked environment install + tests | pass (`requirements/linux-py312.lock.txt`) |
| Windows CI | configured (`.github/workflows/ci.yml`); first run happens on push |

Covered by the tests: buffer bounds under concurrency; reconnection after a
simulated unplug; retry after failed opens; reporting of a different delivered
format without resizing; sink-failure isolation; consumer backpressure; GUI
event-loop latency < 100 ms while streaming; camera released on window close;
reduced motion stops the animation; GPU never claimed after a silent CPU fallback.

## Performance evaluation (framework only, synthetic source)

`python scripts/benchmark_pipeline.py --seconds 8`, 1920x1080@30, Linux container (4 vCPU):

| Metric | Value |
|---|---|
| Capture FPS | 30.0 |
| Process CPU | 2.5 % of machine |
| RSS | 63 MB (no UI) |
| `resize_960` consumer | 30 FPS, mean 0.53 ms, p95 0.58 ms, 0 dropped |
| `slow_50ms` consumer | 19.9 FPS, mean 66 ms, p95 82 ms, 80 stale frames dropped (by design) |

This measures pipeline overhead only. **No camera or model performance claims
are made** until baselines are recorded on the target machine.

## Manual verification checklist (target machine)

- [ ] App starts; Overview shows the probe report.
- [ ] Webcam listed; 1920x1080@30 streams; the delivered format matches.
- [ ] Unplug the webcam while streaming: state goes to RECONNECTING, and streaming resumes after replugging.
- [ ] Switch resolution and restart: no crash, no leaked device (another app can open the camera after Stop).
- [ ] Camera indicator is visible on every page while streaming.
- [ ] Closing the window releases the camera (Windows privacy indicator turns off).
- [ ] Record the `benchmark_pipeline.py` output and Live Vision capture FPS.

## Known limitations

* Camera names are generic ("Camera 0"); native Media Foundation enumeration is planned.
* GPU utilisation is not measured (shown as n/a).
* The screenshots in `docs/screenshots/` use the synthetic feed.
