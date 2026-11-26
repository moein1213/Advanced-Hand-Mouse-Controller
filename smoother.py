"""Low-latency smoothing for screen coordinates."""

from __future__ import annotations

import math


class ExponentialSmoother:
    """Apply exponential smoothing and ignore tiny coordinate changes."""

    def __init__(self, alpha: float, dead_zone_pixels: float) -> None:
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be between 0 and 1")
        self.alpha = alpha
        self.dead_zone_pixels = max(0.0, dead_zone_pixels)
        self._position: tuple[float, float] | None = None
        self._delta: tuple[float, float] = (0.0, 0.0)

    def reset(self) -> None:
        self._position = None
        self._delta = (0.0, 0.0)

    def update(self, x: float, y: float) -> tuple[int, int]:
        if self._position is None:
            self._position = (x, y)
        else:
            previous_x, previous_y = self._position
            if math.hypot(x - previous_x, y - previous_y) >= self.dead_zone_pixels:
                self._position = (
                    previous_x + (x - previous_x) * self.alpha,
                    previous_y + (y - previous_y) * self.alpha,
                )
        return round(self._position[0]), round(self._position[1])

    def update_delta(self, x: float, y: float) -> tuple[int, int]:
        """Smooth a per-frame movement delta without replaying stale movement."""
        if math.hypot(x, y) < self.dead_zone_pixels:
            self._delta = (0.0, 0.0)
        else:
            previous_x, previous_y = self._delta
            self._delta = (
                previous_x + (x - previous_x) * self.alpha,
                previous_y + (y - previous_y) * self.alpha,
            )
        return round(self._delta[0]), round(self._delta[1])
