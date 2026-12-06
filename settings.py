"""Safe JSON persistence for user settings."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from profiles import DEFAULT_PROFILES, profiles_from_dict, profiles_to_dict


SETTINGS_PATH = Path(__file__).with_name("settings.json")


def _default_settings() -> dict[str, Any]:
    return {"profile": "DEFAULT", "profiles": profiles_to_dict(DEFAULT_PROFILES)}


def load_settings() -> dict[str, Any]:
    if not SETTINGS_PATH.exists():
        return _default_settings()
    try:
        with SETTINGS_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            return _default_settings()
        profile_name = data.get("profile", "DEFAULT")
        data["profile"] = profile_name if isinstance(profile_name, str) and profile_name.strip() else "DEFAULT"
        data["profiles"] = profiles_to_dict(profiles_from_dict(data.get("profiles", {})))
        return data
    except (OSError, ValueError, TypeError):
        return _default_settings()


def save_settings(data: dict[str, Any]) -> None:
    if not isinstance(data, dict):
        raise ValueError("settings payload must be a JSON object")
    if SETTINGS_PATH.exists():
        shutil.copy2(SETTINGS_PATH, SETTINGS_PATH.with_suffix(".json.bak"))
    temporary = SETTINGS_PATH.with_suffix(".json.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, allow_nan=False)
        os.replace(temporary, SETTINGS_PATH)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
