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
from app_metadata import APP_NAME, APP_VERSION, COPYRIGHT
from global_commands import clear_command, send_command
from hotkeys import GlobalHotkeySet
from preflight import run_preflight_checks
from startup import is_startup_enabled, set_startup_enabled


PROJECT_DIR = Path(__file__).resolve().parent
LOG_FILE = PROJECT_DIR / "launcher.log"
HAND_LOG = PROJECT_DIR / "hand.log"
HAND_SCRIPT = PROJECT_DIR / "hand.py"
MUTEX_NAME = "Local\\HandMouseGlobalHotkeyListener"
ERROR_ALREADY_EXISTS = 183
MAX_LOG_BYTES = 1_048_576
START_STOP_DEBOUNCE_SECONDS = 0.35


def _resolve_python() -> Path:
    candidates = (
        PROJECT_DIR / ".venv" / "Scripts" / "python.exe",
        PROJECT_DIR / ".venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable).resolve()


def _rotate_log_if_large(path: Path, max_bytes: int = MAX_LOG_BYTES) -> None:
    try:
        if path.exists() and path.stat().st_size >= max_bytes:
            os.replace(path, path.with_suffix(f"{path.suffix}.1"))
    except OSError:
        pass


def log(message: str) -> None:
    _rotate_log_if_large(LOG_FILE)
    timestamp = datetime.now().isoformat(timespec="seconds")
    clean_message = " ".join(message.splitlines())
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(f"{timestamp} {clean_message}\n")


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


_ERROR_PREFIXES = (
    "ERROR:",
    "Unexpected error:",
    "RuntimeError:",
    "FileNotFoundError:",
    "ModuleNotFoundError:",
    "ImportError:",
    "AttributeError:",
)


def _latest_session_lines(path: Path) -> list[str]:
    try:
        all_lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    except OSError:
        return []
    markers = [idx for idx, line in enumerate(all_lines) if line.startswith("===== ") and "hand.py started" in line]
    return all_lines[markers[-1] + 1 :] if markers else all_lines


def _read_error_summary(path: Path) -> str:
    lines = _latest_session_lines(path)
    for line in reversed(lines):
        if line.startswith(_ERROR_PREFIXES):
            return line
    return lines[-1] if lines else ""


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
        process.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        process.terminate()


def launch_hand(current_process: subprocess.Popen[bytes] | None) -> subprocess.Popen[bytes] | None:
    hotkey_label = config.GLOBAL_HOTKEY.upper()
    if current_process is not None and current_process.poll() is None:
        _stop_hand_process(current_process)
        log(f"EVENT: GLOBAL_HOTKEY KEY: {hotkey_label} ACTION: STOP_HAND_MOUSE")
        print("Hand Mouse stopped.")
        return None
    python_exe = _resolve_python()
    if not python_exe.exists() or not HAND_SCRIPT.exists():
        log("EVENT: GLOBAL_HOTKEY ACTION: LAUNCH_FAILED REASON: PATH_NOT_FOUND")
        _notify_error("Hand Mouse Controller", f"Missing Python or hand.py in:\n{PROJECT_DIR}")
        return None
    clear_command()
    _rotate_log_if_large(HAND_LOG)
    environment = os.environ.copy()
    environment["HAND_MOUSE_AUTHORIZED_START"] = hotkey_label
    environment["PYTHONUNBUFFERED"] = "1"
    with HAND_LOG.open("a", encoding="utf-8") as output:
        output.write(f'===== {datetime.now().isoformat(timespec="seconds")} hand.py started =====\n')
        output.flush()
        process = subprocess.Popen(
            [str(python_exe), str(HAND_SCRIPT)],
            cwd=str(PROJECT_DIR),
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    log(f"EVENT: GLOBAL_HOTKEY KEY: {hotkey_label} ACTION: START_HAND_MOUSE")
    print("Hand Mouse started.")
    return process


def _handle_exit_notification(process: subprocess.Popen[bytes]) -> None:
    exit_code = process.returncode
    log(f"EVENT: HAND_PROCESS_EXITED CODE: {exit_code}")
    if exit_code in (0, None):
        return
    detail = _read_error_summary(HAND_LOG)
    summary = f"hand.py exited with code {exit_code}."
    if detail:
        summary = f"{summary}\n{detail}"
    print(f"ERROR: {summary}")
    _notify_error("Hand Mouse Controller Error", f"{summary}\n\nSee hand.log for details.")


def _build_hotkey_set() -> GlobalHotkeySet:
    return GlobalHotkeySet({
        config.GLOBAL_HOTKEY: "START_STOP",
        config.TOGGLE_HOTKEY: "TOGGLE",
        config.PRECISION_HOTKEY: "PRECISION",
        config.EMERGENCY_STOP_HOTKEY: "EMERGENCY_STOP",
        config.PAINTING_HOTKEY: "PAINTING",
        config.CALIBRATION_HOTKEY: "CALIBRATE",
        config.QUIT_HOTKEY: "QUIT",
    })


def _run_doctor() -> int:
    checks = run_preflight_checks()
    for check in checks:
        tag = "PASS" if check.passed else "FAIL"
        print(f"[{tag}] {check.key}: {check.detail}")
    return 0 if all(item.passed for item in checks) else 1


def _print_help() -> int:
    print(f"{APP_NAME} v{APP_VERSION}")
    print("Usage: launcher.py [--settings | --doctor | --version | --install-startup | --remove-startup | --help]")
    return 0


def _handle_startup_cli(enabled: bool) -> int:
    ok = set_startup_enabled(enabled)
    label = "installed" if enabled else "removed"
    print(f"Listener Startup {label}: {ok}")
    if enabled:
        return 0 if ok else 1
    return 0 if (ok or not is_startup_enabled()) else 1


def _handle_cli_flag(argv: list[str]) -> int | None:
    if "--help" in argv or "-h" in argv:
        return _print_help()
    if "--version" in argv:
        print(f"{APP_NAME} v{APP_VERSION} ({COPYRIGHT})")
        return 0
    if "--doctor" in argv or "--check" in argv:
        return _run_doctor()
    if "--settings" in argv or "--ui" in argv:
        from settings_ui import main as run_settings_ui

        run_settings_ui()
        return 0
    if "--install-startup" in argv:
        return _handle_startup_cli(True)
    if "--remove-startup" in argv:
        return _handle_startup_cli(False)
    return None


def _dispatch_hotkey_action(
    action: str | None,
    current_process: subprocess.Popen[bytes] | None,
    last_start_stop_at: float,
) -> tuple[subprocess.Popen[bytes] | None, float]:
    if action == "START_STOP":
        now = time.monotonic()
        if last_start_stop_at < 0 or now - last_start_stop_at >= START_STOP_DEBOUNCE_SECONDS:
            return launch_hand(current_process), now
        return current_process, last_start_stop_at
    if action is not None and current_process is not None and current_process.poll() is None:
        send_command(action)
    return current_process, last_start_stop_at


def _run_listener_loop(hotkey: GlobalHotkeySet) -> None:
    current_process: subprocess.Popen[bytes] | None = None
    last_start_stop_at = -1.0
    try:
        while True:
            action = hotkey.poll()
            current_process, last_start_stop_at = _dispatch_hotkey_action(action, current_process, last_start_stop_at)
            if current_process is not None and current_process.poll() is not None:
                _handle_exit_notification(current_process)
                current_process = None
            time.sleep(0.02)
    except KeyboardInterrupt:
        log("EVENT: LISTENER_STOPPED")
    finally:
        hotkey.unregister()
        if current_process is not None and current_process.poll() is None:
            _stop_hand_process(current_process)


def main() -> None:
    cli_exit = _handle_cli_flag(sys.argv)
    if cli_exit is not None:
        if cli_exit != 0:
            raise SystemExit(cli_exit)
        return
    mutex = acquire_single_listener()
    if mutex is None:
        log("EVENT: START ACTION: SKIPPED REASON: LISTENER_ALREADY_RUNNING")
        print("Hand Mouse Listener is already running.")
        return
    hotkey = _build_hotkey_set()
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
    try:
        _run_listener_loop(hotkey)
    finally:
        ctypes.windll.kernel32.ReleaseMutex(mutex)
        ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
