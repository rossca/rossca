# NEXUS VISION

**A local-first, modular computer-vision platform for Windows webcams.**

> **Status: v0.1.0 – Phase 1 (camera engine and desktop foundation).**
> No AI modules ship yet. Object detection, hands, pose, face landmarks, motion,
> scene understanding, Visual Memory, automations and plugins are **planned**
> (see [ROADMAP.md](ROADMAP.md) and the per-feature [status matrix](docs/STATUS.md)).

![Live Vision with the synthetic test feed](docs/screenshots/live_vision.png)
*Screenshot taken with the built-in synthetic test feed, not a real camera.*

## What works today

| Area | State |
|---|---|
| Camera discovery, selection, resolution and FPS | Implemented (OpenCV; device names are generic, see limitations) |
| Threaded capture, bounded buffers, reconnection with backoff | Implemented and tested |
| Capture FPS kept separate from preview/inference rate | Implemented |
| Delivered format reported as-is (never silently changed) | Implemented |
| Hardware Capability Service (real inference probe per ONNX Runtime provider) | Implemented. CPU verified in CI. DirectML **not yet verified on the target machine** |
| Performance monitor (capture FPS, per-consumer FPS/latency, drops, CPU, RAM) | Implemented. GPU utilisation: not measured (shown as n/a) |
| Dark desktop UI: 9-section navigation, Live Vision, Overview, Settings, reduced motion | Implemented |
| Always-visible camera indicator, no recording, no network use | Implemented |

## Quick start (Windows 10/11 x64)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements\windows-py312.lock.txt
pip install -e . --no-deps
nexus-vision               # start the app
nexus-vision --probe       # print the hardware capability report
nexus-vision --list-cameras
nexus-vision --synthetic   # run without a camera
```

See [docs/INSTALL.md](docs/INSTALL.md) for details and troubleshooting.

## Privacy

All processing is local. The application makes no network requests, has no
account, records nothing to disk by default and shows a camera indicator on
every page while the camera is open. See [SECURITY.md](SECURITY.md).

## Documentation

* [Project specification](docs/PROJECT_SPEC.md)
* [Architecture](docs/ARCHITECTURE.md)
* [Dependency matrix](docs/DEPENDENCY_MATRIX.md)
* [Implementation status](docs/STATUS.md)
* Acceptance reports: [Phase 0](docs/acceptance/PHASE_0.md), [Phase 1](docs/acceptance/PHASE_1.md)
* [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

## License

The open-source core is licensed under the [Apache License 2.0](LICENSE).
Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
