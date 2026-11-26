"""Low-cost presence signal interface."""

from __future__ import annotations

from typing import Any, Protocol


class PresenceDetector(Protocol):
    def present(self, frame: Any) -> bool: ...


class FacePresenceDetector:
    def present(self, face_results: Any) -> bool:
        faces = getattr(face_results, "multi_face_landmarks", None)
        return bool(faces) and len(faces) == 1
