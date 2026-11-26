"""Opt-in Windows Startup-folder integration for the listener only."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def startup_file_path() -> Path | None:
    if os.name != "nt":
        return None
    appdata = os.environ.get("APPDATA", "").strip()
    if not appdata:
        return None
    return Path(appdata) / "Microsoft/Windows/Start Menu/Programs/Startup/HandMouseController.cmd"


def set_startup_enabled(enabled: bool) -> bool:
    startup_file = startup_file_path()
    if startup_file is None:
        return False
    try:
        if enabled:
            project = Path(__file__).with_name("launcher.py").resolve()
            venv_python = project.parent / ".venv" / "Scripts" / "python.exe"
            python_executable = venv_python if venv_python.exists() else Path(sys.executable).resolve()
            startup_file.parent.mkdir(parents=True, exist_ok=True)
            startup_file.write_text(
                f'@echo off\r\ncd /d "{project.parent}"\r\nstart "Hand Mouse Listener" /min "{python_executable}" "{project}"\r\n',
                encoding="utf-8",
            )
        elif startup_file.exists():
            startup_file.unlink()
        return True
    except OSError:
        return False


def is_startup_enabled() -> bool:
    startup_file = startup_file_path()
    return startup_file is not None and startup_file.exists()
