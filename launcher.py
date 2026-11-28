"""Only authorized entry point for the Hand Mouse controller on Windows."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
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


def _read_last_log_line(path: Path) -> str:
    try:
        lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
        return lines[-1] if lines else ""
    except OSError:
        return ""


def _notify_error(title: str, message: str) -> None:
    if os.name != "nt" or os.environ.get("HAND_MOUSE_NO_GUI_ALERTS") == "1" or not hasattr(ctypes, "windll"):
        return
    threading.Thread(
        target=lambda: ctypes.windll.user32.MessageBoxW(None, message, title, 0x10),
        daemon=True,
    ).start()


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
        print("Hand Mouse stopped.")
        return None
    if not PYTHON.exists() or not HAND_SCRIPT.exists():
        log("EVENT: GLOBAL_HOTKEY ACTION: LAUNCH_FAILED REASON: PATH_NOT_FOUND")
        _notify_error("Hand Mouse Controller", f"Missing Python or hand.py in:\n{PROJECT_DIR}")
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
    print("Hand Mouse started.")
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
        print("Hand Mouse Listener is already running.")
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
        _notify_error(
            "Hand Mouse Controller",
            f"Could not register global hotkey: {failed_key}\nAnother application may already use this shortcut.",
        )
        ctypes.windll.kernel32.ReleaseMutex(mutex)
        ctypes.windll.kernel32.CloseHandle(mutex)
        return
    log(f"EVENT: LISTENER_READY KEY: {hotkey_label}")
    print(f"Hand Mouse Listener ready. Press {hotkey_label} to start/stop, Ctrl+C here to exit.")
    current_process: subprocess.Popen[bytes] | None = None
    last_start_stop_at = -1.0
    try:
        while True:
            action = hotkey.poll()
            if action == "START_STOP":
                now = time.monotonic()
                if last_start_stop_at < 0 or now - last_start_stop_at >= 0.35:
                    last_start_stop_at = now
                    current_process = launch_hand(current_process)
            elif action is not None and current_process is not None and current_process.poll() is None:
                send_command(action)
            if current_process is not None and current_process.poll() is not None:
                exit_code = current_process.returncode
                log(f"EVENT: HAND_PROCESS_EXITED CODE: {exit_code}")
                if exit_code not in (0, None):
                    detail = _read_last_log_line(HAND_LOG)
                    summary = f"hand.py exited with code {exit_code}."
                    if detail:
                        summary = f"{summary}\n{detail}"
                    print(f"ERROR: {summary}")
                    _notify_error("Hand Mouse Controller Error", f"{summary}\n\nSee hand.log for details.")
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
