"""Explicit application modes and permitted input ownership."""

from __future__ import annotations

from enum import Enum


class Mode(str, Enum):
    NORMAL = "NORMAL"
    PAINTING = "PAINTING"
    CAMERA = "CAMERA"
    TWO_HAND = "TWO_HAND"
    PRECISION = "PRECISION"
    CALIBRATION = "CALIBRATION"
    PAUSED = "PAUSED"
    EMERGENCY_STOP = "EMERGENCY_STOP"


class ModeManager:
    def __init__(self) -> None:
        self.mode = Mode.NORMAL

    def set_mode(self, mode: Mode) -> Mode:
        self.mode = mode
        return self.mode

    def can_use(self, hand: str, subsystem: str) -> bool:
        if self.mode in (Mode.PAUSED, Mode.EMERGENCY_STOP):
            return False
        if self.mode == Mode.PAINTING:
            return hand == "right" and subsystem == "painting"
        if self.mode == Mode.CAMERA:
            return hand == "left" and subsystem == "camera"
        if self.mode == Mode.TWO_HAND:
            return subsystem == "zoom"
        if subsystem == "camera":
            return hand == "left"
        if subsystem == "painting":
            return hand == "right"
        return True
