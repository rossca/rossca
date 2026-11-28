# Implementation status

Legend: **Implemented**: works and is covered by automated tests ·
**Partial**: works, with listed gaps · **Mocked**: simulated only ·
**Planned**: not started.

| Feature (spec §) | Status | Notes |
|---|---|---|
| Camera discovery (§5) | Partial | Probes indices 0-5. Generic names ("Camera 0"); a native Media Foundation enumerator for friendly names is planned. Not exercised with a physical camera in CI. |
| Camera select / resolution / FPS (§5) | Implemented | Requested format applied once. The delivered format is shown, with an explicit message when it differs. |
| 1080p capture (§5) | Partial | Requests MJPG at 1920x1080. Synthetic 1080p benchmarked. **Not yet verified with the target webcam.** |
| Disconnect recovery (§5) | Implemented | Tested with a simulated unplug and failed opens; backoff 0.5 s up to 8 s. |
| Frame buffering / backpressure (§5, §12) | Implemented | Drop-oldest bounded buffers; per-consumer 1-slot buffers. |
| UI never blocked by capture (§5) | Implemented | Capture, discovery and probing run off the GUI thread; event-loop latency is asserted in tests. |
| Safe device release (§5) | Implemented | Release on stop, on device switch, on window close and after errors (tested). |
| Hardware Capability Service (§2) | Partial | Real inference probe per provider. CPU verified. DirectML untested until run on the target PC. Windows ML and MediaPipe delegates: reported as not evaluated. |
| Performance metrics (§12) | Partial | Capture FPS, consumer FPS/latency, drops, CPU, RAM, timing hooks. GPU utilisation: not measured. |
| Dashboard / Live Vision UI (§11) | Partial | Overview, Live Vision and Settings implemented; the other six sections are labelled "planned". |
| Reduced motion (§11) | Implemented | |
| Privacy: camera indicator, no recording, no network (§13) | Implemented | |
| Object / hand / pose / face / motion / scene modules (§6) | Planned | Phases 3-7 |
| Visual Memory (§7) | Planned | Phase 6 |
| Automation Engine (§8) | Planned | Phase 8 |
| Plugin SDK (§9) | Planned | Phase 9 |
| Licensing / Premium (§10) | Planned | Phase 10 |
| Installer (§17) | Planned | Phase 12 |

Mocked components in this build: `SyntheticSource` (test and demo camera feed),
used only for `--synthetic`, tests, screenshots and benchmarks.
