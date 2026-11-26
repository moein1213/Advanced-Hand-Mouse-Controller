"""Sanitized security event logging."""

from __future__ import annotations

import logging
from pathlib import Path


class SecurityLogger:
    def __init__(self, path: Path | None = None) -> None:
        self.logger = logging.getLogger("hand_security")
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            handler = logging.FileHandler(path or Path(__file__).with_name("security.log"), encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s event=%(message)s"))
            self.logger.addHandler(handler)

    def event(self, name: str, result: str = "", reason: str = "", confidence: float | None = None) -> None:
        parts = [name, f"result={result}" if result else "", f"reason={reason}" if reason else ""]
        if confidence is not None:
            parts.append(f"confidence={confidence:.3f}")
        self.logger.info(" ".join(part for part in parts if part))
