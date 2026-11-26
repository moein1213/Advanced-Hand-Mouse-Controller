"""Authentication contracts with conservative fail-closed behavior."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence


class FaceRecognizer(Protocol):
    def verify(self, face_features: Sequence[float]) -> bool: ...


class LivenessDetector(Protocol):
    def verify(self, face_features: Sequence[Sequence[float]]) -> bool: ...


@dataclass
class AuthenticationManager:
    recognizer: FaceRecognizer | None = None
    liveness: LivenessDetector | None = None
    face_verified: bool = False
    liveness_verified: bool = False

    def verify_face(self, features: Sequence[float]) -> bool:
        self.face_verified = bool(self.recognizer and self.recognizer.verify(features))
        return self.face_verified

    def verify_liveness(self, features: Sequence[Sequence[float]]) -> bool:
        self.liveness_verified = bool(self.liveness and self.liveness.verify(features))
        return self.liveness_verified

    @property
    def authenticated(self) -> bool:
        return self.face_verified and self.liveness_verified

    def reset(self) -> None:
        self.face_verified = False
        self.liveness_verified = False
