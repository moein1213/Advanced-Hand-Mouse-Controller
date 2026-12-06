"""Named runtime profiles for common mouse-control tasks."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class Profile:
    base_mouse_gain: float
    smoothing_alpha: float
    acceleration_scale: float
    enabled: bool = True


DEFAULT_PROFILES: dict[str, Profile] = {
    "DEFAULT": Profile(1.5, 0.25, 1.0),
    "BROWSING": Profile(1.8, 0.30, 1.15),
    "CODING": Profile(1.2, 0.18, 0.9),
    "GRAPHICS": Profile(0.9, 0.12, 0.75),
    "PRECISION": Profile(0.7, 0.08, 0.55),
    "GAMING": Profile(0.0, 0.25, 0.0, False),
}


def _bounded_float(
    value: Any,
    default: float,
    minimum: float,
    maximum: float | None = None,
    allow_min: bool = True,
) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(numeric):
        return default
    if numeric < minimum or (not allow_min and numeric == minimum):
        return default
    if maximum is not None and numeric > maximum:
        return maximum
    return numeric


def profiles_to_dict(profiles: dict[str, Profile]) -> dict[str, dict[str, Any]]:
    return {name: asdict(profile) for name, profile in profiles.items()}


def profiles_from_dict(data: Any) -> dict[str, Profile]:
    profiles = dict(DEFAULT_PROFILES)
    if not isinstance(data, dict):
        return profiles
    for name, values in data.items():
        if name in profiles and isinstance(values, dict):
            fallback = profiles[name]
            profiles[name] = Profile(
                _bounded_float(values.get("base_mouse_gain"), fallback.base_mouse_gain, 0.0),
                _bounded_float(values.get("smoothing_alpha"), fallback.smoothing_alpha, 0.0, 1.0, allow_min=False),
                _bounded_float(values.get("acceleration_scale"), fallback.acceleration_scale, 0.0),
                bool(values.get("enabled", fallback.enabled)),
            )
    return profiles
