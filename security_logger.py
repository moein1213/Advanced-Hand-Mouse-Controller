"""Sanitized security event logging."""

from __future__ import annotations

import logging
from pathlib import Path


def _sanitize_field(value: str) -> str:
    """Prevent log injection by stripping newlines and ASCII control characters."""
    cleaned = "".join(" " if ord(ch) < 32 or ord(ch) == 127 else ch for ch in str(value))
    return " ".join(cleaned.split())


class SecurityLogger:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or Path(__file__).with_name("security.log")
        self.logger = logging.getLogger(f"hand_security.{id(self)}")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        for existing in list(self.logger.handlers):
            self.logger.removeHandler(existing)
            existing.close()
        self._handler = logging.FileHandler(self.path, encoding="utf-8")
        self._handler.setFormatter(logging.Formatter("%(asctime)s event=%(message)s"))
        self.logger.addHandler(self._handler)

    def event(self, name: str, result: str = "", reason: str = "", confidence: float | None = None) -> None:
        safe_name = _sanitize_field(name)
        safe_result = _sanitize_field(result)
        safe_reason = _sanitize_field(reason)
        parts = [
            safe_name,
            f"result={safe_result}" if safe_result else "",
            f"reason={safe_reason}" if safe_reason else "",
        ]
        if confidence is not None:
            parts.append(f"confidence={confidence:.3f}")
        self.logger.info(" ".join(part for part in parts if part))

    def close(self) -> None:
        if self._handler is not None:
            self.logger.removeHandler(self._handler)
            self._handler.close()
            self._handler = None
