"""Transactional in-memory settings snapshots with JSON persistence."""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

from settings import MIN_CALIBRATION_SPAN, load_settings, save_settings


def _require_finite(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite")
    return numeric


def _validate_painting(painting: Any) -> None:
    if painting is None:
        return
    if not isinstance(painting, dict):
        raise ValueError("painting settings must be a dictionary")
    if "brush_size" in painting and _require_finite(painting["brush_size"], "brush_size") <= 0:
        raise ValueError("brush_size must be positive")
    if "opacity" in painting:
        opacity = _require_finite(painting["opacity"], "opacity")
        if not 0.0 <= opacity <= 1.0:
            raise ValueError("opacity must be between 0 and 1")


def _validate_calibration(calibration: Any) -> None:
    if calibration is None:
        return
    if not isinstance(calibration, dict):
        raise ValueError("calibration must be a dictionary")
    bounds = {
        key: _require_finite(calibration.get(key), key)
        for key in ("active_left", "active_right", "active_top", "active_bottom")
    }
    if any(not 0.0 <= val <= 1.0 for val in bounds.values()):
        raise ValueError("calibration bounds must be between 0 and 1")
    if bounds["active_right"] - bounds["active_left"] < MIN_CALIBRATION_SPAN:
        raise ValueError("calibration width is too small")
    if bounds["active_bottom"] - bounds["active_top"] < MIN_CALIBRATION_SPAN:
        raise ValueError("calibration height is too small")


def _validate_flags(values: dict[str, Any]) -> None:
    for key in ("invert_cursor_x", "invert_cursor_y", "edge_warping"):
        if key in values and not isinstance(values[key], bool):
            raise ValueError(f"{key} must be a boolean")
    if "language" in values and (not isinstance(values["language"], str) or not values["language"].strip()):
        raise ValueError("language must be a non-empty string")


class SettingsManager:
    def __init__(self, initial: dict[str, Any] | None = None) -> None:
        loaded = deepcopy(initial if initial is not None else load_settings())
        self._validate(loaded)
        self.values = loaded
        self._snapshot: dict[str, Any] | None = None

    def snapshot(self) -> dict[str, Any]:
        self._snapshot = deepcopy(self.values)
        return deepcopy(self._snapshot)

    def restore(self) -> dict[str, Any]:
        if self._snapshot is None:
            raise RuntimeError("no settings snapshot exists")
        self.values = deepcopy(self._snapshot)
        return deepcopy(self.values)

    def update(self, values: dict[str, Any]) -> None:
        if not isinstance(values, dict):
            raise ValueError("update payload must be a dictionary")
        candidate = deepcopy(self.values)
        candidate.update(values)
        self._validate(candidate)
        self.values = candidate

    def save(self) -> None:
        save_settings(self.values)

    @staticmethod
    def _validate(values: dict[str, Any]) -> None:
        if not isinstance(values, dict):
            raise ValueError("settings must be a dictionary")
        if "cursor_speed" in values and _require_finite(values["cursor_speed"], "cursor_speed") <= 0:
            raise ValueError("cursor_speed must be positive")
        if "stabilizer_strength" in values:
            strength = _require_finite(values["stabilizer_strength"], "stabilizer_strength")
            if not 0 <= strength <= 100:
                raise ValueError("stabilizer_strength must be between 0 and 100")
        _validate_painting(values.get("painting"))
        _validate_calibration(values.get("calibration"))
        _validate_flags(values)
