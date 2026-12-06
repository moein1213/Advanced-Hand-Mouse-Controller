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
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._loggers: list[SecurityLogger] = []

    def tearDown(self) -> None:
        for logger in self._loggers:
            logger.close()
        self._tmpdir.cleanup()

    def _new_logger(self, name: str = "security.log") -> SecurityLogger:
        logger = SecurityLogger(Path(self._tmpdir.name) / name)
        self._loggers.append(logger)
        return logger

    def make_manager(self, key_hash: str) -> SecurityManager:
        return SecurityManager(
            AuthenticationManager(AcceptFace(), AcceptLiveness()),
            KeyManager(key_hash=key_hash, max_attempts=3, lockout_seconds=30),
            SecurityStateMachine(),
            self._new_logger(),
            session_seconds=10,
        )

    def test_default_authentication_fails_closed(self) -> None:
        manager = SecurityManager(
            AuthenticationManager(),
            KeyManager(),
            SecurityStateMachine(),
            self._new_logger("fail_closed.log"),
        )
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
        for _ in range(3):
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

    def test_security_logger_sanitizes_log_injection_and_isolates_paths(self) -> None:
        first = self._new_logger("first.log")
        second = self._new_logger("second.log")
        first.event("KEY_ATTEMPT", "failed", reason="bad\nFAKE_EVENT=injected\r\n")
        second.event("CAMERA_READY", "success")
        first_lines = first.path.read_text(encoding="utf-8").splitlines()
        second_lines = second.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(first_lines), 1)
        self.assertIn("bad FAKE_EVENT=injected", first_lines[0])
        self.assertEqual(len(second_lines), 1)
        self.assertIn("CAMERA_READY", second_lines[0])


if __name__ == "__main__":
    unittest.main()
