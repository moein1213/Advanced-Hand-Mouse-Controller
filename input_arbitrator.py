"""Single-owner arbitration for right/left hand input."""

from __future__ import annotations

from dataclasses import dataclass

from commands import Command, Priority


@dataclass
class InputArbitrator:
    owner: str | None = None
    cooldown_until: float = 0.0

    def accept(self, command: Command, now: float) -> bool:
        if command.is_emergency:
            self.owner = None
            self.cooldown_until = now
            return True
        if now < self.cooldown_until:
            return False
        if command.action == "RELEASE":
            if self.owner in (None, command.hand):
                self.owner = None
                self.cooldown_until = now + 0.12
                return True
            return False
        if command.hand is None:
            return command.priority >= Priority.SYSTEM
        if self.owner is None:
            self.owner = command.hand
            return True
        return self.owner == command.hand
