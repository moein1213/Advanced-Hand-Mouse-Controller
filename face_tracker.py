"""Lightweight MediaPipe Face Mesh gaze feature extraction."""

from __future__ import annotations

from typing import Any

import cv2
import mediapipe as mp

from mp_runtime import ensure_mediapipe_ascii_paths


_FACE_MESH = mp.solutions.face_mesh
_LEFT_IRIS = (474, 475, 476, 477)
_RIGHT_IRIS = (469, 470, 471, 472)


def create_face_tracker() -> Any:
    ensure_mediapipe_ascii_paths()
    return _FACE_MESH.FaceMesh(
        static_image_mode=False,
        max_num_faces=1,
        refine_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )


def detect_face(tracker: Any, frame: Any, is_rgb: bool = False) -> Any:
    rgb_frame = frame if is_rgb else cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    rgb_frame.flags.writeable = False
    return tracker.process(rgb_frame)


def _center(landmarks: Any, indexes: tuple[int, ...]) -> tuple[float, float]:
    return (
        sum(landmarks[index].x for index in indexes) / len(indexes),
        sum(landmarks[index].y for index in indexes) / len(indexes),
    )


def extract_gaze_features(results: Any) -> tuple[float, ...] | None:
    if not results.multi_face_landmarks:
        return None
    landmarks = results.multi_face_landmarks[0].landmark
    left_iris = _center(landmarks, _LEFT_IRIS)
    right_iris = _center(landmarks, _RIGHT_IRIS)
    left_outer, left_inner = landmarks[33], landmarks[133]
    right_inner, right_outer = landmarks[362], landmarks[263]

    def ratios(iris: tuple[float, float], first: Any, second: Any) -> tuple[float, float]:
        width = max(abs(second.x - first.x), 1e-6)
        mid_y = (first.y + second.y) / 2.0
        return ((iris[0] - min(first.x, second.x)) / width, (iris[1] - mid_y) / width)

    left_x, left_y = ratios(left_iris, left_outer, left_inner)
    right_x, right_y = ratios(right_iris, right_inner, right_outer)
    nose = landmarks[1]
    return (left_x, left_y, right_x, right_y, nose.x, nose.y)


def close_face_tracker(tracker: Any) -> None:
    if tracker is not None:
        tracker.close()
