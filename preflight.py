"""Diagnostic preflight verification without opening a camera preview."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path

import config
from mp_runtime import resolve_ascii_base_dir
from settings import SETTINGS_PATH, load_settings
from settings_manager import SettingsManager
from startup import is_startup_enabled


@dataclass(frozen=True)
class PreflightCheck:
    key: str
    passed: bool
    detail: str


def _check_python_version() -> PreflightCheck:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    return PreflightCheck("python", sys.version_info >= (3, 11), version)


def _check_dependency(module_name: str) -> PreflightCheck:
    found = importlib.util.find_spec(module_name) is not None
    return PreflightCheck(f"dep_{module_name}", found, "installed" if found else "missing")


def _check_mediapipe_path() -> PreflightCheck:
    project_path = Path(__file__).resolve().parent
    if str(project_path).isascii():
        return PreflightCheck("ascii_bridge", True, "ASCII workspace")
    ascii_dir = resolve_ascii_base_dir()
    if ascii_dir is not None:
        return PreflightCheck("ascii_bridge", True, str(ascii_dir))
    return PreflightCheck("ascii_bridge", False, "no writable ASCII directory")


def _check_settings() -> PreflightCheck:
    try:
        loaded = load_settings()
        SettingsManager(loaded)
        profile = str(loaded.get("profile", "DEFAULT"))
        location = SETTINGS_PATH.name if SETTINGS_PATH.exists() else "defaults"
        return PreflightCheck("settings", True, f"{location} ({profile})")
    except Exception as error:
        return PreflightCheck("settings", False, str(error))


def _check_security_policy() -> PreflightCheck:
    if not config.SECURITY_REQUIRED:
        return PreflightCheck("security", True, "standard mode (SECURITY_REQUIRED=False)")
    return PreflightCheck("security", True, "fail-closed mode (SECURITY_REQUIRED=True)")


def _check_startup() -> PreflightCheck:
    enabled = is_startup_enabled()
    return PreflightCheck("startup", True, "enabled" if enabled else "disabled")


def run_preflight_checks() -> list[PreflightCheck]:
    """Run offline runtime, dependency, path, settings, and security diagnostics."""
    return [
        _check_python_version(),
        _check_dependency("cv2"),
        _check_dependency("mediapipe"),
        _check_dependency("numpy"),
        _check_dependency("pyautogui"),
        _check_dependency("tkinter"),
        _check_mediapipe_path(),
        _check_settings(),
        _check_security_policy(),
        _check_startup(),
    ]
