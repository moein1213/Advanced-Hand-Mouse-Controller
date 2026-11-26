"""Stable two-hand pinch distance to zoom intent conversion."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TwoHandZoom:
    threshold: float = 0.012
    cooldown: float = 0.08
    previous_distance: float | None = None
    last_action_at: float = -1.0

    def reset(self) -> None:
        self.previous_distance = None
        self.last_action_at = -1.0

    def update(self, distance: float | None, now: float) -> str | None:
        if distance is None:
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
