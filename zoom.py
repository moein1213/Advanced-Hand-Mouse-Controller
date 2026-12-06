"""Stable two-hand pinch distance to zoom intent conversion."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class TwoHandZoom:
    threshold: float = 0.012
    cooldown: float = 0.08
    previous_distance: float | None = None
    last_action_at: float = -1.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.threshold) or self.threshold <= 0:
            raise ValueError("threshold must be positive and finite")
        if not math.isfinite(self.cooldown) or self.cooldown < 0:
            raise ValueError("cooldown must be non-negative and finite")

    def reset(self) -> None:
        self.previous_distance = None
        self.last_action_at = -1.0

    def update(self, distance: float | None, now: float) -> str | None:
        if distance is None or not math.isfinite(distance):
            self.reset()
            return None
        if self.previous_distance is None:
            self.previous_distance = distance
            return None
        delta = distance - self.previous_distance
        self.previous_distance = distance
        if now - self.last_action_at < self.cooldown or abs(delta) < self.threshold:
            return None
        self.last_action_at = now
        return "ZOOM_IN" if delta > 0 else "ZOOM_OUT"
