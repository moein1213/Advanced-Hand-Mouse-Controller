"""Named runtime profiles for common mouse-control tasks."""

from __future__ import annotations

from dataclasses import dataclass, asdict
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


def profiles_to_dict(profiles: dict[str, Profile]) -> dict[str, dict[str, Any]]:
    return {name: asdict(profile) for name, profile in profiles.items()}


def profiles_from_dict(data: dict[str, Any]) -> dict[str, Profile]:
    profiles = dict(DEFAULT_PROFILES)
    for name, values in data.items():
        if name in profiles and isinstance(values, dict):
            profiles[name] = Profile(
                float(values.get("base_mouse_gain", profiles[name].base_mouse_gain)),
                float(values.get("smoothing_alpha", profiles[name].smoothing_alpha)),
                float(values.get("acceleration_scale", profiles[name].acceleration_scale)),
                bool(values.get("enabled", profiles[name].enabled)),
            )
    return profiles
