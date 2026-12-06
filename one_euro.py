"""Low-latency One Euro filtering for normalized cursor coordinates."""

from __future__ import annotations

import math


class OneEuroFilter:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.04, derivative_cutoff: float = 1.0) -> None:
        if (
            not (math.isfinite(min_cutoff) and math.isfinite(beta) and math.isfinite(derivative_cutoff))
            or min_cutoff <= 0
            or beta < 0
            or derivative_cutoff <= 0
        ):
            raise ValueError("invalid One Euro filter parameters")
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.derivative_cutoff = derivative_cutoff
        self._value: float | None = None
        self._derivative = 0.0
        self._time: float | None = None

    @staticmethod
    def _alpha(cutoff: float, delta_time: float) -> float:
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / max(delta_time, 1e-6))

    @staticmethod
    def _filter(previous: float, current: float, alpha: float) -> float:
        return alpha * current + (1.0 - alpha) * previous

    def reset(self) -> None:
        self._value = None
        self._derivative = 0.0
        self._time = None

    def update(self, value: float, now: float) -> float:
        if not (math.isfinite(value) and math.isfinite(now)):
            raise ValueError("filter input and timestamp must be finite")
        if self._value is None or self._time is None:
            self._value = value
            self._time = now
            return value
        delta_time = max(now - self._time, 1e-3)
        raw_derivative = (value - self._value) / delta_time
        derivative_alpha = self._alpha(self.derivative_cutoff, delta_time)
        self._derivative = self._filter(self._derivative, raw_derivative, derivative_alpha)
        cutoff = self.min_cutoff + self.beta * abs(self._derivative)
        value_alpha = self._alpha(cutoff, delta_time)
        self._value = self._filter(self._value, value, value_alpha)
        self._time = now
        return self._value


class OneEuroPointFilter:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.04, derivative_cutoff: float = 1.0) -> None:
        self.x = OneEuroFilter(min_cutoff, beta, derivative_cutoff)
        self.y = OneEuroFilter(min_cutoff, beta, derivative_cutoff)

    def reset(self) -> None:
        self.x.reset()
        self.y.reset()

    def update(self, point: tuple[float, float], now: float) -> tuple[float, float]:
        return self.x.update(point[0], now), self.y.update(point[1], now)
