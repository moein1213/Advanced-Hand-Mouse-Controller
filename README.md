<div align="center">
  <img src="docs/images/app_icon.png" alt="Advanced Hand Mouse Controller Icon" width="88" height="88" />
  <h1>Advanced Hand Mouse Controller</h1>
  <p>
    <strong>Control your Windows 10 and 11 cursor, clicks, drag-and-drop, scroll, and two-hand zoom via webcam with strict RAM-only frame processing and zero camera preview.</strong>
  </p>

  <p>
    <img alt="Platform" src="https://img.shields.io/badge/Windows-10%20%2F%2011-0F6E65?style=flat-square" />
    <img alt="Runtime" src="https://img.shields.io/badge/Python-3.11%20%2B%20MediaPipe-1E293B?style=flat-square" />
    <img alt="Languages" src="https://img.shields.io/badge/Languages-6%20(EN%20Default%20%2B%20RTL)-0B5CAD?style=flat-square" />
    <img alt="Tests" src="https://img.shields.io/badge/Tests-64%20PASS-14532D?style=flat-square" />
    <img alt="License" src="https://img.shields.io/badge/License-MIT-475569?style=flat-square" />
  </p>

  <p>
    <a href="#persian-summary">معرفی فارسی</a> •
    <a href="#download--portable-setup">Quick Setup &amp; Portable</a> •
    <a href="#how-the-pipeline-works">Architecture</a> •
    <a href="#screenshots">Screenshots</a> •
    <a href="#build--verify-from-source">Build &amp; Test</a> •
    <a href="help.txt">Persian Guide</a>
  </p>
</div>

---

<a id="persian-summary"></a>
<div dir="rtl">

## چکیده و معرفی پروژه (نمای کلی)

**این پروژه به چه دردی می‌خورد؟**
**Advanced Hand Mouse Controller** وب‌کم معمولی ویندوز ۱۰ و ۱۱ را بدون نیاز به سخت‌افزار جانبی و بدون باز کردن هیچ پنجره دوربینی، به یک سیستم کنترل دقیق و بدون تماس ماوس (حرکت نشانگر، کلیک چپ و دابل‌کلیک، Drag & Drop، کلیک راست، اسکرول و زوم دو دستی) تبدیل می‌کند. این ابزار برای کنترل از راه دور، کارهای بدون تماس دست، ارائه‌ها و سناریوهای دسترس‌پذیری طراحی شده است.

**ویژگی‌ها و برتری‌های کلیدی این پیاده‌سازی:**

- **حریم خصوصی واقعی با پردازش فقط در RAM:** فریم‌های دوربین هرگز روی صفحه نمایش داده نمی‌شوند، روی دیسک ذخیره نمی‌گردند و به شبکه ارسال نمی‌شوند.
- **حرکت نرم و ژست‌های پایدار بدون کلیک اشتباه:** ترکیب فیلتر تطبیقی `One Euro`، Dead Zone پیکسلی و شتاب‌دهی سرعت‌محور در کنار پایدارسازی چندفریمی (`GestureEngine`) و آستانه دوگانه پینچ (Hysteresis)، لرزش طبیعی دست را حذف می‌کند.
- **کلیدهای میانبر سراسری بدون تداخل با برنامه‌ها:** کنترل‌ها از طریق `Win32 RegisterHotKey` با ترکیب‌های `Ctrl + Alt + Shift + <key>` ثبت می‌شوند تا کلیدهای عادی ویرایشگر کد و مرورگر بدون مزاحمت به برنامه فعال برسند.
- **رفع دائمی مشکل مسیر فارسی در ویندوز (`mp_runtime.py`):** با ساخت شفاف پیوند NTFS با مسیر انگلیسی، خطای شناخته‌شده بارگذاری مدل‌های `MediaPipe` در پوشه‌ها و نام‌های کاربری فارسی برطرف شده است.
- **پنل تنظیمات ۶ زبانه و مهندسی قابل اتکا:** رابط تنظیمات با زبان پیش‌فرض انگلیسی، پشتیبانی زنده چیدمان راست‌به‌چپ (فارسی و عربی)، ۶ پروفایل تعاملی، کالیبراسیون ۴ گوشه، کنتراست تاییدشده WCAG 2.2 AA، کنترل امنیتی Fail-Closed و ۶۴ تست خودکار در CI همراه شده است.

*تمام جزئیات فنی، مستندات معماری، راهنمای نصب پورتابل، کدها و دستورهای ساخت در بخش‌های انگلیسی زیر به‌صورت دقیق شرح داده شده‌اند.*

</div>

---

## Why This Project Exists

Most webcam-mouse prototypes suffer from four practical blockers in daily Windows use: noisy cursor jitter at rest, accidental clicks from single-frame landmark drops, shortcut collisions with active editors or browsers, and privacy anxiety when a debug camera window remains visible. On non-ASCII Windows paths (such as Persian user directories), MediaPipe's native C++ resource loader also fails to load `.binarypb` graphs without an ASCII junction bridge.

**Advanced Hand Mouse Controller** addresses all of those cleanly in modular Python (`OpenCV` + `MediaPipe` + `PyAutoGUI` + built-in `Tkinter` & `Win32` APIs): camera frames remain strictly in volatile RAM without any preview window, pointer motion passes through a velocity-adaptive One Euro + dead-zone smoother pipeline, global controls reserve `Ctrl+Alt+Shift+<key>` via Win32 `RegisterHotKey`, and `mp_runtime.py` transparently resolves pure-ASCII MediaPipe graph paths.

---

## Download & Portable Setup

### Portable / USB Flash-Drive Deployment
Download the latest archive from the [**Latest GitHub Release**](../../releases/latest) or clone this repository onto any local folder or USB drive:

```powershell
git clone https://github.com/moein1213/Advanced-Hand-Mouse-Controller.git
cd Advanced-Hand-Mouse-Controller
powershell -ExecutionPolicy Bypass -File .\scripts\setup_portable.ps1 -DesktopShortcut
```

- **Double-click launch:** Use `HandMouseController.cmd` to start the single-instance background hotkey listener (`launcher.py`), or `HandMouseSettings.cmd` to open the multilingual Settings & Diagnostics UI (`settings_ui.py`).
- **Zero camera preview, zero cloud:** No images are ever displayed, saved to disk, or sent over a network.
- **Portable non-ASCII path support:** Works inside localized Windows folders (`C:\drive d\...`) via `mp_runtime.py`.

### CLI Flags (`launcher.py`)
```powershell
.venv\Scripts\python.exe launcher.py --settings         # Open Settings, Calibration & About UI
.venv\Scripts\python.exe launcher.py --doctor           # Run offline preflight checks (no camera popup)
.venv\Scripts\python.exe launcher.py --version          # Print application version and copyright
.venv\Scripts\python.exe launcher.py --install-startup  # Register listener in Windows user Startup
.venv\Scripts\python.exe launcher.py --remove-startup   # Remove listener from Windows Startup
.venv\Scripts\python.exe launcher.py --help             # Print CLI options and usage
```

---

## Core Features

- **Strict RAM-Only Camera Pipeline (`camera_probe.py`, `hand.py`):** Probes preferred resolutions across Windows `dshow` / `msmf` / `any` backends with automatic read-failure recovery while keeping frames strictly in volatile memory.
- **Low-Latency Precision Filtering (`one_euro.py`, `smoother.py`, `acceleration.py`):** Combines a One Euro jitter filter, smoothstep velocity-based cursor acceleration, and a pixel dead zone.
- **Hysteresis & Multi-Frame Gesture Stability (`gestures.py`, `hand_features.py`):** Separates pinch start/release thresholds and requires 3-frame stabilization before firing left click, double click (`<= 0.30s`), drag-and-drop, right click, vertical open-palm scroll, or two-hand zoom (`zoom.py`).
- **Conflict-Free Global Hotkeys (`hotkeys.py`, `launcher.py`):** Registers `Ctrl+Alt+Shift+<key>` combinations directly with Win32 `RegisterHotKey` so unmodified `F6`, `F8`, `F9`, `P`, `C`, and `Q` reach active applications untouched.
- **Six Runtime Profiles & Atomic Persistence (`profiles.py`, `settings.py`, `settings_manager.py`):** Ships `DEFAULT`, `BROWSING`, `CODING`, `GRAPHICS`, `PRECISION`, and `GAMING` (output disabled) persisted atomically with `.json.bak` backups.
- **Multilingual Settings & About UI (`settings_ui.py`, `localization.py`, `ui_theme.py`):** Accessible 6-language control panel with live LTR/RTL layout switching, WCAG 2.2 AA contrast (`>= 4.5:1`), offline preflight checks, and strict HTTPS allowlist validation (`external_links.py`).
- **Modular Extension Boundaries (`ARCHITECTURE.md`):** Separates headless OS actions from `PaintingEngine` (`painting.py`), `CameraController` (`camera_controller.py`), optional calibrated `GazeCalibrator` (`face_tracker.py`, `gaze.py`), and fail-closed `SecurityManager` (`security_manager.py`).

> [!IMPORTANT]
> **Calibrate Your Active Tracking Area on First Use (`Ctrl + Alt + Shift + C`):** Camera field-of-view, monitor aspect ratio, and seating distance differ on every desk. After starting hand tracking (`Ctrl + Alt + Shift + F`), point to your comfortable **Top-Left**, **Top-Right**, **Bottom-Right**, and **Bottom-Left** reach corners and press **`Ctrl + Alt + Shift + C`** at each corner. The calibrated area saves automatically to `settings.json` so you reach every monitor edge smoothly without overextending your arm.

---

## Screenshots

| Settings & Interaction Profiles (English Default) | Global Hotkeys, Gestures & Calibration |
| :---: | :---: |
| ![General and Profiles EN](docs/images/settings_en_general.png) | ![Controls and Calibration EN](docs/images/settings_en_controls.png) |

<details>
<summary>More screenshots: System Diagnostics &amp; About (EN) and Live RTL Persian Mode (FA)</summary>

| System Preflight &amp; About (EN) | Live RTL Switching (Persian UI) |
| :---: | :---: |
| ![Diagnostics and About EN](docs/images/settings_en_diagnostics.png) | ![Persian RTL UI](docs/images/settings_fa_rtl.png) |

</details>

---

## How the Pipeline Works

```mermaid
flowchart TD
    A["Global Hotkey Listener (launcher.py / Win32 RegisterHotKey)"] -->|"Ctrl+Alt+Shift+F / Commands"| B["Headless Camera Loop (hand.py / camera_probe.py)"]
    B -->|"RAM-only mirrored RGB frame"| C["MediaPipe Hands + ASCII Bridge (hand_tracker.py / mp_runtime.py)"]
    C -->|"Scale-normalized landmarks"| D["Gesture & Filter Pipeline (hand_features.py / GestureEngine / OneEuroPointFilter)"]
    D -->|"Single-hand pointer / click / drag"| E["MouseController (PyAutoGUI clamped & FailSafe guarded)"]
    D -->|"Painting mode (Ctrl+Alt+Shift+P)"| F["PaintingEngine (headless strokes + undo/redo)"]
    D -->|"Two-hand pinch distance"| G["TwoHandZoom (Ctrl + Scroll)"]
    H["Settings & Diagnostics UI (settings_ui.py)"] <-->|"Atomic JSON + .bak"| I["SettingsManager (settings.json)"]
```

### Engineering Highlights
1. **Pure-ASCII Windows MediaPipe Bridge (`mp_runtime.py`):** Automatically detects non-ASCII package paths on Windows and mounts a deterministic NTFS junction under a writable ASCII directory (falling back to `PUBLIC` if `LOCALAPPDATA` itself contains non-ASCII characters) with zero console flash.
2. **Enforced Clean Dependency Rule & Bounded Complexity (`tests/test_architecture.py`):** Automated AST tests verify that all 27 domain/utility modules stay strictly decoupled from `cv2`, `mediapipe`, `pyautogui`, `hand`, and `launcher`, and that every function across the codebase maintains cyclomatic complexity `<= 10`.
3. **Fail-Closed Security & Allowlisted Links (`security_manager.py`, `external_links.py`):** Biometric gating defaults off for convenience (`SECURITY_REQUIRED = False`) and fails closed when enabled (`FailClosedLiveness` + salted `scrypt` lockout), while all UI links enforce HTTPS-only exact host matching (`github.com` / `linkedin.com`) with localized failure recovery.

---

## Project Structure

```text
hand/
├── assets/
│   ├── app.ico                  # Multi-resolution application icon (16..256px)
│   └── version_info.txt         # Windows PE VersionInfo metadata resource
├── docs/
│   ├── images/                  # Rendered UI screenshots and app icon
│   └── LINKEDIN_POST.md         # Ready-to-publish English & Persian showcase posts
├── scripts/
│   ├── build_icon.py            # Procedural multi-resolution ICO/PNG generator
│   ├── capture_screenshots.py   # Live Win32 PrintWindow screenshot generator
│   └── setup_portable.ps1       # Portable / flash-drive setup & shortcut script
├── tests/
│   ├── test_architecture.py     # Dependency rule, cyclomatic complexity <= 10, IPC & runtime tests
│   ├── test_core_modules.py     # Acceleration, smoother, One Euro, profiles & settings tests
│   ├── test_governance_and_ui.py# Creator metadata, URL allowlist, WCAG contrast & live UI tests
│   ├── test_interaction.py      # Gesture hysteresis, drag release, two-hand tracking & zoom tests
│   └── test_security.py         # Fail-closed authentication, scrypt lockout & log sanitization
├── acceleration.py              # Smoothstep velocity-based cursor acceleration curve
├── app_metadata.py              # Single source of truth for version, copyright & creator URLs
├── auth_module.py               # Pluggable face recognition & liveness verifier interfaces
├── camera_controller.py         # Left-hand camera intent adapter for future VR/MR extension
├── camera_probe.py              # Multi-backend webcam probing & transient read recovery
├── commands.py                  # Immutable command & priority contract
├── config.py                    # Tunable tracking, gesture, hotkey & security defaults
├── external_links.py            # Strict HTTPS allowlist validator & resilient browser launcher
├── face_tracker.py              # Optional MediaPipe Face Mesh iris gaze feature extractor
├── gaze.py                      # Calibrated gaze predictor (inert until calibrated)
├── gestures.py                  # Hysteresis & multi-frame stabilization state machine
├── global_commands.py           # Atomic .hand_command IPC channel with transient retry
├── hand.py                      # Headless camera orchestration & gesture dispatch loop
├── hand_features.py             # Scale-normalized landmark geometry & swipe detection
├── hand_tracker.py              # MediaPipe Hands wrapper & left/right observation extraction
├── hotkeys.py                   # Win32 RegisterHotKey conflict-free shortcut supervisor
├── input_arbitrator.py          # Single-owner hand command arbitration
├── input_queue.py               # Thread-safe priority queue with emergency clearing
├── key_manager.py               # Salted scrypt security key verifier with timed lockout
├── launcher.py                  # Single-instance Windows hotkey supervisor & CLI (--doctor/--settings)
├── liveness.py                  # Fail-closed anti-spoofing liveness gate
├── localization.py              # 6-language UI string catalog with RTL/LTR metadata
├── modes.py                     # Explicit interaction mode & hand-ownership state machine
├── mouse_controller.py          # Clamped, FailSafe-guarded PyAutoGUI mouse adapter
├── mp_runtime.py                # Windows ASCII junction bridge for MediaPipe
├── one_euro.py                  # Low-latency One Euro jitter filter
├── painting.py                  # Headless digital stroke engine with undo/redo & export
├── preflight.py                 # Offline system & dependency health checks
├── presence.py                  # Idle presence tracker
├── profiles.py                  # Validated interaction profiles (DEFAULT..GAMING)
├── security_logger.py           # Control-character-sanitized security event logger
├── security_manager.py          # Fail-closed security session coordinator
├── security_state.py            # Explicit security session state machine
├── settings.py                  # Atomic settings.json persistence with .bak backup
├── settings_manager.py          # Transactional in-memory settings validation & snapshots
├── settings_ui.py               # Accessible Tkinter Settings, Controls & About window
├── smoother.py                  # Exponential delta smoother & pixel dead zone
├── startup.py                   # Opt-in Windows Startup integration for the listener
├── ui_theme.py                  # Calibrated palette & WCAG 2.x luminance/contrast calculator
├── zoom.py                      # Two-hand pinch distance zoom intent detector
├── HandMouseController.cmd      # Portable one-click background listener launcher
├── HandMouseSettings.cmd        # Portable one-click Settings & About UI launcher
├── requirements.txt             # Pinned Python runtime dependencies
├── settings.json                # Active user profile, calibration & pointer preferences
├── security.json                # Security policy configuration
├── ARCHITECTURE.md              # Modular boundaries & VR/MR extension notes
├── CHANGELOG.md                 # Release notes
├── CONTRIBUTING.md              # Setup, verification commands & governance rules
├── LICENSE                      # MIT License (Copyright (c) 2026 Moein Eshaghian)
├── pyproject.toml               # PEP 621 package, script & ownership metadata
├── README.md                    # Project overview
├── SECURITY.md                  # Privacy, fail-closed security & vulnerability reporting
└── help.txt                     # Full Persian user guide
```

---

## Build & Verify from Source

Requires **Windows 10 / 11** and **Python 3.11**:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt

# Compile-check all modules, verify CLI diagnostics, and run all 64 automated tests
.venv\Scripts\python.exe -m py_compile (Get-ChildItem *.py, tests\*.py, scripts\*.py | ForEach-Object { $_.FullName })
.venv\Scripts\python.exe launcher.py --version
.venv\Scripts\python.exe launcher.py --doctor
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Supported Languages

| Code | Language | Layout | Default |
| :--- | :--- | :---: | :---: |
| `en` | English | LTR | **Yes** |
| `fa` | فارسی (Persian) | RTL | - |
| `ar` | العربية (Arabic) | RTL | - |
| `es` | Español | LTR | - |
| `de` | Deutsch | LTR | - |
| `tr` | Türkçe | LTR | - |

---

## Original Author & Creator

**Moein Eshaghian** — Creator & Original Idea Author
- GitHub: [@moein1213](https://github.com/moein1213)
- LinkedIn: [Moein Eshaghian](https://www.linkedin.com/in/%D9%85%D8%B9%DB%8C%D9%86-%D8%A7%D8%B3%D8%AD%D8%A7%D9%82%DB%8C%D8%A7%D9%86-616b9b34a)

---

## License

Released under the [MIT License](LICENSE).
