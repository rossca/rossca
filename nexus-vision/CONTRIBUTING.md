# Contributing

Thanks for helping. NEXUS VISION puts reliability ahead of feature count, so
changes must keep every quality gate green.

## Setup

```bash
py -3.12 -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements/windows-py312.lock.txt && pip install -e . --no-deps
```

## Before opening a pull request

```bash
ruff check src tests scripts && ruff format --check src tests scripts
mypy
pytest                      # add -m hardware to include physical-camera tests
```

## Rules

* Engines (`camera`, `core`, `inference`, `hardware`, ...) must not import Qt.
* No unbounded queues. Long-running work must be cancellable and must release its resources in `stop()`.
* Never report capabilities you have not measured (GPU use, FPS, accuracy).
* No network access without explicit, user-visible opt-in. Frames never leave the machine.
* Features must be labelled honestly in `docs/STATUS.md` (implemented / partial / mocked / planned).
* New behaviour needs tests. UI tests run offscreen with `pytest-qt`.
