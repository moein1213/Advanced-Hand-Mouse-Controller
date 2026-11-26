"""Hash-based security-key verification with lockout and no secret logging."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time


class KeyManager:
    def __init__(self, key_hash: str | None = None, max_attempts: int = 3, lockout_seconds: float = 30.0) -> None:
        self.key_hash = key_hash or os.environ.get("HAND_MOUSE_KEY_HASH", "")
        self.max_attempts = max_attempts
        self.lockout_seconds = lockout_seconds
        self.failed_attempts = 0
        self.locked_until = 0.0
        self.challenge = secrets.token_hex(8)

    @staticmethod
    def hash_key(key: str, salt: str) -> str:
        digest = hashlib.scrypt(key.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1).hex()
        return f"{salt}${digest}"

    def verify(self, candidate: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        if current < self.locked_until or not self.key_hash:
            return False
        try:
            salt, expected = self.key_hash.split("$", 1)
        except ValueError:
            salt, expected = "", ""
        candidate_hash = hashlib.scrypt(candidate.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1).hex() if salt else ""
        valid = bool(expected) and hmac.compare_digest(candidate_hash, expected)
        if valid:
            self.failed_attempts = 0
            return True
        self.failed_attempts += 1
        if self.failed_attempts >= self.max_attempts:
            self.locked_until = current + self.lockout_seconds
            self.failed_attempts = 0
        return False

    def is_locked_out(self, now: float | None = None) -> bool:
        return (time.monotonic() if now is None else now) < self.locked_until

    @property
    def locked_out(self) -> bool:
        return self.is_locked_out()
