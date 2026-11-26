"""Only authorized entry point for the Hand Mouse controller on Windows."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import config
from global_commands import clear_command, send_command
from hotkeys import GlobalHotkeySet
from startup import set_startup_enabled


PROJECT_DIR = Path(__file__).resolve().parent
LOG_FILE = PROJECT_DIR / "launcher.log"
HAND_LOG = PROJECT_DIR / "hand.log"
HAND_SCRIPT = PROJECT_DIR / "hand.py"
MUTEX_NAME = "Local\\HandMouseGlobalHotkeyListener"
ERROR_ALREADY_EXISTS = 183


def _resolve_python() -> Path:
    candidates = (
        PROJECT_DIR / ".venv" / "Scripts" / "python.exe",
        PROJECT_DIR / ".venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable).resolve()


PYTHON = _resolve_python()


def log(message: str) -> None:
    timestamp = datetime.now().isoformat(timespec="seconds")
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(f"{timestamp} {message}\n")


def acquire_single_listener() -> object | None:
    if not hasattr(ctypes, "windll"):
        return None
    handle = ctypes.windll.kernel32.CreateMutexW(None, True, MUTEX_NAME)
    if not handle or ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
        return None
    return handle


def _stop_hand_process(process: subprocess.Popen[bytes]) -> None:
    send_command("QUIT")
    try:
        process.wait(timeout=3.0)
    except subprocess.TimeoutExpired:
        process.terminate()


def launch_hand(current_process: subprocess.Popen[bytes] | None) -> subprocess.Popen[bytes] | None:
    hotkey_label = config.GLOBAL_HOTKEY.upper()
    if current_process is not None and current_process.poll() is None:
        _stop_hand_process(current_process)
        log(f"EVENT: GLOBAL_HOTKEY KEY: {hotkey_label} ACTION: STOP_HAND_MOUSE")
        return None
    if not PYTHON.exists() or not HAND_SCRIPT.exists():
        log("EVENT: GLOBAL_HOTKEY ACTION: LAUNCH_FAILED REASON: PATH_NOT_FOUND")
        return None
    clear_command()
    environment = os.environ.copy()
    environment["HAND_MOUSE_AUTHORIZED_START"] = hotkey_label
    environment["PYTHONUNBUFFERED"] = "1"
    with HAND_LOG.open("a", encoding="utf-8") as output:
        output.write(f'===== {datetime.now().isoformat(timespec="seconds")} hand.py started =====\n')
        output.flush()
        process = subprocess.Popen(
            [str(PYTHON), str(HAND_SCRIPT)],
            cwd=str(PROJECT_DIR),
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    log(f"EVENT: GLOBAL_HOTKEY KEY: {hotkey_label} ACTION: START_HAND_MOUSE")
    return process


def main() -> None:
    if "--install-startup" in sys.argv:
        print("Listener Startup installed:", set_startup_enabled(True))
        return
    if "--remove-startup" in sys.argv:
        print("Listener Startup removed:", set_startup_enabled(False))
        return
    mutex = acquire_single_listener()
    if mutex is None:
        log("EVENT: START ACTION: SKIPPED REASON: LISTENER_ALREADY_RUNNING")
        return
    hotkey = GlobalHotkeySet({
        config.GLOBAL_HOTKEY: "START_STOP",
        config.TOGGLE_HOTKEY: "TOGGLE",
        config.PRECISION_HOTKEY: "PRECISION",
        config.EMERGENCY_STOP_HOTKEY: "EMERGENCY_STOP",
        config.PAINTING_HOTKEY: "PAINTING",
        config.CALIBRATION_HOTKEY: "CALIBRATE",
        config.QUIT_HOTKEY: "QUIT",
    })
    hotkey_label = config.GLOBAL_HOTKEY.upper()
    if not hotkey.register():
        failed_key = (hotkey.failed_specification or config.GLOBAL_HOTKEY).upper()
        log(f"EVENT: START ACTION: HOTKEY_REGISTRATION_FAILED KEY: {failed_key}")
        ctypes.windll.kernel32.ReleaseMutex(mutex)
        ctypes.windll.kernel32.CloseHandle(mutex)
        return
    log(f"EVENT: LISTENER_READY KEY: {hotkey_label}")
    current_process: subprocess.Popen[bytes] | None = None
    try:
        while True:
            action = hotkey.poll()
            if action == "START_STOP":
                current_process = launch_hand(current_process)
            elif action is not None and current_process is not None and current_process.poll() is None:
                send_command(action)
            if current_process is not None and current_process.poll() is not None:
                log(f"EVENT: HAND_PROCESS_EXITED CODE: {current_process.returncode}")
                current_process = None
            time.sleep(0.02)
    except KeyboardInterrupt:
        log("EVENT: LISTENER_STOPPED")
    finally:
        hotkey.unregister()
        if current_process is not None and current_process.poll() is None:
            _stop_hand_process(current_process)
        ctypes.windll.kernel32.ReleaseMutex(mutex)
        ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
