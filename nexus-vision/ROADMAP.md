# Roadmap

Each phase ships with implementation, automated tests, manual verification,
documentation, a performance evaluation and an acceptance report
(`docs/acceptance/`). A phase is not complete while any quality gate in the
spec (§16) fails.

| Phase | Scope | State |
|---|---|---|
| 0 | Architecture and environment audit | Done (target-machine probe pending) |
| 1 | Camera engine and desktop foundation | Done (target-machine manual checks pending) |
| 2 | Dashboard and Live Vision polish: overlays layer, analytics charts, transitions | Next |
| 3 | Model Manager (checksummed downloads, opt-in), object detection (ONNX), tracking; DirectML vs Windows ML benchmark | Planned |
| 4 | Hands, face landmarks (no identity recognition), pose; MediaPipe/OpenCV packaging resolved | Planned |
| 5 | Motion intelligence: zones, entry/exit, disappearance | Planned |
| 6 | Visual Memory: SQLite, migrations, timeline, search, export, retention | Planned |
| 7 | Scene Intelligence: on-demand / interval captioning and VQA with local models | Planned |
| 8 | Automation Engine: trigger -> conditions -> allow-listed actions, execution history | Planned |
| 9 | Plugin SDK: manifests, permissions, out-of-process runner, compatibility checker | Planned |
| 10 | Open-core licensing (offline) and Premium modules as separate packages | Planned |
| 11 | Security and performance hardening, dependency audit, fuzzing of file inputs | Planned |
| 12 | Windows installer, signed release, demo video | Planned |

Also planned: a native Media Foundation camera enumerator (friendly names,
supported-format list) and vendor-neutral GPU utilisation metrics.
