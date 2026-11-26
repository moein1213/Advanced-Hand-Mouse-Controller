from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from auth_module import AuthenticationManager
from key_manager import KeyManager
from security_logger import SecurityLogger
from security_manager import SecurityManager
from security_state import SecurityState, SecurityStateMachine


class AcceptFace:
    def verify(self, features):
        return True


class AcceptLiveness:
    def verify(self, features):
        return True


class SecurityTests(unittest.TestCase):
    def make_manager(self, key_hash: str) -> SecurityManager:
        logger = SecurityLogger(Path(tempfile.mktemp()))
        return SecurityManager(
            AuthenticationManager(AcceptFace(), AcceptLiveness()),
            KeyManager(key_hash=key_hash, max_attempts=3, lockout_seconds=30),
            SecurityStateMachine(),
            logger,
            session_seconds=10,
        )

    def test_default_authentication_fails_closed(self) -> None:
        manager = SecurityManager(AuthenticationManager(), KeyManager(), SecurityStateMachine(), SecurityLogger(Path(tempfile.mktemp())))
        manager.start_camera()
        self.assertFalse(manager.authenticate((1.0,), ((1.0,),), "anything"))
        self.assertFalse(manager.unlocked)

    def test_face_liveness_and_key_are_all_required(self) -> None:
        key_hash = KeyManager.hash_key("secret", "salt")
        manager = self.make_manager(key_hash)
        manager.start_camera()
        self.assertFalse(manager.authenticate((1.0,), ((1.0,),), "wrong"))
        self.assertTrue(manager.authenticate((1.0,), ((1.0,),), "secret"))
        self.assertTrue(manager.unlocked)
        self.assertEqual(manager.state_machine.state, SecurityState.ACTIVE)

    def test_three_failed_keys_lock_out(self) -> None:
        key_hash = KeyManager.hash_key("secret", "salt")
        manager = self.make_manager(key_hash)
        manager.start_camera()
        for index in range(3):
            self.assertFalse(manager.authenticate((1.0,), ((1.0,),), "wrong"))
        self.assertEqual(manager.state_machine.state, SecurityState.LOCKOUT)

    def test_emergency_lock_invalidates_session(self) -> None:
        key_hash = KeyManager.hash_key("secret", "salt")
        manager = self.make_manager(key_hash)
        manager.start_camera()
        self.assertTrue(manager.authenticate((1.0,), ((1.0,),), "secret"))
        manager.emergency_lock()
        self.assertFalse(manager.unlocked)
        self.assertEqual(manager.state_machine.state, SecurityState.EMERGENCY_LOCK)


if __name__ == "__main__":
    unittest.main()
