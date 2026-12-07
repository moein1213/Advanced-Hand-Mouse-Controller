# Modular Interaction Architecture

## Runtime boundaries

```text
Camera / keyboard / future VR controller
                |
                v
        Hand and eye trackers
                |
                v
     Landmark filters and gesture state
                |
                v
     Command -> InputQueue -> Arbitrator
                |
       +--------+---------+
       |                  |
       v                  v
 Cursor/OS actions   PaintingEngine
       |                  |
       +--------+---------+
                v
          Feedback/logging
```

The current launcher and headless camera loop remain the production entry point. The modules below define the extension boundary and can be wired into a UI or VR runtime without changing gesture recognition.

## Ownership rules

- Right hand owns painting and normal cursor interaction.
- Left hand owns camera intents.
- Two-hand zoom is an explicit `TWO_HAND` subsystem.
- `InputArbitrator` gives the first valid hand command exclusive ownership until `RELEASE`.
- Emergency commands clear `InputQueue` and always take priority.
- `ModeManager` rejects painting from the left hand and camera commands from the right hand.

## Modules

- `commands.py`: immutable command and priority contract.
- `camera_probe.py`: multi-backend Windows camera probing, handle release, and crash recovery.
- `mp_runtime.py`: pure-ASCII MediaPipe resource bridge for non-ASCII Windows workspace paths.
- `input_queue.py`: thread-safe queue with emergency clearing.
- `input_arbitrator.py`: one active hand owner and cooldown.
- `modes.py`: NORMAL, PAINTING, CAMERA, TWO_HAND, PRECISION, CALIBRATION, PAUSED, EMERGENCY_STOP.
- `painting.py`: hardware-independent strokes, pressure values, undo/redo, export.
- `camera_controller.py`: left-hand camera intent adapter for a future VR/MR runtime.
- `settings_manager.py`: validated in-memory snapshots and JSON persistence.
- `one_euro.py`: low-latency adaptive landmark filtering.
- `zoom.py`: two-hand pinch distance to zoom intent.
- `app_metadata.py`: centralized project, version, copyright, and creator attribution metadata.
- `external_links.py`: strict HTTPS external URL allowlist (`github.com` / `linkedin.com`) and resilient browser launching.
- `localization.py`: multilingual UI catalog with explicit LTR/RTL metadata across 6 languages.
- `ui_theme.py`: WCAG 2.x contrast-verified color tokens and luminance calculation helpers.
- `preflight.py`: offline runtime, dependency, path-bridge, settings, and security diagnostic checks.
- `settings_ui.py`: accessible Tkinter Settings, Diagnostics, and About window (zero camera preview).

## Pressure

Painting accepts physical pressure through `StrokePoint.pressure`. When no sensor exists, the caller can provide a continuous simulated value derived from hold duration or pinch confidence. The engine does not pretend that simulated pressure is hardware pressure.

## VR/MR boundary

`CameraController` emits `CameraCommand` data only. It does not depend on OpenXR, Unity, SteamVR, or a specific headset. A runtime adapter can consume these commands later. No VR hardware is assumed or claimed to be available on a laptop webcam.

## Verification

The unit tests in `tests/test_architecture.py` verify ownership, emergency queue behavior, mode restrictions, painting undo/redo, settings validation, camera intent generation, the Clean Architecture dependency rule (`test_core_modules_respect_dependency_rule`), and per-function cyclomatic complexity bounds (`<= 10`). `tests/test_core_modules.py`, `tests/test_security.py`, `tests/test_interaction.py`, and `tests/test_governance_and_ui.py` cover signal filtering, fail-closed security authentication/logging, pinch stabilization, zoom thresholds, creator/package ownership metadata, strict URL allowlist validation, WCAG contrast, multilingual key parity, and live UI footer accessibility.
