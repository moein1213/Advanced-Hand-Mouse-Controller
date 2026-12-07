"""Click and drag state machine for hand gestures."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

import config
from hand_features import swipe_direction


@dataclass
class GestureEngine:
    gesture: str | None = None
    started_at: float = 0.0
    start_position: tuple[float, float] | None = None
    dragging: bool = False
    cooldown_until: float = 0.0
    armed: bool = True
    last_click_at: float = -1.0
    position_history: list[tuple[float, float]] | None = None
    last_swipe_at: float = -1.0
    last_swipe_sample_at: float = -1.0
    stable_gesture: str | None = None
    gesture_frames: int = 0
    pinch_active: bool = False

    def reset_swipe(self) -> None:
        self.position_history = None
        self.last_swipe_sample_at = -1.0

    def reset(self) -> None:
        self.gesture = None
        self.started_at = 0.0
        self.start_position = None
        self.dragging = False
        self.armed = True
        self.reset_swipe()
        self.stable_gesture = None
        self.gesture_frames = 0
        self.pinch_active = False

    @property
    def active(self) -> bool:
        return self.pinch_active or self.gesture in ("left", "right") or self.stable_gesture is not None

    def update_swipe(self, position: tuple[float, float], now: float) -> str | None:
        if self.position_history is None or (
            self.last_swipe_sample_at >= 0 and now - self.last_swipe_sample_at > 0.75
        ):
            self.position_history = []
        self.last_swipe_sample_at = now
        self.position_history.append(position)
        self.position_history = self.position_history[-12:]
        if self.last_swipe_at >= 0 and now - self.last_swipe_at < 0.6:
            return None
        direction = swipe_direction(self.position_history)
        if direction is not None:
            self.last_swipe_at = now
            self.position_history = [position]
        return direction

    def _update_pinch_hysteresis(self, pinch_distance: float) -> bool:
        threshold = config.PINCH_RELEASE_THRESHOLD if self.pinch_active else config.PINCH_START_THRESHOLD
        self.pinch_active = pinch_distance < threshold
        return self.pinch_active

    def _is_stabilizing(self, gesture: str | None) -> bool:
        if gesture == self.stable_gesture:
            self.gesture_frames += 1
        else:
            self.stable_gesture = gesture
            self.gesture_frames = 1
        return gesture is not None and self.gesture_frames < 3

    def _release_action(self, previous_gesture: str | None, now: float) -> str | None:
        if self.dragging:
            self.cooldown_until = now + config.CLICK_COOLDOWN
            return "RELEASE_DRAG"
        elapsed = now - self.started_at
        if previous_gesture == "right" and elapsed >= config.RIGHT_CLICK_CONFIRMATION_TIME:
            self.cooldown_until = now + config.RIGHT_CLICK_COOLDOWN
            return "RIGHT_CLICK"
        if previous_gesture == "left" and elapsed >= config.PINCH_CONFIRMATION_TIME:
            is_double = self.last_click_at >= 0 and now - self.last_click_at <= 0.30
            self.last_click_at = -1.0 if is_double else now
            self.cooldown_until = now + (config.CLICK_COOLDOWN if is_double else min(0.05, config.CLICK_COOLDOWN))
            return "DOUBLE_LEFT_CLICK" if is_double else "LEFT_CLICK"
        return None

    def _hold_action(self, gesture: str, position: tuple[float, float], now: float) -> str:
        moved = hypot(position[0] - self.start_position[0], position[1] - self.start_position[1]) if self.start_position else 0.0
        if gesture == "left" and not self.dragging and now - self.started_at >= config.DRAG_HOLD_TIME and moved >= 0.025:
            self.dragging = True
            return "START_DRAG"
        if self.dragging:
            return "DRAGGING"
        if gesture == "left":
            return "LEFT_PINCH_HOLD"
        if now - self.started_at < config.RIGHT_CLICK_CONFIRMATION_TIME:
            return "RIGHT_GESTURE_CONFIRMING"
        return "RIGHT_GESTURE_HOLD"

    def update(self, state: dict[str, bool], position: tuple[float, float] | None, now: float) -> str | None:
        previous_gesture = self.gesture
        pinch = self._update_pinch_hysteresis(float(state.get("pinch_distance", 1.0)))
        gesture = "right" if state.get("right_click") else ("left" if pinch else None)
        if self._is_stabilizing(gesture):
            return "GESTURE_STABILIZING"
        if gesture is None or position is None:
            action = self._release_action(previous_gesture, now)
            self.reset()
            return action
        if not self.armed or now < self.cooldown_until:
            return "COOLDOWN"
        if self.gesture != gesture:
            self.gesture = gesture
            self.started_at = now
            self.start_position = position
            return f"{gesture.upper()}_GESTURE_DETECTED"
        return self._hold_action(gesture, position, now)
