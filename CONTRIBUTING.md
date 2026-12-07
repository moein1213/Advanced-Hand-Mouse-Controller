# Contributing to Advanced Hand Mouse Controller

Contributions to Advanced Hand Mouse Controller are welcome. Keep changes focused, preserve local-only RAM camera privacy, keep every function at cyclomatic complexity `<= 10`, and pass all automated checks before opening a pull request.

## Prerequisites & Local Setup

- Windows 10 or Windows 11 (required by Win32 `RegisterHotKey`, Windows Startup integration, and DPI helpers)
- Python 3.11 (`mediapipe==0.10.21`)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Build, Syntax & Verification Commands

Run full bytecode compilation, CLI preflight diagnostics, and the complete `unittest` suite after every change:

```powershell
.venv\Scripts\python.exe -m py_compile (Get-ChildItem *.py, tests\*.py, scripts\*.py | ForEach-Object { $_.FullName })
.venv\Scripts\python.exe launcher.py --version
.venv\Scripts\python.exe launcher.py --doctor
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Adding or Updating UI Languages

1. Add or update the `LanguageSpec` and translation keys in `localization.py`.
2. Verify 100% translation key coverage, RTL/LTR metadata, and localized external-link error fallbacks by running the test suite.
3. Avoid using em dash characters (`—`) in UI copy.

## Engineering & Privacy Guidelines

- Keep camera frames strictly in volatile RAM; never display preview windows, write images to disk, or transmit frames over a network.
- Keep `SECURITY_REQUIRED` fail-closed when modifying `auth_module.py`, `liveness.py`, `key_manager.py`, or `security_manager.py`.
- Keep core domain modules independent of `cv2`, `mediapipe`, `pyautogui`, `hand`, and `launcher` (enforced by `tests/test_architecture.py`).
- Never commit `.env`, `*.log`, `.venv/`, `.hand_command`, or `settings.json.bak`.

## Governance & Attribution

- **Original Author & Maintainer:** Moein Eshaghian (`@moein1213`).
- External contributions are accepted strictly through **Fork -> Feature Branch -> Pull Request** (no direct pushes to `main`).
- All automated CI tests and complexity/architecture checks must pass before review.
- Contributors must preserve all existing copyright notices, `LICENSE`, package/installer/app author metadata (`pyproject.toml`, `app_metadata.py`, `assets/version_info.txt`), and the in-app creator attribution footer (`settings_ui.py`).
