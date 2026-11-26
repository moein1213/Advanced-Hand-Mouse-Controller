"""MediaPipe hand tracking and finger geometry helpers."""

from __future__ import annotations

import math
from typing import Any

import cv2
import mediapipe as mp

import config
from hand_features import hand_shape, normalized_landmarks


_HANDS = mp.solutions.hands


def create_hand_detector(min_detection_confidence: float, min_tracking_confidence: float) -> Any:
    return _HANDS.Hands(
        static_image_mode=False,
        max_num_hands=config.MAX_NUM_HANDS,
        min_detection_confidence=min_detection_confidence,
        min_tracking_confidence=min_tracking_confidence,
    )


def detect_hand(detector: Any, frame: Any) -> Any:
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return detector.process(rgb_frame)


def get_index_finger_position(results: Any) -> tuple[float, float] | None:
    if not results.multi_hand_landmarks:
        return None
    tip = results.multi_hand_landmarks[0].landmark[_HANDS.HandLandmark.INDEX_FINGER_TIP]
    return max(0.0, min(1.0, tip.x)), max(0.0, min(1.0, tip.y))


def _distance(first: Any, second: Any) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)


def _angle(first: Any, vertex: Any, last: Any) -> float:
    first_vector = (first.x - vertex.x, first.y - vertex.y)
    last_vector = (last.x - vertex.x, last.y - vertex.y)
    first_length = math.hypot(*first_vector)
    last_length = math.hypot(*last_vector)
    if first_length == 0 or last_length == 0:
        return 0.0
    cosine = sum(a * b for a, b in zip(first_vector, last_vector)) / (first_length * last_length)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def _is_finger_extended(landmarks: Any, finger: str) -> bool:
    ids = {
        "index": (_HANDS.HandLandmark.INDEX_FINGER_MCP, _HANDS.HandLandmark.INDEX_FINGER_PIP, _HANDS.HandLandmark.INDEX_FINGER_DIP, _HANDS.HandLandmark.INDEX_FINGER_TIP),
        "middle": (_HANDS.HandLandmark.MIDDLE_FINGER_MCP, _HANDS.HandLandmark.MIDDLE_FINGER_PIP, _HANDS.HandLandmark.MIDDLE_FINGER_DIP, _HANDS.HandLandmark.MIDDLE_FINGER_TIP),
    }
    mcp_id, pip_id, dip_id, tip_id = ids[finger]
    wrist = landmarks[_HANDS.HandLandmark.WRIST]
    mcp, pip, dip, tip = (landmarks[item] for item in (mcp_id, pip_id, dip_id, tip_id))
    return (
        _angle(mcp, pip, dip) > 145
        and _angle(pip, dip, tip) > 145
        and _distance(wrist, tip) > _distance(wrist, pip)
    )


def is_index_extended(results: Any) -> bool:
    return bool(results.multi_hand_landmarks) and _is_finger_extended(results.multi_hand_landmarks[0].landmark, "index")


def is_middle_extended(results: Any) -> bool:
    return bool(results.multi_hand_landmarks) and _is_finger_extended(results.multi_hand_landmarks[0].landmark, "middle")


def get_hand_state(results: Any) -> dict[str, bool]:
    index_extended = is_index_extended(results)
    middle_extended = is_middle_extended(results)
    if not results.multi_hand_landmarks:
        return {
            "has_hand": False,
            "index_extended": False,
            "middle_extended": False,
            "right_click": False,
            "pinch": False,
            "pinch_distance": 1.0,
            "open_palm": False,
            "fist": False,
            "point": False,
            "two_hands": False,
        }
    shape = hand_shape(results.multi_hand_landmarks[0].landmark, config.PINCH_START_THRESHOLD)
    return {
        "has_hand": bool(results.multi_hand_landmarks),
        "index_extended": index_extended,
        "middle_extended": middle_extended,
        "right_click": is_right_click_gesture(results),
        "pinch": bool(shape["pinch"]),
        "pinch_distance": float(shape["pinch_distance"]),
        "open_palm": bool(shape["open_palm"]),
        "fist": bool(shape["fist"]),
        "point": bool(shape["point"]),
        "two_hands": len(results.multi_hand_landmarks) >= 2,
    }


def get_hand_observations(results: Any, mirrored: bool = True) -> dict[str, dict[str, Any]]:
    """Return independently classified left/right hand observations.

    MediaPipe resolves handedness on a non-mirrored image, so a flipped camera
    frame swaps the labels. ``mirrored`` restores the physical hand.
    """
    observations: dict[str, dict[str, Any]] = {}
    handedness = getattr(results, "multi_handedness", None) or []
    for index, hand_landmarks in enumerate(results.multi_hand_landmarks or []):
        label = "unknown"
        if index < len(handedness) and handedness[index].classification:
            label = handedness[index].classification[0].label.lower()
            if mirrored and label in ("left", "right"):
                label = "right" if label == "left" else "left"
        shape = hand_shape(hand_landmarks.landmark, config.PINCH_START_THRESHOLD)
        landmarks = hand_landmarks.landmark
        observations[label] = {
            "has_hand": True,
            "index_extended": _is_finger_extended(landmarks, "index"),
            "middle_extended": _is_finger_extended(landmarks, "middle"),
            "right_click": (
                label == "right"
                and _is_finger_extended(landmarks, "index")
                and _is_finger_extended(landmarks, "middle")
                and 15 < _angle(landmarks[_HANDS.HandLandmark.INDEX_FINGER_TIP], landmarks[_HANDS.HandLandmark.WRIST], landmarks[_HANDS.HandLandmark.MIDDLE_FINGER_TIP]) < 110
            ),
            "pinch": bool(shape["pinch"]),
            "pinch_distance": float(shape["pinch_distance"]),
            "open_palm": bool(shape["open_palm"]),
            "fist": bool(shape["fist"]),
            "point": bool(shape["point"]),
            "position": (
                max(0.0, min(1.0, landmarks[_HANDS.HandLandmark.INDEX_FINGER_TIP].x)),
                max(0.0, min(1.0, landmarks[_HANDS.HandLandmark.INDEX_FINGER_TIP].y)),
            ),
        }
    return observations


def get_hand_features(results: Any) -> tuple[float, ...] | None:
    if not results.multi_hand_landmarks:
        return None
    return normalized_landmarks(results.multi_hand_landmarks[0].landmark)


def get_two_hand_pinch_distance(results: Any) -> float | None:
    if not results.multi_hand_landmarks or len(results.multi_hand_landmarks) < 2:
        return None
    first = results.multi_hand_landmarks[0].landmark
    second = results.multi_hand_landmarks[1].landmark
    first_shape = hand_shape(first, config.PINCH_START_THRESHOLD)
    second_shape = hand_shape(second, config.PINCH_START_THRESHOLD)
    if not first_shape["pinch"] or not second_shape["pinch"]:
        return None
    first_pinch = ((first[4].x + first[8].x) / 2, (first[4].y + first[8].y) / 2)
    second_pinch = ((second[4].x + second[8].x) / 2, (second[4].y + second[8].y) / 2)
    return math.hypot(first_pinch[0] - second_pinch[0], first_pinch[1] - second_pinch[1])

def is_right_click_gesture(results: Any) -> bool:
    if not results.multi_hand_landmarks:
        return False
    landmarks = results.multi_hand_landmarks[0].landmark
    index_tip = landmarks[_HANDS.HandLandmark.INDEX_FINGER_TIP]
    middle_tip = landmarks[_HANDS.HandLandmark.MIDDLE_FINGER_TIP]
    wrist = landmarks[_HANDS.HandLandmark.WRIST]
    tip_angle = _angle(index_tip, wrist, middle_tip)
    return (
        _is_finger_extended(landmarks, "index")
        and _is_finger_extended(landmarks, "middle")
        and 15 < tip_angle < 110
    )
