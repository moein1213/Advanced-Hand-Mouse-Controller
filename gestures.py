"""Click and drag state machine for hand gestures."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from hand_features import swipe_direction
import config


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
    stable_gesture: str | None = None
    gesture_frames: int = 0
    pinch_active: bool = False

    def reset(self) -> None:
        self.gesture = None
        self.started_at = 0.0
        self.start_position = None
        self.dragging = False
        self.armed = True
        self.position_history = None
        self.stable_gesture = None
        self.gesture_frames = 0
        self.pinch_active = False

    @property
    def active(self) -> bool:
        return self.pinch_active or self.gesture in ("left", "right") or self.stable_gesture is not None

    def update_swipe(self, position: tuple[float, float], now: float) -> str | None:
        if self.position_history is None:
            self.position_history = []
        self.position_history.append(position)
        self.position_history = self.position_history[-12:]
        if self.last_swipe_at >= 0 and now - self.last_swipe_at < 0.6:
            return None
        direction = swipe_direction(self.position_history)
        if direction is not None:
            self.last_swipe_at = now
            self.position_history = [position]
        return direction

    def update(self, state: dict[str, bool], position: tuple[float, float] | None, now: float) -> str | None:
        previous_gesture = self.gesture
        pinch_distance = float(state.get("pinch_distance", 1.0))
        if self.pinch_active:
            pinch = pinch_distance < config.PINCH_RELEASE_THRESHOLD
        else:
            pinch = pinch_distance < config.PINCH_START_THRESHOLD
        if pinch:
            self.pinch_active = True
        elif self.pinch_active:
            self.pinch_active = False
        gesture = "right" if state.get("right_click") else ("left" if pinch else None)
        if gesture == self.stable_gesture:
            self.gesture_frames += 1
        else:
            self.stable_gesture = gesture
            self.gesture_frames = 1
        if gesture is not None and self.gesture_frames < 3:
            return "GESTURE_STABILIZING"
        if gesture is None or position is None:
            if previous_gesture == "right" and not self.dragging and now - self.started_at >= config.RIGHT_CLICK_CONFIRMATION_TIME:
                action = "RIGHT_CLICK"
            elif previous_gesture == "left" and not self.dragging and now - self.started_at >= config.PINCH_CONFIRMATION_TIME:
                action = "DOUBLE_LEFT_CLICK" if self.last_click_at >= 0 and now - self.last_click_at <= 0.30 else "LEFT_CLICK"
                self.last_click_at = -1.0 if action == "DOUBLE_LEFT_CLICK" else now
            else:
                action = "RELEASE_DRAG" if self.dragging else None
            self.reset()
            return action
        if not self.armed or now < self.cooldown_until:
            return "COOLDOWN"
        if self.gesture != gesture:
            self.gesture = gesture
            self.started_at = now
            self.start_position = position
            return f"{gesture.upper()}_GESTURE_DETECTED"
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
