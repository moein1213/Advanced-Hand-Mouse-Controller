"""Hardware-independent left-hand camera command adapter."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CameraCommand:
    forward: float = 0.0
    strafe: float = 0.0
    vertical: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0


class CameraController:
    """Produces camera intents; a VR/MR runtime can consume CameraCommand."""

    def __init__(self, speed: float = 1.0, rotation_speed: float = 1.0) -> None:
        self.speed = speed
        self.rotation_speed = rotation_speed

    def from_left_hand(self, axis_x: float, axis_y: float, rotate_x: float = 0.0, rotate_y: float = 0.0) -> CameraCommand:
        return CameraCommand(
            forward=-axis_y * self.speed,
            strafe=axis_x * self.speed,
            yaw=rotate_x * self.rotation_speed,
            pitch=rotate_y * self.rotation_speed,
        )
