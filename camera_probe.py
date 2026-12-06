"""Adaptive headless OpenCV camera probing and recovery."""

from __future__ import annotations

import os
import time
from typing import Any

import cv2

import config


CAMERA_INFO: dict[str, object] = {"index": None, "backend": None, "width": 0, "height": 0, "fps": 0.0}


def _camera_backends() -> list[tuple[str, int | None]]:
    """Ordered backend candidates; unavailable backends are skipped for portability."""
    available = {
        "dshow": getattr(cv2, "CAP_DSHOW", None),
        "msmf": getattr(cv2, "CAP_MSMF", None),
        "any": getattr(cv2, "CAP_ANY", 0),
    }
    backends: list[tuple[str, int | None]] = []
    for name in config.CAMERA_BACKENDS:
        key = str(name).lower()
        value = available.get(key)
        if value is None or (key in ("dshow", "msmf") and os.name != "nt"):
            continue
        backends.append((key, value))
    if not any(name == "any" for name, _ in backends):
        backends.append(("any", available["any"]))
    return backends


def _resolution_candidates() -> list[tuple[int, int]]:
    candidates = [
        (width, height)
        for width, height in config.CAMERA_PREFERRED_RESOLUTIONS
        if width <= config.CAMERA_MAX_WIDTH and height <= config.CAMERA_MAX_HEIGHT
    ]
    return candidates or [(640, 480)]


def _apply_capture_settings(camera: cv2.VideoCapture, width: int, height: int) -> None:
    if len(config.CAMERA_FOURCC) == 4:
        camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*config.CAMERA_FOURCC))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    camera.set(cv2.CAP_PROP_FPS, config.CAMERA_TARGET_FPS)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)


def safe_read(camera: cv2.VideoCapture) -> tuple[bool, Any]:
    """Read a single frame while guarding OpenCV backend assertion errors (for example MSMF)."""
    try:
        return camera.read()
    except cv2.error:
        return False, None


def _read_frame(camera: cv2.VideoCapture, attempts: int = 2, settle_delay: float = 0.015) -> Any:
    """Drain a few frames so a mode switch has settled, then return the newest one."""
    frame = None
    for _ in range(attempts):
        success, candidate = safe_read(camera)
        if success and candidate is not None:
            frame = candidate
        time.sleep(settle_delay)
    return frame


def _probe_resolution(camera: cv2.VideoCapture) -> tuple[int, int, Any]:
    """Probe preferred resolutions and return the first full target or largest fallback."""
    best_size = (0, 0)
    best_frame = None
    for width, height in _resolution_candidates():
        _apply_capture_settings(camera, width, height)
        frame = _read_frame(camera)
        if frame is None:
            continue
        frame_height, frame_width = frame.shape[:2]
        if frame_width * frame_height > best_size[0] * best_size[1]:
            best_size, best_frame = (frame_width, frame_height), frame
        if frame_width >= width * 0.98 and frame_height >= height * 0.98:
            return frame_width, frame_height, frame
    if best_frame is None:
        return 0, 0, None
    _apply_capture_settings(camera, *best_size)
    settled = _read_frame(camera)
    if settled is None:
        return 0, 0, None
    settled_height, settled_width = settled.shape[:2]
    return settled_width, settled_height, settled


def _measure_fps(camera: cv2.VideoCapture, samples: int = 10) -> float:
    started = time.monotonic()
    received = 0
    for _ in range(samples):
        success, _frame = safe_read(camera)
        if success:
            received += 1
    elapsed = time.monotonic() - started
    return received / elapsed if elapsed > 0 else 0.0


def _probe_backend(camera_index: int, backend_name: str, backend_value: int | None) -> tuple[cv2.VideoCapture | None, dict[str, Any] | None]:
    camera = cv2.VideoCapture(camera_index, backend_value)
    if not camera.isOpened():
        camera.release()
        return None, None
    width, height, frame = _probe_resolution(camera)
    if frame is None:
        camera.release()
        return None, None
    candidate = {
        "index": camera_index,
        "backend": backend_name,
        "backend_value": backend_value,
        "width": width,
        "height": height,
    }
    if width >= 1280 and height >= 720:
        return camera, candidate
    # Release lower-resolution handles before trying another backend on the same camera index.
    camera.release()
    return None, candidate


def _reopen_candidate(candidate: dict[str, Any]) -> cv2.VideoCapture | None:
    camera = cv2.VideoCapture(int(candidate["index"]), candidate["backend_value"])
    if not camera.isOpened():
        camera.release()
        return None
    _apply_capture_settings(camera, int(candidate["width"]), int(candidate["height"]))
    if _read_frame(camera) is None:
        camera.release()
        return None
    return camera


def _select_best_camera(
    backends: list[tuple[str, int | None]],
) -> tuple[cv2.VideoCapture | None, dict[str, Any] | None]:
    best_candidate: dict[str, Any] | None = None
    for camera_index in config.CAMERA_FALLBACK_INDEXES:
        for backend_name, backend_value in backends:
            camera, candidate = _probe_backend(camera_index, backend_name, backend_value)
            if candidate is None:
                continue
            if best_candidate is None or candidate["width"] * candidate["height"] > best_candidate["width"] * best_candidate["height"]:
                best_candidate = candidate
            if camera is not None:
                return camera, best_candidate
    return None, best_candidate


def initialize_camera() -> cv2.VideoCapture | None:
    """Open the first working camera at the highest resolution it supports."""
    selected_camera, best_candidate = _select_best_camera(_camera_backends())
    if best_candidate is None:
        print("ERROR: Camera could not be opened.")
        return None
    if selected_camera is None:
        selected_camera = _reopen_candidate(best_candidate)
        if selected_camera is None:
            print("ERROR: Camera could not be opened.")
            return None
    info = {
        "index": best_candidate["index"],
        "backend": best_candidate["backend"],
        "width": best_candidate["width"],
        "height": best_candidate["height"],
    }
    fps = _measure_fps(selected_camera)
    CAMERA_INFO.update(info)
    CAMERA_INFO["fps"] = round(fps, 1)
    print(
        f"Camera opened at index {info['index']} via {info['backend']} with "
        f"{info['width']}x{info['height']} at {fps:.0f} fps. Camera preview is disabled."
    )
    return selected_camera


def recover_camera(camera: cv2.VideoCapture) -> tuple[cv2.VideoCapture | None, Any]:
    print("WARNING: Camera frame read failed; attempting recovery.")
    camera.release()
    for attempt in range(config.CAMERA_READ_RETRIES):
        recovered = initialize_camera()
        if recovered is None:
            continue
        success, frame = safe_read(recovered)
        if success and frame is not None:
            print(f"Camera recovery succeeded on attempt {attempt + 1}.")
            return recovered, frame
        recovered.release()
    print("ERROR: Camera recovery failed.")
    return None, None
