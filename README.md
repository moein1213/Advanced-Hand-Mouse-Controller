# Advanced Hand Mouse Controller

A headless hand-tracking mouse controller for Windows built with OpenCV, MediaPipe, and PyAutoGUI. Camera frames are processed strictly in memory and are never displayed, saved to disk, or transmitted over a network.

For a full Persian user manual, see [help.txt](help.txt). For the modular command and VR/MR boundary design, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Features

- Captures webcam frames strictly in RAM without opening preview windows or writing images to disk.
- Probes `CAMERA_PREFERRED_RESOLUTIONS` up to `CAMERA_MAX_WIDTH` and `CAMERA_MAX_HEIGHT` across configured backends (`dshow`, `msmf`, `any`), with automatic recovery on transient read failures.
- Filters pointer motion using velocity-based acceleration (`acceleration.py`), exponential dead-zone smoothing (`smoother.py`), and a One Euro filter (`one_euro.py`).
- Recognizes left click, double click, hold-and-move drag and drop, index-and-middle-finger right click, vertical open-palm swipe scrolling, and two-hand pinch-distance zoom (`zoom.py`) using hysteresis and multi-frame stabilization (`gestures.py`, `hand_features.py`).
- Registers `Ctrl+Alt+Shift+<key>` global shortcuts via Win32 `RegisterHotKey` (`hotkeys.py`, `launcher.py`) so unmodified `F6`, `F8`, `F9`, `P`, `C`, and `Q` pass normally to active applications.
- Supports on-demand Precision Mode (`Ctrl+Alt+Shift+F6`) and four-corner active-area calibration (`Ctrl+Alt+Shift+C`).
- Ships six runtime profiles (`DEFAULT`, `BROWSING`, `CODING`, `GRAPHICS`, `PRECISION`, and `GAMING` with mouse control disabled) persisted in `settings.json`, creating a `.bak` backup before every write (`profiles.py`, `settings.py`).
- Records headless right-hand pinch strokes with brush settings, undo/redo stacks, and JSON export in `PaintingEngine` (`painting.py`), with no visual canvas UI attached yet.
- Includes optional iris/eye feature extraction via MediaPipe Face Mesh (`face_tracker.py`, disabled by default with `ENABLE_GAZE = False`) that blocks gaze actions until a nine-point `GazeCalibrator` regression is fitted (`gaze.py`).
- Separates input arbitration and device output via `Command`, `InputQueue`, `InputArbitrator`, `ModeManager`, and `CameraController` (`ARCHITECTURE.md`), alongside an optional fail-closed security coordinator (`security_manager.py`, `security_state.py`, `key_manager.py`, `auth_module.py`) controlled by `SECURITY_REQUIRED` in `config.py`.

## Prerequisites

- Windows 10 or Windows 11 (required by `launcher.py`, `hotkeys.py`, and `startup.py` for Win32 global hotkeys and Startup folder integration)
- Python 3.11 (recommended for `mediapipe==0.10.21`)
- A working webcam with camera access enabled in Windows privacy settings

## Installation

Clone the repository and create a virtual environment inside the project directory:

```powershell
git clone <repository-url>
cd hand
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If you plan to enable `SECURITY_REQUIRED = True` in `config.py`, copy `.env.example` to `.env` and supply your own `HAND_MOUSE_KEY_HASH` environment variable (plus real `FaceRecognizer` and `LivenessDetector` implementations in `auth_module.py`). See [Security and Privacy](#security-and-privacy) for details.

## Usage

### Recommended Launch (Global Hotkey Listener)

Run `HandMouseController.cmd` (double-click it or run from terminal) or start `launcher.py` directly:

```powershell
.venv\Scripts\python.exe launcher.py
```

`launcher.py` enforces a single listener instance via a Windows mutex, waits in the background without opening the camera, and starts or stops `hand.py` only when you press `Ctrl+Alt+Shift+F`.

### Global Controls

| Shortcut | Action |
|---|---|
| `Ctrl + Alt + Shift + F` | Start or stop `hand.py` |
| `Ctrl + Alt + Shift + F8` | Enable or disable mouse control |
| `Ctrl + Alt + Shift + F6` | Toggle Precision Mode |
| `Ctrl + Alt + Shift + F9` | Emergency stop (disables cursor, clicks, drag, and active stroke) |
| `Ctrl + Alt + Shift + P` | Toggle headless Painting Mode |
| `Ctrl + Alt + Shift + C` | Start calibration and record each of the four corners |
| `Ctrl + Alt + Shift + Q` | Quit `hand.py` cleanly |

### Hand Gestures

| Gesture | Behavior |
|---|---|
| Index finger extended | Moves the cursor inside the calibrated active area |
| Thumb-index pinch (release) | Left click (two pinches within 0.30s trigger double click) |
| Thumb-index pinch (hold + move) | Drag and drop until pinch release |
| Index + middle fingers extended | Right click on release |
| Open palm vertical swipe | Scroll up or down (horizontal swipes emit internal intents only) |
| Two-hand pinch distance change | `Ctrl + Scroll` zoom in or zoom out |

### Optional Windows Startup Integration

Auto-start with Windows is disabled by default. To register or remove a `.cmd` entry for `launcher.py` in your user Startup folder (`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`):

```powershell
.venv\Scripts\python.exe launcher.py --install-startup
.venv\Scripts\python.exe launcher.py --remove-startup
```

### Direct Development Execution

To run `hand.py` directly during development without `launcher.py`:

```powershell
.venv\Scripts\python.exe hand.py
```

When launched directly, `START_ENABLED` in `config.py` (`False` by default) determines whether mouse output starts enabled or waits for a `TOGGLE` command.

### Configuration

- `config.py`: camera caps and backends, active screen margins, velocity thresholds, One Euro filter parameters, pinch hysteresis thresholds, hotkeys, gaze toggle, and security flags.
- `settings.json`: active runtime profile (`DEFAULT`, `BROWSING`, `CODING`, `GRAPHICS`, `PRECISION`, `GAMING`) and per-profile gain, smoothing, and acceleration scaling.
- `security.json`: declarative security and privacy policy reference.

### Running Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Security and Privacy

- Camera frames are held in RAM only during processing and are never rendered to screen, written to disk, or uploaded.
- `SECURITY_REQUIRED` in `config.py` defaults to `False` so standard hand-mouse controls work immediately.
- When `SECURITY_REQUIRED = True`, `SecurityManager` fails closed until three checks pass: face verification, liveness verification, and key verification. Because no biometric or anti-spoofing model weights are bundled in `auth_module.py` or `liveness.py`, interaction remains locked until you plug in real implementations.
- `KeyManager` verifies keys using a salted `scrypt` hash (`salt$digest`) read from the `HAND_MOUSE_KEY_HASH` environment variable and enforces lockout after `SECURITY_MAX_KEY_ATTEMPTS` failed attempts. Raw keys, frames, and embeddings are never written to `security.log`.

## Project Structure

```text
hand/
├── launcher.py              # Single-instance Windows global hotkey listener and process supervisor
├── hand.py                  # Main headless camera loop orchestration and interaction pipeline
├── camera_probe.py          # Adaptive OpenCV camera probing, FPS measurement, and recovery
├── mp_runtime.py            # Windows ASCII junction bridge for MediaPipe under non-ASCII paths
├── HandMouseController.cmd  # Portable Windows launcher using relative paths
├── config.py                # Runtime constants, thresholds, hotkeys, and feature flags
├── settings.py              # Atomic JSON persistence with .bak backups for settings.json
├── settings.json            # User profile and runtime defaults
├── settings_manager.py      # Validated in-memory settings snapshots
├── profiles.py              # Profile definitions and serialization helpers
├── startup.py               # Opt-in Windows Startup folder integration
├── hotkeys.py               # Win32 RegisterHotKey wrapper
├── global_commands.py       # Atomic local command file bridge between launcher.py and hand.py
├── hand_tracker.py          # MediaPipe Hands wrapper and left/right hand observation extraction
├── hand_features.py         # Scale-normalized landmarks, pinch/palm/fist/point shapes, swipe detector
├── gestures.py              # Hysteresis and stabilization state machine for clicks, drag, and swipes
├── mouse_controller.py      # Bounded PyAutoGUI mouse actions with fail-safe handling
├── acceleration.py          # Smoothstep velocity-based gain curve
├── smoother.py              # Exponential smoother with pixel dead zone
├── one_euro.py              # One Euro low-latency jitter filter
├── zoom.py                  # Two-hand pinch-distance zoom state tracker
├── painting.py              # Headless digital painting stroke engine with undo/redo and export
├── camera_controller.py     # Hardware-independent left-hand camera intent adapter
├── commands.py              # Immutable Command contract and Priority enum
├── input_queue.py           # Thread-safe command queue with emergency clearing
├── input_arbitrator.py      # Single-owner hand arbitration with release cooldown
├── modes.py                 # Application mode enum and subsystem ownership rules
├── face_tracker.py          # Optional MediaPipe Face Mesh iris/eye feature extractor
├── gaze.py                  # Linear-regression gaze calibrator (requires 9 samples)
├── auth_module.py           # Fail-closed face and liveness verification interfaces
├── liveness.py              # Default FailClosedLiveness verifier
├── presence.py              # Single-face presence signal helper
├── key_manager.py           # Salted scrypt key verification and lockout counter
├── security_state.py        # Fail-closed security state machine
├── security_manager.py      # Coordinator for face, liveness, key, session, and lockout
├── security_logger.py       # Sanitized security event logger
├── security.json            # Declarative security policy document
├── requirements.txt         # Python package dependencies
├── pyproject.toml           # Project metadata and linter settings
├── .env.example             # Environment variable template for optional security mode
├── .gitignore               # Standard Python and local runtime ignore rules
├── .gitattributes           # Cross-platform line-ending rules (.cmd CRLF, source LF)
├── .github/
│   └── workflows/
│       └── ci.yml           # Windows Python 3.11 syntax and unit test workflow
├── ARCHITECTURE.md          # Modular boundaries and ownership design notes
├── CONTRIBUTING.md          # Contributor setup and verification guide
├── help.txt                 # Comprehensive Persian user guide
├── LICENSE                  # MIT License
└── tests/
    ├── __init__.py
    ├── test_architecture.py # Queue, arbitrator, mode, painting, settings, and camera intent tests
    ├── test_core_modules.py # Acceleration, smoother, One Euro, features, profiles, and hotkey tests
    ├── test_interaction.py  # Orientation, One Euro filter, gesture, drag, right-click, and zoom tests
    └── test_security.py     # Fail-closed auth, lockout, and emergency-lock tests
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
