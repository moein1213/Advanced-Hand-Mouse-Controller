"""Typed command contract shared by input sources and action engines."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from time import monotonic
from typing import Any


class Priority(IntEnum):
    BACKGROUND = 0
    NORMAL = 10
    ACTIVE_HAND = 20
    SYSTEM = 30
    EMERGENCY_STOP = 40


@dataclass(frozen=True)
class Command:
    action: str
    source: str
    hand: str | None = None
    gesture: str | None = None
    confidence: float = 1.0
    priority: Priority = Priority.NORMAL
    timestamp: float = field(default_factory=monotonic)
    payload: dict[str, Any] = field(default_factory=dict)

    @property
    def is_emergency(self) -> bool:
        return self.priority == Priority.EMERGENCY_STOP or self.action == "EMERGENCY_STOP"
