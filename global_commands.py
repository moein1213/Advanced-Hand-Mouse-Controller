"""Small local command channel from the global listener to hand.py."""

from __future__ import annotations

import os
import time
from pathlib import Path


COMMAND_PATH = Path(__file__).with_name(".hand_command")


def send_command(command: str) -> None:
    sanitized = " ".join(command.split())
    if not sanitized:
        return
    temporary = COMMAND_PATH.with_suffix(".tmp")
    for attempt in range(3):
        try:
            temporary.write_text(sanitized, encoding="ascii")
            os.replace(temporary, COMMAND_PATH)
            return
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(0.005)


def read_command() -> str | None:
    for attempt in range(3):
        try:
            command = COMMAND_PATH.read_text(encoding="ascii").strip()
            COMMAND_PATH.unlink(missing_ok=True)
            return command or None
        except PermissionError:
            time.sleep(0.005)
        except (FileNotFoundError, OSError, UnicodeError):
            return None
    return None


def clear_command() -> None:
    for path in (COMMAND_PATH, COMMAND_PATH.with_suffix(".tmp")):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
