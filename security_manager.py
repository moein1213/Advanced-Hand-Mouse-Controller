"""Fail-closed coordinator for face, liveness, key, session, and lockout."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Sequence

from auth_module import AuthenticationManager
from key_manager import KeyManager
from security_logger import SecurityLogger
from security_state import SecurityState, SecurityStateMachine


@dataclass
class SecurityManager:
    auth: AuthenticationManager
    key: KeyManager
    state_machine: SecurityStateMachine
    logger: SecurityLogger
    session_seconds: float = 300.0
    session_expires_at: float = 0.0

    @property
    def unlocked(self) -> bool:
        return self.state_machine.unlocked and time.monotonic() < self.session_expires_at

    def start_camera(self) -> None:
        self.state_machine.camera_ready()
        self.logger.event("CAMERA_READY", "success")

    def authenticate(self, face_features: Sequence[float], liveness_features: Sequence[Sequence[float]], key_candidate: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        if self.key.is_locked_out(current):
            self.state_machine.state = SecurityState.LOCKOUT
            self.logger.event("LOCKOUT", "denied")
            return False
        self.state_machine.presence()
        self.state_machine.begin_face_verification()
        if not self.auth.verify_face(face_features):
            self.state_machine.face_verified(False)
            self.logger.event("FACE_VERIFICATION", "failed")
            return False
        self.state_machine.face_verified(True)
        self.state_machine.begin_liveness()
        if not self.auth.verify_liveness(liveness_features):
            self.state_machine.liveness_verified(False)
            self.logger.event("LIVENESS", "failed")
            return False
        self.state_machine.liveness_verified(True)
        self.state_machine.request_key()
        if not self.key.verify(key_candidate, current):
            self.state_machine.key_verified(False)
            self.logger.event("KEY_ATTEMPT", "failed")
            if self.key.is_locked_out(current):
                self.state_machine.state = SecurityState.LOCKOUT
                self.logger.event("LOCKOUT", "denied")
            return False
        self.state_machine.key_verified(True)
        self.state_machine.activate()
        self.session_expires_at = current + self.session_seconds
        self.logger.event("ACCESS_GRANTED", "success")
        return True

    def lock(self, reason: str = "") -> None:
        self.auth.reset()
        self.session_expires_at = 0.0
        self.state_machine.lock()
        self.logger.event("LOCKED", "success", reason)

    def emergency_lock(self) -> None:
        self.auth.reset()
        self.session_expires_at = 0.0
        self.state_machine.emergency_lock()
        self.logger.event("EMERGENCY_LOCK", "success")
