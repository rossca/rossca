# Dependency matrix

Resolved on 2026-11-28. "Verified" means installed **and** the full test suite,
ruff and strict mypy passed in that environment. Exact pins are in
`requirements/*.lock.txt`.

## Python version

**Python 3.12** is the supported runtime. All core packages and MediaPipe have
3.12 wheels for Windows x64. 3.13 also resolves on Windows, but stays
unsupported until it is verified on Windows.

## Runtime packages

| Package | Windows lock | Linux lock | Status | Notes |
|---|---|---|---|---|
| numpy | 2.5.5 | 2.5.5 | Verified (Linux) | |
| opencv-python-headless | 5.1.0.95 | 5.1.0.95 | Verified (Linux) | Headless: Qt draws the UI, so OpenCV's HighGUI is not needed |
| onnxruntime | – | 1.32.0 | Verified (Linux, CPU) | |
| onnxruntime-directml | 1.24.4 | – | **Resolved, not yet run** | DirectML builds trail the main ORT release |
| PySide6-Essentials | 6.12.0 | 6.9.3 | Verified (Linux 6.9.3 and 6.12.0) | The Linux resolver picks 6.9.3 because of wheel tags |
| pydantic | 2.14.4 | 2.14.4 | Verified (Linux) | |
| psutil | 7.2.2 | 7.2.2 | Verified (Linux) | |

## Dev packages

pytest 9.2.0, pytest-qt 4.5.0, ruff 0.17.6, mypy 2.4.1, onnx 1.23.2 (used only
to regenerate the probe model).

## Evaluated for later phases (not dependencies yet)

| Candidate | Finding | Decision |
|---|---|---|
| mediapipe 1.2.3 | Has py3.12 wheels for Windows. Depends on `opencv-contrib-python`, which conflicts with `opencv-python-headless` (both provide `cv2`). | Phase 4: either switch the core to `opencv-contrib-python-headless` or run the MediaPipe tasks API without its OpenCV dependency. Must be resolved before adding it. |
| onnxruntime-windowsml 1.30.1 | Wheel exists for Windows x64 / py3.12. | Phase 3: benchmark it against onnxruntime-directml on the target Radeon GPU. The capability probe already tests whatever providers it exposes. |
| ROCm / MIGraphX execution providers | Not published for Windows consumer Radeon GPUs as of this audit. | Not pursued. DirectML / Windows ML are the AMD GPU paths on Windows. |
| PyInstaller vs `pyside6-deploy` | – | Phase 12. |

## Regenerating locks

```bash
uv pip compile pyproject.toml --extra dev --python-version 3.12 \
  --python-platform x86_64-pc-windows-msvc -o requirements/windows-py312.lock.txt
```
