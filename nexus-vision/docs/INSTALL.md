# Installation

## From source (Windows 10/11 x64)

1. Install Python 3.12 (64-bit) from python.org.
2. Install and launch:

```powershell
git clone <repo-url> && cd nexus-vision
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements\windows-py312.lock.txt
pip install -e . --no-deps
nexus-vision
```

## Troubleshooting

| Symptom | Try |
|---|---|
| Camera opens at a lower resolution than requested | The Live Vision status line shows the delivered format. Try the `dshow` backend in Settings, or a lower FPS. |
| "No camera found" | Close other apps using the camera, and check Windows Settings > Privacy > Camera > "Let desktop apps access your camera". |
| GPU shows "not verified" | Run `nexus-vision --probe` and read the DirectML line. Updating the GPU driver usually fixes DirectML session failures. |

Logs: `%LOCALAPPDATA%\NexusVision\logs\nexus_vision.log`.
Settings: `%LOCALAPPDATA%\NexusVision\settings.json`.
Override the data folder with the `NEXUS_VISION_HOME` environment variable.

A signed Windows installer is planned for Phase 12.
