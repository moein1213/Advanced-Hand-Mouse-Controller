"""Headless Windows hand mouse controller."""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any

import cv2
import pyautogui

import config
from acceleration import calculate_acceleration, calculate_velocity
from auth_module import AuthenticationManager
from face_tracker import close_face_tracker, create_face_tracker, detect_face, extract_gaze_features
from gaze import GazeCalibrator
from gestures import GestureEngine
from global_commands import clear_command, read_command
from hand_tracker import create_hand_detector, detect_hand, get_hand_observations, get_hand_state, get_index_finger_position, get_two_hand_pinch_distance
from key_manager import KeyManager
from mouse_controller import MouseController
from one_euro import OneEuroPointFilter
from painting import Brush, PaintingEngine, StrokePoint
from profiles import Profile, profiles_from_dict
from security_logger import SecurityLogger
from security_manager import SecurityManager
from security_state import SecurityStateMachine
from settings import load_settings, save_settings
from smoother import ExponentialSmoother
from zoom import TwoHandZoom


class ControllerState(Enum):
    NO_HAND = "NO_HAND"
    MOVING = "MOVING"
    GESTURE = "GESTURE"
    DRAGGING = "DRAGGING"
    CALIBRATION = "CALIBRATION"


@dataclass
class Calibration:
    active_left: float = config.ACTIVE_LEFT
    active_right: float = config.ACTIVE_RIGHT
    active_top: float = config.ACTIVE_TOP
    active_bottom: float = config.ACTIVE_BOTTOM
    points: list[tuple[float, float]] | None = None
    point_names: tuple[str, ...] = ("Top-Left", "Top-Right", "Bottom-Right", "Bottom-Left")

    def start(self) -> None:
        self.points = []
        print("Calibration started. Point at Top-Left and press Ctrl+Alt+Shift+C.")

    def record(self, point: tuple[float, float]) -> bool:
        if self.points is None:
            self.start()
        self.points.append(point)
        count = len(self.points)
        if count < 4:
            print(f"Recorded {self.point_names[count - 1]}. Point at {self.point_names[count]} and press Ctrl+Alt+Shift+C.")
            return False
        xs = [item[0] for item in self.points]
        ys = [item[1] for item in self.points]
        self.active_left, self.active_right = max(0.0, min(xs)), min(1.0, max(xs))
        self.active_top, self.active_bottom = max(0.0, min(ys)), min(1.0, max(ys))
        self.points = None
        print(f"Calibration complete: x={self.active_left:.3f}-{self.active_right:.3f}, y={self.active_top:.3f}-{self.active_bottom:.3f}")
        return True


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


def _read_frame(camera: cv2.VideoCapture, attempts: int = 3) -> Any:
    """Drain a few frames so a mode switch has settled, then return the newest one."""
    frame = None
    for _ in range(attempts):
        success, candidate = camera.read()
        if success and candidate is not None:
            frame = candidate
        time.sleep(0.03)
    return frame


def _probe_resolution(camera: cv2.VideoCapture) -> tuple[int, int, Any]:
    """Return the largest resolution this camera actually delivers."""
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
    if best_frame is not None:
        _apply_capture_settings(camera, *best_size)
        frame = _read_frame(camera, attempts=3)
        if frame is not None:
            frame_height, frame_width = frame.shape[:2]
            return frame_width, frame_height, frame
    return 0, 0, None


def _measure_fps(camera: cv2.VideoCapture, samples: int = 10) -> float:
    started = time.monotonic()
    received = 0
    for _ in range(samples):
        success, _frame = camera.read()
        if success:
            received += 1
    elapsed = time.monotonic() - started
    return received / elapsed if elapsed > 0 else 0.0


def initialize_camera() -> cv2.VideoCapture | None:
    """Open the first working camera at the highest resolution it supports."""
    selected_camera: cv2.VideoCapture | None = None
    best_candidate: dict[str, Any] | None = None
    for camera_index in config.CAMERA_FALLBACK_INDEXES:
        for backend_name, backend_value in _camera_backends():
            camera = cv2.VideoCapture(camera_index, backend_value)
            if not camera.isOpened():
                camera.release()
                continue
            width, height, frame = _probe_resolution(camera)
            if frame is None:
                camera.release()
                continue
            candidate = {
                "index": camera_index,
                "backend": backend_name,
                "backend_value": backend_value,
                "width": width,
                "height": height,
            }
            if best_candidate is None or width * height > int(best_candidate["width"]) * int(best_candidate["height"]):
                best_candidate = candidate
            if width >= 1280 and height >= 720:
                selected_camera = camera
                break
            # Release lower-resolution handles before trying another backend on the same camera index.
            camera.release()
        if selected_camera is not None:
            break
    if best_candidate is None:
        print("ERROR: Camera could not be opened.")
        return None
    if selected_camera is None:
        selected_camera = cv2.VideoCapture(int(best_candidate["index"]), best_candidate["backend_value"])
        if not selected_camera.isOpened():
            selected_camera.release()
            print("ERROR: Camera could not be opened.")
            return None
        _apply_capture_settings(selected_camera, int(best_candidate["width"]), int(best_candidate["height"]))
        if _read_frame(selected_camera, attempts=2) is None:
            selected_camera.release()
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


def handle_keyboard(controller: MouseController, calibration: Calibration, precision: list[bool], painting: list[bool]) -> str | None:
    return None


def move_cursor(
    controller: MouseController,
    point: tuple[float, float],
    previous: tuple[float, float] | None,
    delta_time: float,
    calibration: Calibration,
    smoother: ExponentialSmoother,
    profile: Profile,
    precision: bool,
) -> tuple[float, float]:
    if previous is None:
        return point
    width = calibration.active_right - calibration.active_left
    height = calibration.active_bottom - calibration.active_top
    if width <= 0 or height <= 0:
        return point
    velocity = calculate_velocity(previous, point, delta_time)
    acceleration = calculate_acceleration(
        velocity,
        config.SLOW_THRESHOLD,
        config.FAST_THRESHOLD,
        config.SLOW_ACCELERATION,
        config.NORMAL_ACCELERATION,
        config.FAST_ACCELERATION,
    )
    gain = profile.base_mouse_gain * acceleration * profile.acceleration_scale
    if precision:
        gain *= config.PRECISION_GAIN
    delta_x = (point[0] - previous[0]) / width * controller.screen_width * gain
    delta_y = (point[1] - previous[1]) / height * controller.screen_height * gain
    delta_x, delta_y = orient_cursor_delta(delta_x, delta_y)
    filtered_x, filtered_y = smoother.update_delta(delta_x, delta_y)
    controller.move_relative(filtered_x, filtered_y)
    return point


def orient_cursor_delta(delta_x: float, delta_y: float) -> tuple[float, float]:
    """Keep cursor movement aligned with the mirrored camera image."""
    if config.INVERT_CURSOR_X:
        delta_x = -delta_x
    if config.INVERT_CURSOR_Y:
        delta_y = -delta_y
    return delta_x, delta_y


def apply_gesture_action(action: str | None, controller: MouseController) -> None:
    if action == "LEFT_CLICK":
        controller.left_click()
    elif action == "RIGHT_CLICK":
        controller.right_click()
    elif action == "DOUBLE_LEFT_CLICK":
        controller.double_click()
    elif action == "START_DRAG":
        controller.press_drag()
    elif action == "RELEASE_DRAG":
        controller.release_drag()
    elif action == "SWIPE_UP":
        controller.scroll(config.SWIPE_SCROLL_AMOUNT)
    elif action == "SWIPE_DOWN":
        controller.scroll(-config.SWIPE_SCROLL_AMOUNT)
    elif action == "ZOOM_IN":
        controller.zoom(config.ZOOM_STEP)
    elif action == "ZOOM_OUT":
        controller.zoom(-config.ZOOM_STEP)


def apply_edge_warp(controller: MouseController, point: tuple[float, float], calibration: Calibration, now: float, last_warp: float) -> float:
    if not config.EDGE_WARPING or now - last_warp < config.EDGE_WARP_COOLDOWN:
        return last_warp
    edge = 0.015
    target: tuple[int, int] | None = None
    current_x, current_y = pyautogui.position()
    margin = 8
    if point[0] <= calibration.active_left + edge:
        target = (controller.screen_width - 1 - margin, current_y)
    elif point[0] >= calibration.active_right - edge:
        target = (margin, current_y)
    elif point[1] <= calibration.active_top + edge:
        target = (current_x, controller.screen_height - 1 - margin)
    elif point[1] >= calibration.active_bottom - edge:
        target = (current_x, margin)
    if target is not None and controller.enabled:
        try:
            pyautogui.moveTo(*target, duration=0)
        except pyautogui.FailSafeException:
            controller.disable()
            return last_warp
        return now
    return last_warp


def cleanup(camera: cv2.VideoCapture | None, hands: Any, face: Any, controller: MouseController) -> None:
    try:
        controller.release_drag()
    finally:
        if camera is not None:
            camera.release()
        if hands is not None:
            hands.close()
        close_face_tracker(face)
    cv2.destroyAllWindows()


def run() -> None:
    clear_command()
    camera = initialize_camera()
    if camera is None:
        return
    hands = None
    face = None
    controller = MouseController(config.MOUSE_SPEED)
    security = SecurityManager(
        AuthenticationManager(),
        KeyManager(max_attempts=config.SECURITY_MAX_KEY_ATTEMPTS, lockout_seconds=config.SECURITY_LOCKOUT_SECONDS),
        SecurityStateMachine(),
        SecurityLogger(),
        config.SECURITY_SESSION_SECONDS,
    )
    security.start_camera()
    controller.enabled = False
    profile_name = "DEFAULT"
    try:
        hands = create_hand_detector(config.MIN_DETECTION_CONFIDENCE, config.MIN_TRACKING_CONFIDENCE)
        if config.ENABLE_GAZE:
            face = create_face_tracker()
            print("Gaze tracking enabled. Mouse control from gaze remains disabled until calibration.")
        settings = load_settings()
        profiles = profiles_from_dict(settings.get("profiles", {}))
        profile_name = str(settings.get("profile", "DEFAULT")).upper()
        profile = profiles.get(profile_name, profiles["DEFAULT"])
        authorized_start = os.environ.get("HAND_MOUSE_AUTHORIZED_START") == config.GLOBAL_HOTKEY.upper()
        if not config.SECURITY_REQUIRED:
            controller.enabled = profile.enabled and (config.START_ENABLED or authorized_start)
        else:
            print("Security locked: Face Verification + Liveness + Security Key are required before interaction.")
        precision = [False]
        painting_mode = [False]
        painting_engine = PaintingEngine()
        painting_pinch_frames = 0
        calibration = Calibration()
        smoother = ExponentialSmoother(profile.smoothing_alpha, config.DEAD_ZONE * min(controller.screen_width, controller.screen_height))
        gestures = GestureEngine()
        zoom = TwoHandZoom(config.ZOOM_DISTANCE_THRESHOLD, config.ZOOM_COOLDOWN)
        cursor_filter = OneEuroPointFilter(
            config.FILTER_MIN_CUTOFF,
            config.FILTER_BETA,
            config.FILTER_DERIVATIVE_CUTOFF,
        )
        gaze_calibrator = GazeCalibrator()
        frame_number = 0
        previous_point: tuple[float, float] | None = None
        previous_time = time.monotonic()
        last_edge_warp = 0.0
        state = ControllerState.NO_HAND
        last_status = ""
        last_heartbeat = 0.0
        print("Advanced hand mouse controller running without camera preview.")
        print(
            "Hand mouse started by authorized launcher. "
            "Ctrl+Alt+Shift+F6=precision, F8=toggle, P=painting, F9=stop, C=calibrate, Q=quit."
        )

        while True:
            now = time.monotonic()
            key_action = handle_keyboard(controller, calibration, precision, painting_mode)
            global_action = read_command()
            if global_action == "QUIT":
                key_action = "QUIT"
            elif global_action == "TOGGLE":
                if controller.enabled:
                    controller.disable()
                    gestures.reset()
                else:
                    controller.enabled = True
                print(f"Mouse control: {'ENABLED' if controller.enabled else 'DISABLED'}")
            elif global_action == "PRECISION":
                precision[0] = not precision[0]
                print(f"Precision mode: {'ON' if precision[0] else 'OFF'}")
            elif global_action == "EMERGENCY_STOP":
                controller.disable()
                painting_engine.end()
                gestures.reset()
                print("Emergency stop: mouse, painting and drag disabled.")
            elif global_action == "PAINTING":
                painting_mode[0] = not painting_mode[0]
                controller.release_drag()
                if not painting_mode[0]:
                    painting_engine.end()
                key_action = "PAINTING"
                print(f"Painting mode: {'ON' if painting_mode[0] else 'OFF'}")
            elif global_action == "CALIBRATE":
                key_action = "CALIBRATE"
            if key_action == "QUIT":
                break
            if key_action == "PAINTING":
                gestures.reset()
                previous_point = None
                painting_pinch_frames = 0
                cursor_filter.reset()
            calibration_started_now = False
            if key_action == "CALIBRATE" and calibration.points is None:
                calibration.start()
                calibration_started_now = True

            success, frame = camera.read()
            if not success:
                print("WARNING: Camera frame read failed; attempting recovery.")
                camera.release()
                camera = None
                for attempt in range(config.CAMERA_READ_RETRIES):
                    camera = initialize_camera()
                    if camera is not None:
                        success, frame = camera.read()
                        if success:
                            print(f"Camera recovery succeeded on attempt {attempt + 1}.")
                            break
                        camera.release()
                        camera = None
                if not success or camera is None:
                    print("ERROR: Camera recovery failed.")
                    break
            frame = cv2.flip(frame, 1)
            frame_number += 1
            if face is not None and frame_number % config.GAZE_PROCESS_EVERY_N_FRAMES == 0:
                gaze_results = detect_face(face, frame)
                gaze_features = extract_gaze_features(gaze_results)
                if gaze_features is not None and gaze_calibrator.ready:
                    gaze_target = gaze_calibrator.predict(gaze_features)
                    if gaze_target is not None:
                        print(f"Gaze target: {gaze_target[0]:.3f},{gaze_target[1]:.3f}")
            results = detect_hand(hands, frame)
            if config.SECURITY_REQUIRED and not security.unlocked:
                controller.disable()
                previous_point = None
                state = ControllerState.NO_HAND
                previous_time = now
                continue
            observations = get_hand_observations(results)
            seen_hands = list(observations.values())
            if len(seen_hands) >= 2:
                right_state = observations.get("right") or seen_hands[0]
                left_state = observations.get("left") or seen_hands[1]
                if left_state is right_state:
                    left_state = None
            else:
                right_state = seen_hands[0] if seen_hands else None
                left_state = None
            hand_state = right_state or {
                "has_hand": False,
                "index_extended": False,
                "middle_extended": False,
                "right_click": False,
                "pinch": False,
                "pinch_distance": 1.0,
                "open_palm": False,
                "fist": False,
                "point": False,
            }
            two_hand_active = left_state is not None and right_state is not None
            if two_hand_active:
                # A single hand returning after two-hand zoom must not inherit a stale anchor.
                previous_point = None
                cursor_filter.reset()
            zoom_action = zoom.update(get_two_hand_pinch_distance(results), now) if two_hand_active else None
            if zoom_action is not None:
                apply_gesture_action(zoom_action, controller)
                print(f"Intent: {zoom_action}")
            point = right_state.get("position") if right_state else None
            if calibration.points is not None and point is not None and key_action == "CALIBRATE" and not calibration_started_now:
                calibration.record(point)
                state = ControllerState.CALIBRATION
            elif point is None or not hand_state["has_hand"]:
                release_action = gestures.update({"has_hand": False}, None, now)
                apply_gesture_action(release_action, controller)
                painting_engine.end()
                painting_pinch_frames = 0
                previous_point = None
                cursor_filter.reset()
                state = ControllerState.NO_HAND
            else:
                delta_time = max(0.001, now - previous_time)
                smoother.alpha = config.PRECISION_SMOOTHING_ALPHA if precision[0] else profile.smoothing_alpha
                if painting_mode[0] and not two_hand_active:
                    if hand_state.get("pinch_distance", 1.0) < config.PINCH_START_THRESHOLD:
                        painting_pinch_frames += 1
                    elif hand_state.get("pinch_distance", 1.0) > config.PINCH_RELEASE_THRESHOLD:
                        painting_pinch_frames = 0
                        painting_engine.end()
                    if painting_pinch_frames >= 3:
                        paint_point = StrokePoint(point[0], point[1], 0.0, now, min(1.0, painting_pinch_frames / 20.0), 0.0)
                        if painting_engine.active is None:
                            painting_engine.begin(paint_point, Brush(size=config.PAINTING_BRUSH_SIZE, opacity=config.PAINTING_OPACITY))
                            print("Painting stroke started")
                        else:
                            painting_engine.append(paint_point)
                        state = ControllerState.GESTURE
                    else:
                        state = ControllerState.NO_HAND
                else:
                    swipe_action = gestures.update_swipe(point, now) if hand_state.get("open_palm", False) and not two_hand_active else None
                    if swipe_action is not None:
                        apply_gesture_action(swipe_action, controller)
                        print(f"Intent: {swipe_action}")
                    filtered_point = cursor_filter.update(point, now)
                    gesture_active = gestures.active or hand_state.get("pinch", False) or hand_state.get("right_click", False)
                    if gesture_active and not two_hand_active:
                        action = gestures.update(hand_state, point, now)
                        apply_gesture_action(action, controller)
                        if gestures.dragging and controller.enabled:
                            previous_point = move_cursor(
                                controller,
                                filtered_point,
                                previous_point,
                                delta_time,
                                calibration,
                                smoother,
                                profile,
                                precision[0],
                            )
                            state = ControllerState.DRAGGING
                        else:
                            previous_point = filtered_point
                            state = ControllerState.GESTURE
                    elif hand_state["index_extended"] and not hand_state["right_click"] and controller.enabled and not two_hand_active:
                        previous_point = move_cursor(controller, filtered_point, previous_point, delta_time, calibration, smoother, profile, precision[0])
                        last_edge_warp = apply_edge_warp(controller, point, calibration, now, last_edge_warp)
                        state = ControllerState.MOVING
            previous_time = now
            status = f"state={state.value} enabled={controller.enabled} precision={precision[0]} hand={'YES' if hand_state['has_hand'] else 'NO'}"
            if status != last_status or now - last_heartbeat >= 1.0:
                print(status)
                last_status, last_heartbeat = status, now
    except pyautogui.FailSafeException:
        print("Emergency stop: PyAutoGUI fail-safe activated.")
    except KeyboardInterrupt:
        print("Stopped by Ctrl+C.")
    except Exception as error:
        print(f"Unexpected error: {error}", file=sys.stderr)
    finally:
        cleanup(camera, hands, face, controller)
        settings = load_settings()
        settings["profile"] = profile_name
        save_settings(settings)
        print("Camera released. MediaPipe closed. Camera preview was never created.")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
