"""Small local command channel from the global listener to hand.py."""

from __future__ import annotations

import os
from pathlib import Path


COMMAND_PATH = Path(__file__).with_name(".hand_command")


def send_command(command: str) -> None:
    sanitized = " ".join(command.split())
    if not sanitized:
        return
    temporary = COMMAND_PATH.with_suffix(".tmp")
    temporary.write_text(sanitized, encoding="ascii")
    os.replace(temporary, COMMAND_PATH)


def read_command() -> str | None:
    try:
        command = COMMAND_PATH.read_text(encoding="ascii").strip()
        COMMAND_PATH.unlink(missing_ok=True)
        return command or None
    except (FileNotFoundError, OSError, UnicodeError):
        return None


def clear_command() -> None:
    for path in (COMMAND_PATH, COMMAND_PATH.with_suffix(".tmp")):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
