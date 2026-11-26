"""Explicit liveness interface; no weak blink-only claim is made."""

from __future__ import annotations

from typing import Protocol, Sequence


class LivenessVerifier(Protocol):
    def verify(self, sequence: Sequence[Sequence[float]]) -> bool: ...


class FailClosedLiveness:
    """Default verifier that denies access until a real anti-spoof model is supplied."""

    def verify(self, sequence: Sequence[Sequence[float]]) -> bool:
        return False
