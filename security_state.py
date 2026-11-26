"""Security state machine; interaction is denied outside ACTIVE."""

from __future__ import annotations

from enum import Enum


class SecurityState(str, Enum):
    LOCKED = "LOCKED"
    CAMERA_READY = "CAMERA_READY"
    PRESENCE_DETECTED = "PRESENCE_DETECTED"
    FACE_VERIFYING = "FACE_VERIFYING"
    LIVENESS_CHECK = "LIVENESS_CHECK"
    FACE_AUTHENTICATED = "FACE_AUTHENTICATED"
    KEY_CHALLENGE = "KEY_CHALLENGE"
    ACCESS_GRANTED = "ACCESS_GRANTED"
    ACTIVE = "ACTIVE"
    AUTH_FAILED = "AUTH_FAILED"
    KEY_FAILED = "KEY_FAILED"
    LOCKOUT = "LOCKOUT"
    CAMERA_ERROR = "CAMERA_ERROR"
    LIVENESS_FAILED = "LIVENESS_FAILED"
    EMERGENCY_LOCK = "EMERGENCY_LOCK"


class SecurityStateMachine:
    def __init__(self) -> None:
        self.state = SecurityState.LOCKED

    @property
    def unlocked(self) -> bool:
        return self.state in (SecurityState.ACCESS_GRANTED, SecurityState.ACTIVE)

    def camera_ready(self) -> None:
        if self.state == SecurityState.LOCKED:
            self.state = SecurityState.CAMERA_READY

    def presence(self) -> None:
        if self.state in (SecurityState.CAMERA_READY, SecurityState.AUTH_FAILED):
            self.state = SecurityState.PRESENCE_DETECTED

    def begin_face_verification(self) -> None:
        if self.state == SecurityState.PRESENCE_DETECTED:
            self.state = SecurityState.FACE_VERIFYING

    def face_verified(self, success: bool) -> None:
        self.state = SecurityState.FACE_AUTHENTICATED if success else SecurityState.AUTH_FAILED

    def begin_liveness(self) -> None:
        if self.state == SecurityState.FACE_AUTHENTICATED:
            self.state = SecurityState.LIVENESS_CHECK

    def liveness_verified(self, success: bool) -> None:
        self.state = SecurityState.FACE_AUTHENTICATED if success else SecurityState.LIVENESS_FAILED

    def request_key(self) -> None:
        if self.state == SecurityState.FACE_AUTHENTICATED:
            self.state = SecurityState.KEY_CHALLENGE

    def key_verified(self, success: bool) -> None:
        self.state = SecurityState.ACCESS_GRANTED if success else SecurityState.KEY_FAILED

    def activate(self) -> None:
        if self.state == SecurityState.ACCESS_GRANTED:
            self.state = SecurityState.ACTIVE

    def lock(self) -> None:
        self.state = SecurityState.LOCKED

    def emergency_lock(self) -> None:
        self.state = SecurityState.EMERGENCY_LOCK
