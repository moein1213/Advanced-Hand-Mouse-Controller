"""Scale-normalized features for static and temporal hand gestures."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any



def _distance(first: Any, second: Any) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)



def normalized_landmarks(landmarks: Sequence[Any]) -> tuple[float, ...]:
    """Center landmarks on the wrist and normalize by hand size."""
    wrist = landmarks[0]
    scale = max(_distance(wrist, landmarks[9]), 1e-6)
    values: list[float] = []
    for landmark in landmarks:
        values.extend(((landmark.x - wrist.x) / scale, (landmark.y - wrist.y) / scale, landmark.z / scale))
    return tuple(values)


def hand_shape(
    landmarks: Sequence[Any],
    pinch_start_threshold: float = 0.42,
) -> dict[str, bool | float]:
    wrist = landmarks[0]
    thumb_tip, index_tip = landmarks[4], landmarks[8]
    middle_tip, ring_tip, pinky_tip = landmarks[12], landmarks[16], landmarks[20]
    pinch_distance = _distance(thumb_tip, index_tip) / max(_distance(wrist, landmarks[9]), 1e-6)
    extended = {
        "index": _distance(wrist, index_tip) > _distance(wrist, landmarks[6]) * 1.12,
        "middle": _distance(wrist, middle_tip) > _distance(wrist, landmarks[10]) * 1.12,
        "ring": _distance(wrist, ring_tip) > _distance(wrist, landmarks[14]) * 1.12,
        "pinky": _distance(wrist, pinky_tip) > _distance(wrist, landmarks[18]) * 1.12,
    }
    return {
        "pinch": pinch_distance < pinch_start_threshold,
        "pinch_distance": pinch_distance,
        "open_palm": all(extended.values()),
        "fist": not any(extended.values()),
        "point": extended["index"] and not any(extended[name] for name in ("middle", "ring", "pinky")),
    }


def swipe_direction(history: Sequence[tuple[float, float]], minimum_distance: float = 0.20) -> str | None:
    if len(history) < 4:
        return None
    start_x, start_y = history[0]
    end_x, end_y = history[-1]
    delta_x, delta_y = end_x - start_x, end_y - start_y
    if max(abs(delta_x), abs(delta_y)) < minimum_distance:
        return None
    if abs(delta_x) >= abs(delta_y):
        return "SWIPE_RIGHT" if delta_x > 0 else "SWIPE_LEFT"
    return "SWIPE_DOWN" if delta_y > 0 else "SWIPE_UP"
