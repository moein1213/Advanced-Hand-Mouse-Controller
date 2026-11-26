# Contributing

Contributions to Advanced Hand Mouse Controller are welcome. Keep changes scoped, preserve local-only camera privacy, and verify unit tests before opening a pull request.

## Local Setup

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Verification

Run syntax compilation and the full unit test suite after every change:

```powershell
.venv\Scripts\python.exe -m py_compile launcher.py hand.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Guidelines

- Keep camera frames in memory only; never display, save, or transmit raw images.
- Keep `SECURITY_REQUIRED` fail-closed when modifying `auth_module.py`, `liveness.py`, `key_manager.py`, or `security_manager.py`.
- Never commit `.env`, `*.log`, `.venv/`, `.hand_command`, or `settings.json.bak`.
- Document new configuration keys in `config.py` and `README.md`.
