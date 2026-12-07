"""Headless Windows hand mouse controller."""

from __future__ import annotations

import math
import os
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import cv2
import pyautogui

import config
from acceleration import calculate_acceleration, calculate_velocity
from auth_module import AuthenticationManager
from camera_probe import CAMERA_INFO, initialize_camera, recover_camera, safe_read
from face_tracker import close_face_tracker, create_face_tracker, detect_face, extract_gaze_features
from gaze import GazeCalibrator
from gestures import GestureEngine
from global_commands import clear_command, read_command
from hand_tracker import create_hand_detector, detect_hand, get_hand_observations, get_two_hand_pinch_distance
from key_manager import KeyManager
from mouse_controller import MouseController
from one_euro import OneEuroPointFilter
from painting import Brush, PaintingEngine, StrokePoint
from profiles import Profile, profiles_from_dict
from security_logger import SecurityLogger
from security_manager import SecurityManager
from security_state import SecurityStateMachine
from settings import MIN_CALIBRATION_SPAN, load_settings, sanitize_calibration, save_settings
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
        left, right = max(0.0, min(xs)), min(1.0, max(xs))
        top, bottom = max(0.0, min(ys)), min(1.0, max(ys))
        self.points = None
        if right - left < MIN_CALIBRATION_SPAN or bottom - top < MIN_CALIBRATION_SPAN:
            print("Calibration rejected: corners are too close together; keeping previous active area.")
            return False
        self.active_left, self.active_right = left, right
        self.active_top, self.active_bottom = top, bottom
        print(f"Calibration complete: x={self.active_left:.3f}-{self.active_right:.3f}, y={self.active_top:.3f}-{self.active_bottom:.3f}")
        return True

    def as_dict(self) -> dict[str, float]:
        return {
            "active_left": round(self.active_left, 4),
            "active_right": round(self.active_right, 4),
            "active_top": round(self.active_top, 4),
            "active_bottom": round(self.active_bottom, 4),
        }


@dataclass
class RuntimeSession:
    controller: MouseController
    security: SecurityManager
    profile_name: str
    profile: Profile
    smoother: ExponentialSmoother
    gestures: GestureEngine = field(default_factory=GestureEngine)
    zoom: TwoHandZoom = field(default_factory=lambda: TwoHandZoom(config.ZOOM_DISTANCE_THRESHOLD, config.ZOOM_COOLDOWN))
    cursor_filter: OneEuroPointFilter = field(
        default_factory=lambda: OneEuroPointFilter(
            config.FILTER_MIN_CUTOFF,
            config.FILTER_BETA,
            config.FILTER_DERIVATIVE_CUTOFF,
        )
    )
    calibration: Calibration = field(default_factory=Calibration)
    painting_engine: PaintingEngine = field(default_factory=PaintingEngine)
    gaze_calibrator: GazeCalibrator = field(default_factory=GazeCalibrator)
    brush_size: float = config.PAINTING_BRUSH_SIZE
    brush_opacity: float = config.PAINTING_OPACITY
    invert_cursor_x: bool = config.INVERT_CURSOR_X
    invert_cursor_y: bool = config.INVERT_CURSOR_Y
    edge_warping: bool = config.EDGE_WARPING
    precision: bool = False
    painting_mode: bool = False
    painting_pinch_frames: int = 0
    previous_point: tuple[float, float] | None = None
    last_edge_warp: float = 0.0
    frame_number: int = 0
    state: ControllerState = ControllerState.NO_HAND


_GESTURE_ACTIONS: dict[str, Callable[[MouseController], Any]] = {
    "LEFT_CLICK": lambda controller: controller.left_click(),
    "RIGHT_CLICK": lambda controller: controller.right_click(),
    "DOUBLE_LEFT_CLICK": lambda controller: controller.double_click(),
    "START_DRAG": lambda controller: controller.press_drag(),
    "RELEASE_DRAG": lambda controller: controller.release_drag(),
    "SWIPE_UP": lambda controller: controller.scroll(config.SWIPE_SCROLL_AMOUNT),
    "SWIPE_DOWN": lambda controller: controller.scroll(-config.SWIPE_SCROLL_AMOUNT),
    "ZOOM_IN": lambda controller: controller.zoom(config.ZOOM_STEP),
    "ZOOM_OUT": lambda controller: controller.zoom(-config.ZOOM_STEP),
}


def _empty_hand_state() -> dict[str, Any]:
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
    }


def move_cursor(
    controller: MouseController,
    point: tuple[float, float],
    previous: tuple[float, float] | None,
    delta_time: float,
    calibration: Calibration,
    smoother: ExponentialSmoother,
    profile: Profile,
    precision: bool,
    invert_x: bool | None = None,
    invert_y: bool | None = None,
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
    delta_x, delta_y = orient_cursor_delta(delta_x, delta_y, invert_x, invert_y)
    filtered_x, filtered_y = smoother.update_delta(delta_x, delta_y)
    controller.move_relative(filtered_x, filtered_y)
    return point


def orient_cursor_delta(
    delta_x: float,
    delta_y: float,
    invert_x: bool | None = None,
    invert_y: bool | None = None,
) -> tuple[float, float]:
    """Keep cursor movement aligned with the mirrored camera image."""
    if config.INVERT_CURSOR_X if invert_x is None else invert_x:
        delta_x = -delta_x
    if config.INVERT_CURSOR_Y if invert_y is None else invert_y:
        delta_y = -delta_y
    return delta_x, delta_y


def apply_gesture_action(action: str | None, controller: MouseController) -> None:
    if action is None:
        return
    handler = _GESTURE_ACTIONS.get(action)
    if handler is not None:
        handler(controller)


def _edge_warp_target(
    controller: MouseController,
    point: tuple[float, float],
    calibration: Calibration,
) -> tuple[int, int] | None:
    edge = 0.015
    margin = 8
    raw_x, raw_y = pyautogui.position()
    current_x, current_y = controller.clamp(raw_x, raw_y)
    if point[0] <= calibration.active_left + edge:
        return controller.screen_width - 1 - margin, current_y
    if point[0] >= calibration.active_right - edge:
        return margin, current_y
    if point[1] <= calibration.active_top + edge:
        return current_x, controller.screen_height - 1 - margin
    if point[1] >= calibration.active_bottom - edge:
        return current_x, margin
    return None


def apply_edge_warp(
    controller: MouseController,
    point: tuple[float, float],
    calibration: Calibration,
    now: float,
    last_warp: float,
    enabled: bool | None = None,
) -> float:
    warp_enabled = config.EDGE_WARPING if enabled is None else enabled
    if not warp_enabled or not controller.enabled or now - last_warp < config.EDGE_WARP_COOLDOWN:
        return last_warp
    target = _edge_warp_target(controller, point, calibration)
    if target is None:
        return last_warp
    try:
        pyautogui.moveTo(*target, duration=0)
    except pyautogui.FailSafeException:
        controller.disable()
        return last_warp
    return now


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


def _positive_float(value: Any, fallback: float) -> float:
    if isinstance(value, bool):
        return fallback
    try:
        numeric = float(value)
        return numeric if math.isfinite(numeric) and numeric > 0 else fallback
    except (TypeError, ValueError):
        return fallback


def _unit_float(value: Any, fallback: float) -> float:
    if isinstance(value, bool):
        return fallback
    try:
        numeric = float(value)
        return numeric if math.isfinite(numeric) and 0.0 <= numeric <= 1.0 else fallback
    except (TypeError, ValueError):
        return fallback


def _bounded_float(value: Any, minimum: float, maximum: float, fallback: float) -> float:
    if isinstance(value, bool):
        return fallback
    try:
        numeric = float(value)
        return numeric if math.isfinite(numeric) and minimum <= numeric <= maximum else fallback
    except (TypeError, ValueError):
        return fallback


def _bool_setting(value: Any, fallback: bool) -> bool:
    return value if isinstance(value, bool) else fallback


def resolve_cursor_filter_params(stabilizer_strength: Any) -> tuple[float, float]:
    """Map stabilizer_strength (0..100) to One Euro (min_cutoff, beta)."""
    default_strength = float(config.PAINTING_STABILIZER_STRENGTH)
    strength = _bounded_float(stabilizer_strength, 0.0, 100.0, default_strength)
    if strength <= default_strength:
        ratio = (default_strength - strength) / max(default_strength, 1.0)
        return config.FILTER_MIN_CUTOFF * (1.0 + 2.0 * ratio), config.FILTER_BETA * (1.0 + 2.0 * ratio)
    ratio = (strength - default_strength) / max(100.0 - default_strength, 1.0)
    min_cutoff = max(0.05, config.FILTER_MIN_CUTOFF * (1.0 - 0.65 * ratio))
    beta = max(0.0, config.FILTER_BETA * (1.0 - 0.75 * ratio))
    return min_cutoff, beta


def _create_session() -> RuntimeSession:
    settings = load_settings()
    cursor_speed = _positive_float(settings.get("cursor_speed"), config.MOUSE_SPEED)
    painting_cfg = settings.get("painting") if isinstance(settings.get("painting"), dict) else {}
    brush_size = _positive_float(painting_cfg.get("brush_size"), config.PAINTING_BRUSH_SIZE)
    brush_opacity = _unit_float(painting_cfg.get("opacity"), config.PAINTING_OPACITY)
    min_cutoff, beta = resolve_cursor_filter_params(
        settings.get("stabilizer_strength", config.PAINTING_STABILIZER_STRENGTH)
    )
    cursor_filter = OneEuroPointFilter(min_cutoff, beta, config.FILTER_DERIVATIVE_CUTOFF)

    controller = MouseController(cursor_speed)
    security = SecurityManager(
        AuthenticationManager(),
        KeyManager(max_attempts=config.SECURITY_MAX_KEY_ATTEMPTS, lockout_seconds=config.SECURITY_LOCKOUT_SECONDS),
        SecurityStateMachine(),
        SecurityLogger(),
        config.SECURITY_SESSION_SECONDS,
    )
    security.start_camera()
    controller.enabled = False

    profiles = profiles_from_dict(settings.get("profiles", {}))
    profile_name = str(settings.get("profile", "DEFAULT")).upper()
    if profile_name not in profiles:
        profile_name = "DEFAULT"
    profile = profiles[profile_name]

    authorized_start = os.environ.get("HAND_MOUSE_AUTHORIZED_START") == config.GLOBAL_HOTKEY.upper()
    if not config.SECURITY_REQUIRED:
        controller.enabled = profile.enabled and (config.START_ENABLED or authorized_start)
    else:
        print("Security locked: Face Verification + Liveness + Security Key are required before interaction.")

    dead_zone_pixels = config.DEAD_ZONE * min(controller.screen_width, controller.screen_height)
    smoother = ExponentialSmoother(profile.smoothing_alpha, dead_zone_pixels)
    cal_data = sanitize_calibration(settings.get("calibration"))
    calibration = Calibration(**cal_data) if cal_data is not None else Calibration()
    return RuntimeSession(
        controller=controller,
        security=security,
        profile_name=profile_name,
        profile=profile,
        smoother=smoother,
        cursor_filter=cursor_filter,
        calibration=calibration,
        brush_size=brush_size,
        brush_opacity=brush_opacity,
        invert_cursor_x=_bool_setting(settings.get("invert_cursor_x"), config.INVERT_CURSOR_X),
        invert_cursor_y=_bool_setting(settings.get("invert_cursor_y"), config.INVERT_CURSOR_Y),
        edge_warping=_bool_setting(settings.get("edge_warping"), config.EDGE_WARPING),
    )


def _cmd_toggle(session: RuntimeSession) -> None:
    if session.controller.enabled:
        session.controller.disable()
        session.gestures.reset()
    else:
        session.controller.enabled = True
    print(f"Mouse control: {'ENABLED' if session.controller.enabled else 'DISABLED'}")


def _cmd_precision(session: RuntimeSession) -> None:
    session.precision = not session.precision
    print(f"Precision mode: {'ON' if session.precision else 'OFF'}")


def _cmd_emergency_stop(session: RuntimeSession) -> None:
    session.controller.disable()
    session.painting_engine.end()
    session.gestures.reset()
    print("Emergency stop: mouse, painting and drag disabled.")


def _cmd_painting(session: RuntimeSession) -> None:
    session.painting_mode = not session.painting_mode
    session.controller.release_drag()
    if not session.painting_mode:
        session.painting_engine.end()
    session.gestures.reset()
    session.previous_point = None
    session.painting_pinch_frames = 0
    session.cursor_filter.reset()
    print(f"Painting mode: {'ON' if session.painting_mode else 'OFF'}")


_GLOBAL_COMMAND_HANDLERS: dict[str, Any] = {
    "TOGGLE": _cmd_toggle,
    "PRECISION": _cmd_precision,
    "EMERGENCY_STOP": _cmd_emergency_stop,
    "PAINTING": _cmd_painting,
}


def _apply_global_command(session: RuntimeSession, action: str | None) -> tuple[bool, bool, bool]:
    """Return (should_quit, calibrate_requested, calibration_started_now)."""
    if action == "QUIT":
        return True, False, False
    if action == "CALIBRATE":
        started_now = session.calibration.points is None
        if started_now:
            session.calibration.start()
        return False, True, started_now
    handler = _GLOBAL_COMMAND_HANDLERS.get(action or "")
    if handler is not None:
        handler(session)
    return False, False, False


def _select_hand_states(observations: dict[str, dict[str, Any]]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any]]:
    seen_hands = list(observations.values())
    if len(seen_hands) >= 2:
        right_state = observations.get("right") or seen_hands[0]
        left_state = observations.get("left") or seen_hands[1]
        if left_state is right_state:
            left_state = None
        return right_state, left_state, right_state
    right_state = seen_hands[0] if seen_hands else None
    return right_state, None, right_state or _empty_hand_state()


def _process_gaze(face: Any, rgb_frame: Any, gaze_calibrator: GazeCalibrator) -> None:
    gaze_results = detect_face(face, rgb_frame, is_rgb=True)
    gaze_features = extract_gaze_features(gaze_results)
    if gaze_features is not None and gaze_calibrator.ready:
        gaze_target = gaze_calibrator.predict(gaze_features)
        if gaze_target is not None:
            print(f"Gaze target: {gaze_target[0]:.3f},{gaze_target[1]:.3f}")


def _process_painting_frame(session: RuntimeSession, point: tuple[float, float], hand_state: dict[str, Any], now: float) -> None:
    pinch_distance = float(hand_state.get("pinch_distance", 1.0))
    if pinch_distance < config.PINCH_START_THRESHOLD:
        session.painting_pinch_frames += 1
    elif pinch_distance > config.PINCH_RELEASE_THRESHOLD:
        session.painting_pinch_frames = 0
        session.painting_engine.end()
        session.cursor_filter.reset()
    if session.painting_pinch_frames < 3:
        session.state = ControllerState.NO_HAND
        return
    filtered_point = session.cursor_filter.update(point, now)
    paint_point = StrokePoint(filtered_point[0], filtered_point[1], 0.0, now, min(1.0, session.painting_pinch_frames / 20.0), 0.0)
    if session.painting_engine.active is None:
        session.painting_engine.begin(paint_point, Brush(size=session.brush_size, opacity=session.brush_opacity))
        print("Painting stroke started")
    else:
        session.painting_engine.append(paint_point)
    session.state = ControllerState.GESTURE


def _move_session_cursor(
    session: RuntimeSession,
    filtered_point: tuple[float, float],
    delta_time: float,
) -> None:
    session.previous_point = move_cursor(
        session.controller,
        filtered_point,
        session.previous_point,
        delta_time,
        session.calibration,
        session.smoother,
        session.profile,
        session.precision,
        session.invert_cursor_x,
        session.invert_cursor_y,
    )


def _apply_active_gesture(
    session: RuntimeSession,
    hand_state: dict[str, Any],
    point: tuple[float, float],
    filtered_point: tuple[float, float],
    delta_time: float,
    now: float,
) -> None:
    action = session.gestures.update(hand_state, point, now)
    apply_gesture_action(action, session.controller)
    if session.gestures.dragging and session.controller.enabled:
        _move_session_cursor(session, filtered_point, delta_time)
        session.state = ControllerState.DRAGGING
        return
    session.previous_point = filtered_point
    session.state = ControllerState.GESTURE


def _process_pointer_frame(
    session: RuntimeSession,
    hand_state: dict[str, Any],
    point: tuple[float, float],
    delta_time: float,
    now: float,
) -> None:
    if hand_state.get("open_palm", False):
        swipe_action = session.gestures.update_swipe(point, now)
        if swipe_action is not None:
            apply_gesture_action(swipe_action, session.controller)
            print(f"Intent: {swipe_action}")
    else:
        session.gestures.reset_swipe()
    filtered_point = session.cursor_filter.update(point, now)
    gesture_active = bool(
        session.gestures.active or hand_state.get("pinch", False) or hand_state.get("right_click", False)
    )
    if gesture_active:
        _apply_active_gesture(session, hand_state, point, filtered_point, delta_time, now)
        return
    if hand_state["index_extended"] and not hand_state["right_click"] and session.controller.enabled:
        _move_session_cursor(session, filtered_point, delta_time)
        session.last_edge_warp = apply_edge_warp(
            session.controller,
            point,
            session.calibration,
            now,
            session.last_edge_warp,
            session.edge_warping,
        )
        session.state = ControllerState.MOVING
        return
    session.previous_point = None
    session.cursor_filter.reset()
    session.state = ControllerState.NO_HAND


def _reset_no_hand(session: RuntimeSession, now: float) -> bool:
    release_action = session.gestures.update({"has_hand": False}, None, now)
    apply_gesture_action(release_action, session.controller)
    session.painting_engine.end()
    session.painting_pinch_frames = 0
    session.previous_point = None
    session.cursor_filter.reset()
    session.state = ControllerState.NO_HAND
    return False


def _enforce_security_gate(session: RuntimeSession) -> bool:
    if not config.SECURITY_REQUIRED or session.security.unlocked:
        return True
    session.controller.disable()
    session.previous_point = None
    session.state = ControllerState.NO_HAND
    return False


def _handle_two_hand_zoom(session: RuntimeSession, results: Any, now: float) -> None:
    # A single hand returning after two-hand zoom must not inherit a stale anchor or active drag.
    session.controller.release_drag()
    session.gestures.reset()
    session.painting_engine.end()
    session.previous_point = None
    session.cursor_filter.reset()
    session.state = ControllerState.GESTURE
    zoom_action = session.zoom.update(get_two_hand_pinch_distance(results), now)
    if zoom_action is not None:
        apply_gesture_action(zoom_action, session.controller)
        print(f"Intent: {zoom_action}")


def _maybe_process_gaze(session: RuntimeSession, face: Any, rgb_frame: Any) -> None:
    if face is not None and session.frame_number % config.GAZE_PROCESS_EVERY_N_FRAMES == 0:
        _process_gaze(face, rgb_frame, session.gaze_calibrator)


def _dispatch_single_hand_mode(
    session: RuntimeSession,
    hand_state: dict[str, Any],
    point: tuple[float, float],
    delta_time: float,
    now: float,
) -> None:
    session.smoother.alpha = config.PRECISION_SMOOTHING_ALPHA if session.precision else session.profile.smoothing_alpha
    if session.painting_mode:
        _process_painting_frame(session, point, hand_state, now)
        return
    _process_pointer_frame(session, hand_state, point, delta_time, now)


def _process_frame(
    session: RuntimeSession,
    frame: Any,
    now: float,
    delta_time: float,
    hands: Any,
    face: Any,
    calibrate_requested: bool,
    calibration_started_now: bool,
) -> bool:
    """Process one mirrored camera frame; return whether a hand is present."""
    rgb_frame = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
    session.frame_number += 1
    _maybe_process_gaze(session, face, rgb_frame)

    results = detect_hand(hands, rgb_frame, is_rgb=True)
    if not _enforce_security_gate(session):
        return False

    right_state, left_state, hand_state = _select_hand_states(get_hand_observations(results))
    if left_state is not None and right_state is not None:
        _handle_two_hand_zoom(session, results, now)
        return bool(hand_state["has_hand"])

    point = right_state.get("position") if right_state else None
    if point is None or not hand_state["has_hand"]:
        return _reset_no_hand(session, now)
    if session.calibration.points is not None and calibrate_requested and not calibration_started_now:
        session.calibration.record(point)
        session.state = ControllerState.CALIBRATION
        return True

    _dispatch_single_hand_mode(session, hand_state, point, delta_time, now)
    return True


def _read_or_recover_frame(camera: cv2.VideoCapture) -> tuple[cv2.VideoCapture | None, Any | None]:
    success, frame = safe_read(camera)
    if success and frame is not None:
        return camera, frame
    recovered_camera, recovered_frame = recover_camera(camera)
    if recovered_camera is None or recovered_frame is None:
        return None, None
    return recovered_camera, recovered_frame


def _emit_status(
    session: RuntimeSession,
    has_hand: bool,
    now: float,
    last_status: str,
    last_heartbeat: float,
) -> tuple[str, float]:
    hand_label = "YES" if has_hand else "NO"
    status = f"state={session.state.value} enabled={session.controller.enabled} precision={session.precision} hand={hand_label}"
    if status != last_status or now - last_heartbeat >= 1.0:
        print(status)
        return status, now
    return last_status, last_heartbeat


def _run_loop(session: RuntimeSession, camera: cv2.VideoCapture, hands: Any, face: Any) -> None:
    previous_time = time.monotonic()
    last_status = ""
    last_heartbeat = 0.0
    active_camera: cv2.VideoCapture | None = camera
    while active_camera is not None:
        now = time.monotonic()
        should_quit, calibrate_requested, calibration_started_now = _apply_global_command(session, read_command())
        if should_quit:
            break
        active_camera, frame = _read_or_recover_frame(active_camera)
        if active_camera is None or frame is None:
            break
        delta_time = max(0.001, now - previous_time)
        has_hand = _process_frame(session, frame, now, delta_time, hands, face, calibrate_requested, calibration_started_now)
        previous_time = now
        last_status, last_heartbeat = _emit_status(session, has_hand, now, last_status, last_heartbeat)
        if time.monotonic() - now < 0.001:
            time.sleep(0.001)


def run() -> int:
    clear_command()
    camera = initialize_camera()
    if camera is None:
        print("ERROR: No working camera detected.", file=sys.stderr)
        return 1
    hands = None
    face = None
    session = _create_session()
    initial_profile = session.profile_name
    initial_calibration = session.calibration.as_dict()
    exit_code = 0
    try:
        hands = create_hand_detector(config.MIN_DETECTION_CONFIDENCE, config.MIN_TRACKING_CONFIDENCE)
        if config.ENABLE_GAZE:
            face = create_face_tracker()
            print("Gaze tracking enabled. Mouse control from gaze remains disabled until calibration.")
        state_label = "ENABLED" if session.controller.enabled else "DISABLED"
        print(f"Advanced hand mouse controller running without camera preview (mouse control: {state_label}).")
        print(
            "Hotkeys: Ctrl+Alt+Shift+F6=precision, F8=toggle, P=painting, F9=stop, C=calibrate, Q=quit."
        )
        _run_loop(session, camera, hands, face)
    except pyautogui.FailSafeException:
        print("Emergency stop: PyAutoGUI fail-safe activated.")
    except KeyboardInterrupt:
        print("Stopped by Ctrl+C.")
    except Exception as error:
        exit_code = 1
        traceback.print_exc(file=sys.stderr)
        print(f"ERROR: Unexpected error: {error}", file=sys.stderr)
    finally:
        cleanup(camera, hands, face, session.controller)
        session.security.logger.close()
        current_calibration = session.calibration.as_dict()
        if session.profile_name != initial_profile or current_calibration != initial_calibration:
            settings = load_settings()
            settings["profile"] = session.profile_name
            settings["calibration"] = current_calibration
            save_settings(settings)
        print("Camera released. MediaPipe closed. Camera preview was never created.")
    return exit_code


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
