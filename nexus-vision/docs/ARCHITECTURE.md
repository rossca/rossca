# Architecture

## Principles

1. **Camera, inference and UI are independent.** They communicate only through
   the frame pipeline (data) and the event bus (state). No engine imports Qt.
2. **Nothing queues without bound.** Every hand-off is a fixed-size buffer that
   drops the oldest frame (backpressure), so latency cannot grow over time.
3. **Measured, not assumed.** Hardware acceleration is reported only after a
   real inference has run on that provider and matched the CPU reference.
4. **Explicit lifecycle.** Every long-running component implements
   `start()` / `stop(timeout)`; `stop` is idempotent and releases OS resources.
5. **Replaceable hot paths.** The capture source (`FrameSource`) and frame
   consumers (`FrameConsumer`) are small protocols, so a C++/Rust capture or
   inference component can be dropped in behind them without touching the UI.

## Component map

```
                +---------------------+        CameraStatusChanged
  FrameSource ->|    CameraEngine     |------------------------------+
  (OpenCV/MF/   |  capture thread     |                              |
   synthetic)   +----------+----------+                              v
                           | Frame (shared, read-only)          +---------+
             +-------------+--------------+                     |EventBus |
             v                            v                     +----+----+
     LatestSlot (preview)          FramePipeline                     |
             |                 one worker + 1-slot buffer      QtEventBridge
             | pulled by QTimer   per consumer, own max FPS          |
             v                            v                          v
        VideoView (UI)        AI modules (Phase 3+)            UI pages (Qt thread)

  PerformanceMonitor <- capture ticks, consumer latency/drops, psutil sampling
  HardwareCapabilityService -> probe report -> provider selection
  PrivacyManager <- camera state -> always-visible indicator
```

## Package layout

The spec's `app/` tree maps to the importable package `src/nexus_vision/`
(`app` is too generic a top-level name for an installable distribution).

| Spec component | Module | Phase 1 state |
|---|---|---|
| Application Bootstrap | `bootstrap.py`, `__main__.py`, `ui/application.py` | Implemented |
| Camera Engine | `camera/engine.py`, `camera/source.py`, `camera/discovery.py` | Implemented |
| Frame Pipeline | `core/pipeline.py`, `camera/buffer.py` | Implemented |
| Inference Engine | `inference/session.py` | Session factory only |
| Model Manager | `inference/` | Planned (Phase 3) |
| Event Engine | `events/bus.py`, `events/types.py` | In-process bus implemented |
| Memory Engine | `memory/` | Planned (Phase 6) |
| Automation Engine | `automation/` | Planned (Phase 8) |
| Plugin Manager | `plugins/` | Planned (Phase 9) |
| Hardware Capability Service | `hardware/capability.py` | Implemented |
| Performance Monitor | `performance/` | Implemented (no GPU utilisation) |
| Privacy Manager | `privacy/manager.py` | Camera-state tracking implemented |
| Licensing Service | `licensing/` | Planned (Phase 10) |
| UI Controller | `ui/` | Shell, Overview, Live Vision, Settings |
| DI container | `core/container.py` | Implemented |
| Settings | `core/config.py` (pydantic, atomic JSON) | Implemented |

## Threading model

| Thread | Owner | Work |
|---|---|---|
| GUI | Qt | Widgets only. Pulls the latest preview frame on a timer (cap = `preview_max_fps`). |
| `camera-<n>` | CameraEngine | `read()` -> wrap in `Frame` -> offer to sinks (non-blocking). |
| `consumer-<name>` | FramePipeline | One per AI module; processes the freshest frame at its own rate. |
| `perf-monitor` | PerformanceMonitor | psutil sampling, 1 Hz. |
| `hw-probe` | HardwareCapabilityService | One-off provider verification at startup. |
| `camera-discovery` | LiveVisionPage | Index probing, so the UI never blocks on drivers. |

Cross-thread UI updates go through `QtEventBridge` signals (queued connections).

## Frames

`Frame.image` is a BGR `uint8` array shared by every consumer without copying.
Consumers must treat it as read-only. Inference modules receive a downscaled
copy from `resize_for_processing()` when `pipeline.processing_width` is set;
the capture resolution itself is never altered.

## Open-core boundary (design, implemented in Phase 10)

* The open-source core (this repository, Apache-2.0) must be fully usable on its own.
* Premium modules will be separate, independently installed packages that plug
  in through the same public interfaces third-party plugins use (`FrameConsumer`,
  event bus, plugin manifest). The core will contain no premium code paths, no
  obfuscated code and no network licence checks; licence validation will be
  local and offline-capable, and never sees frames or snapshots.
