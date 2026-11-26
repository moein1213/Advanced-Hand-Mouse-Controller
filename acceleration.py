"""Velocity-based mouse acceleration."""

from __future__ import annotations

import math


def calculate_velocity(
    previous: tuple[float, float] | None,
    current: tuple[float, float],
    delta_time: float,
) -> float:
    if previous is None or delta_time <= 0:
        return 0.0
    return math.hypot(current[0] - previous[0], current[1] - previous[1]) / delta_time


def calculate_acceleration(
    velocity: float,
    slow_threshold: float,
    fast_threshold: float,
    slow_acceleration: float,
    normal_acceleration: float,
    fast_acceleration: float,
) -> float:
    """Return a smooth, deterministic acceleration multiplier."""
    if fast_threshold <= slow_threshold:
        raise ValueError("fast_threshold must be greater than slow_threshold")
    velocity = max(0.0, velocity)
    if velocity <= slow_threshold:
        return slow_acceleration
    if velocity >= fast_threshold:
        return fast_acceleration
    ratio = (velocity - slow_threshold) / (fast_threshold - slow_threshold)
    smooth_ratio = ratio * ratio * (3.0 - 2.0 * ratio)
    if ratio < 0.5:
        local_ratio = smooth_ratio * 2.0
        return slow_acceleration + (normal_acceleration - slow_acceleration) * local_ratio
    local_ratio = (smooth_ratio - 0.5) * 2.0
    return normal_acceleration + (fast_acceleration - normal_acceleration) * local_ratio


def movement_gain(velocity: float, settings: object) -> float:
    return settings.base_mouse_gain * calculate_acceleration(
        velocity,
        settings.slow_threshold,
        settings.fast_threshold,
        settings.slow_acceleration,
        settings.normal_acceleration,
        settings.fast_acceleration,
    )
