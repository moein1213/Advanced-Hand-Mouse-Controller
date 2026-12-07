from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import config
from face_tracker import close_face_tracker, create_face_tracker, extract_gaze_features
from gestures import GestureEngine
from hand import (
    Calibration,
    ControllerState,
    RuntimeSession,
    _apply_global_command,
    _create_session,
    _edge_warp_target,
    _handle_two_hand_zoom,
    _process_painting_frame,
    _process_pointer_frame,
    _select_hand_states,
    apply_gesture_action,
    orient_cursor_delta,
    resolve_cursor_filter_params,
)
from hand_tracker import create_hand_detector, get_hand_observations, get_hand_state
from one_euro import OneEuroFilter, OneEuroPointFilter
from profiles import DEFAULT_PROFILES
from security_logger import SecurityLogger
from smoother import ExponentialSmoother
from zoom import TwoHandZoom


class _FakeController:
    def __init__(self) -> None:
        self.enabled = True
        self.screen_width = 1920
        self.screen_height = 1080
        self.calls: list[str] = []

    def disable(self) -> None:
        self.enabled = False
        self.calls.append("disable")

    def release_drag(self) -> None:
        self.calls.append("release_drag")

    def left_click(self) -> bool:
        self.calls.append("left_click")
        return True

    def right_click(self) -> bool:
        self.calls.append("right_click")
        return True

    def clamp(self, x: float, y: float) -> tuple[int, int]:
        margin = 8
        return (
            max(margin, min(self.screen_width - 1 - margin, round(x))),
            max(margin, min(self.screen_height - 1 - margin, round(y))),
        )

    def move_relative(self, delta_x: float, delta_y: float) -> tuple[int, int] | None:
        self.calls.append(f"move_relative:{delta_x:.2f},{delta_y:.2f}")
        return (100, 100)

    def scroll(self, amount: int) -> bool:
        self.calls.append(f"scroll:{amount}")
        return True

    def zoom(self, direction: int) -> bool:
        self.calls.append(f"zoom:{direction}")
        return True


class InteractionTests(unittest.TestCase):
    def test_cursor_direction_is_direct_on_both_axes(self) -> None:
        self.assertEqual(orient_cursor_delta(10.0, 0.0), (10.0, 0.0))
        self.assertEqual(orient_cursor_delta(-10.0, 0.0), (-10.0, 0.0))
        self.assertEqual(orient_cursor_delta(0.0, 10.0), (0.0, 10.0))
        self.assertEqual(orient_cursor_delta(0.0, -10.0), (0.0, -10.0))

    def test_one_euro_converges_without_overshoot(self) -> None:
        filter_ = OneEuroFilter()
        values = [filter_.update(0.0, 0.0)]
        values.extend(filter_.update(1.0, index * 0.016) for index in range(1, 20))
        self.assertTrue(all(0.0 <= value <= 1.0 for value in values))
        self.assertGreater(values[-1], values[0])

    def test_pinch_requires_stability(self) -> None:
        engine = GestureEngine()
        state = {"has_hand": True, "index_extended": True, "middle_extended": True, "right_click": False, "pinch_distance": 0.3}
        self.assertEqual(engine.update(state, (0.5, 0.5), 0.0), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(state, (0.5, 0.5), 0.05), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(state, (0.5, 0.5), 0.2), "LEFT_GESTURE_DETECTED")
        released = dict(state, pinch_distance=0.7)
        self.assertEqual(engine.update(released, (0.5, 0.5), 0.4), "LEFT_CLICK")

    def test_zoom_has_threshold_and_direction(self) -> None:
        zoom = TwoHandZoom(threshold=0.01, cooldown=0.0)
        self.assertIsNone(zoom.update(0.3, 0.0))
        self.assertIsNone(zoom.update(0.305, 0.1))
        self.assertEqual(zoom.update(0.33, 0.2), "ZOOM_IN")
        self.assertEqual(zoom.update(0.2, 0.3), "ZOOM_OUT")

    def test_drag_state_stays_active_until_pinch_release(self) -> None:
        engine = GestureEngine()
        pinch = {"has_hand": True, "index_extended": True, "middle_extended": True, "right_click": False, "pinch_distance": 0.30}
        actions = [engine.update(pinch, (0.20 + index * 0.02, 0.30), index * 0.10) for index in range(8)]
        self.assertIn("START_DRAG", actions)
        self.assertTrue(engine.dragging)
        release = dict(pinch, pinch_distance=0.70)
        self.assertEqual(engine.update(release, (0.40, 0.30), 1.0), "RELEASE_DRAG")
        self.assertFalse(engine.dragging)

    def test_right_click_fires_once_on_release(self) -> None:
        engine = GestureEngine()
        right = {"has_hand": True, "index_extended": True, "middle_extended": True, "right_click": True, "pinch_distance": 1.0}
        self.assertEqual(engine.update(right, (0.5, 0.5), 0.0), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(right, (0.5, 0.5), 0.05), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(right, (0.5, 0.5), 0.20), "RIGHT_GESTURE_DETECTED")
        self.assertTrue(engine.active)
        self.assertEqual(engine.update(right, (0.5, 0.5), 0.40), "RIGHT_GESTURE_HOLD")
        self.assertTrue(engine.active)
        released = dict(right, right_click=False)
        self.assertEqual(engine.update(released, (0.5, 0.5), 0.50), "RIGHT_CLICK")
        self.assertFalse(engine.active)
        self.assertIsNone(engine.update(released, (0.5, 0.5), 0.60))

    def test_aborted_stabilization_resets_on_release(self) -> None:
        engine = GestureEngine()
        right = {"has_hand": True, "index_extended": True, "middle_extended": True, "right_click": True, "pinch_distance": 1.0}
        self.assertEqual(engine.update(right, (0.5, 0.5), 0.0), "GESTURE_STABILIZING")
        self.assertTrue(engine.active)
        released = dict(right, right_click=False)
        self.assertIsNone(engine.update(released, (0.5, 0.5), 0.05))
        self.assertFalse(engine.active)
        self.assertEqual(engine.gesture_frames, 0)

    def test_face_tracker_ratios_remain_bounded_for_level_eyes(self) -> None:
        landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(478)]
        landmarks[33] = SimpleNamespace(x=0.30, y=0.40, z=0.0)
        landmarks[133] = SimpleNamespace(x=0.40, y=0.40, z=0.0)
        landmarks[362] = SimpleNamespace(x=0.60, y=0.40, z=0.0)
        landmarks[263] = SimpleNamespace(x=0.70, y=0.40, z=0.0)
        for index in (474, 475, 476, 477):
            landmarks[index] = SimpleNamespace(x=0.35, y=0.40, z=0.0)
        for index in (469, 470, 471, 472):
            landmarks[index] = SimpleNamespace(x=0.65, y=0.40, z=0.0)
        results = SimpleNamespace(multi_face_landmarks=[SimpleNamespace(landmark=landmarks)])
        features = extract_gaze_features(results)
        self.assertIsNotNone(features)
        self.assertAlmostEqual(features[0], 0.5, places=5)
        self.assertAlmostEqual(features[1], 0.0, places=5)
        self.assertAlmostEqual(features[2], 0.5, places=5)
        self.assertAlmostEqual(features[3], 0.0, places=5)

    def test_empty_hand_state_contains_all_shape_keys(self) -> None:
        state = get_hand_state(SimpleNamespace(multi_hand_landmarks=None))
        self.assertFalse(state["has_hand"])
        for key in ("index_extended", "middle_extended", "right_click", "pinch", "open_palm", "fist", "point", "two_hands"):
            self.assertIn(key, state)
        self.assertEqual(state["pinch_distance"], 1.0)

    def test_gesture_dispatch_and_runtime_commands(self) -> None:
        controller = _FakeController()
        apply_gesture_action("LEFT_CLICK", controller)
        apply_gesture_action("RIGHT_CLICK", controller)
        apply_gesture_action("ZOOM_IN", controller)
        self.assertEqual(controller.calls, ["left_click", "right_click", "zoom:1"])

        session = RuntimeSession(
            controller=controller,
            security=SimpleNamespace(unlocked=True),
            profile_name="DEFAULT",
            profile=DEFAULT_PROFILES["DEFAULT"],
            smoother=ExponentialSmoother(0.25, 1.0),
        )
        self.assertEqual(_apply_global_command(session, "PRECISION"), (False, False, False))
        self.assertTrue(session.precision)
        self.assertEqual(_apply_global_command(session, "TOGGLE"), (False, False, False))
        self.assertFalse(controller.enabled)
        self.assertEqual(_apply_global_command(session, "CALIBRATE"), (False, True, True))
        self.assertEqual(_apply_global_command(session, "QUIT"), (True, False, False))

    def test_select_hand_states_handles_empty_and_two_hands(self) -> None:
        right, left, state = _select_hand_states({})
        self.assertIsNone(right)
        self.assertIsNone(left)
        self.assertFalse(state["has_hand"])

        r_obs = {"has_hand": True, "position": (0.7, 0.5)}
        l_obs = {"has_hand": True, "position": (0.2, 0.5)}
        right, left, state = _select_hand_states({"right": r_obs, "left": l_obs})
        self.assertIs(right, r_obs)
        self.assertIs(left, l_obs)
        self.assertIs(state, r_obs)

    def test_mediapipe_detectors_initialize_and_close_cleanly(self) -> None:
        hands = create_hand_detector(0.5, 0.5)
        try:
            self.assertIsNotNone(hands)
        finally:
            hands.close()
        face = create_face_tracker()
        try:
            self.assertIsNotNone(face)
        finally:
            close_face_tracker(face)

    def test_double_click_and_right_click_cooldown(self) -> None:
        engine = GestureEngine()
        pinch = {"has_hand": True, "index_extended": True, "middle_extended": True, "right_click": False, "pinch_distance": 0.30}
        released = dict(pinch, pinch_distance=0.70)
        for t in (0.00, 0.05, 0.20):
            engine.update(pinch, (0.5, 0.5), t)
        self.assertEqual(engine.update(released, (0.5, 0.5), 0.35), "LEFT_CLICK")
        for t in (0.42, 0.45, 0.48):
            engine.update(pinch, (0.5, 0.5), t)
        self.assertEqual(engine.update(released, (0.5, 0.5), 0.62), "DOUBLE_LEFT_CLICK")
        self.assertEqual(engine.update(pinch, (0.5, 0.5), 0.65), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(pinch, (0.5, 0.5), 0.68), "GESTURE_STABILIZING")
        self.assertEqual(engine.update(pinch, (0.5, 0.5), 0.70), "COOLDOWN")

    def test_calibration_rejects_degenerate_area_and_preserves_bounds(self) -> None:
        cal = Calibration(active_left=0.15, active_right=0.85, active_top=0.20, active_bottom=0.80)
        for pt in ((0.5, 0.5), (0.51, 0.5), (0.51, 0.51), (0.5, 0.51)):
            accepted = cal.record(pt)
        self.assertFalse(accepted)
        self.assertEqual((cal.active_left, cal.active_right, cal.active_top, cal.active_bottom), (0.15, 0.85, 0.20, 0.80))

    def test_two_hand_zoom_releases_active_drag_and_pointer_idle_clears_anchor(self) -> None:
        controller = _FakeController()
        session = RuntimeSession(
            controller=controller,
            security=SimpleNamespace(unlocked=True),
            profile_name="DEFAULT",
            profile=DEFAULT_PROFILES["DEFAULT"],
            smoother=ExponentialSmoother(0.25, 1.0),
        )
        session.previous_point = (0.4, 0.4)
        _process_pointer_frame(session, {"has_hand": True, "index_extended": False, "right_click": False, "pinch": False, "pinch_distance": 1.0}, (0.6, 0.6), 0.03, 1.0)
        self.assertIsNone(session.previous_point)
        self.assertEqual(session.state, ControllerState.NO_HAND)

        session.gestures.dragging = True
        _handle_two_hand_zoom(session, SimpleNamespace(multi_hand_landmarks=None), 2.0)
        self.assertFalse(session.gestures.dragging)
        self.assertIn("release_drag", controller.calls)

    def test_get_hand_observations_preserves_two_hands_with_duplicate_label(self) -> None:
        lm_a = [SimpleNamespace(x=0.3, y=0.5, z=0.0) for _ in range(21)]
        lm_a[9] = SimpleNamespace(x=0.3, y=0.3, z=0.0)
        lm_b = [SimpleNamespace(x=0.7, y=0.5, z=0.0) for _ in range(21)]
        lm_b[9] = SimpleNamespace(x=0.7, y=0.3, z=0.0)
        classification = SimpleNamespace(classification=[SimpleNamespace(label="Left")])
        results = SimpleNamespace(
            multi_hand_landmarks=[SimpleNamespace(landmark=lm_a), SimpleNamespace(landmark=lm_b)],
            multi_handedness=[classification, classification],
        )
        observations = get_hand_observations(results, mirrored=True)
        self.assertEqual(set(observations.keys()), {"right", "left"})

    def test_stabilizer_strength_maps_monotonically_to_one_euro_filter(self) -> None:
        default_params = resolve_cursor_filter_params(config.PAINTING_STABILIZER_STRENGTH)
        self.assertEqual(default_params, (config.FILTER_MIN_CUTOFF, config.FILTER_BETA))

        weak_cutoff, weak_beta = resolve_cursor_filter_params(0)
        strong_cutoff, strong_beta = resolve_cursor_filter_params(100)
        self.assertGreater(weak_cutoff, default_params[0])
        self.assertGreater(weak_beta, default_params[1])
        self.assertLess(strong_cutoff, default_params[0])
        self.assertLess(strong_beta, default_params[1])
        self.assertGreater(strong_cutoff, 0.0)
        self.assertGreaterEqual(strong_beta, 0.0)

        for invalid in (-5, 150, "bad", None, True, math.nan, math.inf):
            self.assertEqual(resolve_cursor_filter_params(invalid), default_params)

    def test_create_session_applies_stabilizer_strength_from_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            sec_log = Path(tmpdir) / "security.log"
            for strength in (0, 75, 100):
                expected_cutoff, expected_beta = resolve_cursor_filter_params(strength)
                with (
                    mock.patch("hand.load_settings", return_value={"profile": "DEFAULT", "stabilizer_strength": strength}),
                    mock.patch("hand.MouseController", return_value=_FakeController()),
                    mock.patch("hand.SecurityLogger", side_effect=lambda: SecurityLogger(sec_log)),
                ):
                    session = _create_session()
                try:
                    self.assertAlmostEqual(session.cursor_filter.x.min_cutoff, expected_cutoff, places=6)
                    self.assertAlmostEqual(session.cursor_filter.x.beta, expected_beta, places=6)
                    self.assertAlmostEqual(session.cursor_filter.y.min_cutoff, expected_cutoff, places=6)
                    self.assertAlmostEqual(session.cursor_filter.y.beta, expected_beta, places=6)
                finally:
                    session.security.logger.close()

    def test_pointer_idle_clears_swipe_history_and_edge_warp_clamps_axis(self) -> None:
        controller = _FakeController()
        session = RuntimeSession(
            controller=controller,
            security=SimpleNamespace(unlocked=True),
            profile_name="DEFAULT",
            profile=DEFAULT_PROFILES["DEFAULT"],
            smoother=ExponentialSmoother(0.25, 1.0),
        )
        palm = {"has_hand": True, "open_palm": True, "index_extended": True, "right_click": False, "pinch": False, "pinch_distance": 1.0}
        idle = {"has_hand": True, "open_palm": False, "index_extended": False, "right_click": False, "pinch": False, "pinch_distance": 1.0}
        _process_pointer_frame(session, palm, (0.5, 0.2), 0.03, 0.00)
        _process_pointer_frame(session, palm, (0.5, 0.21), 0.03, 0.03)
        _process_pointer_frame(session, idle, (0.5, 0.8), 0.03, 0.06)
        self.assertIsNone(session.gestures.position_history)
        _process_pointer_frame(session, palm, (0.5, 0.8), 0.03, 0.09)
        _process_pointer_frame(session, palm, (0.5, 0.8), 0.03, 0.12)
        self.assertFalse(any(call.startswith("scroll:") for call in controller.calls))

        engine = GestureEngine()
        for idx, y in enumerate((0.2, 0.21, 0.22)):
            self.assertIsNone(engine.update_swipe((0.5, y), idx * 0.03))
        self.assertIsNone(engine.update_swipe((0.5, 0.8), 1.5))

        with mock.patch("hand.pyautogui.position", return_value=(0, 0)):
            target = _edge_warp_target(controller, (0.10, 0.50), Calibration())
        self.assertEqual(target, (1911, 8))

    def test_painting_frame_uses_cursor_filter_and_resets_on_release(self) -> None:
        controller = _FakeController()
        cutoff, beta = resolve_cursor_filter_params(100)
        session = RuntimeSession(
            controller=controller,
            security=SimpleNamespace(unlocked=True),
            profile_name="DEFAULT",
            profile=DEFAULT_PROFILES["DEFAULT"],
            smoother=ExponentialSmoother(0.25, 1.0),
            cursor_filter=OneEuroPointFilter(cutoff, beta, config.FILTER_DERIVATIVE_CUTOFF),
            painting_mode=True,
        )
        pinch = {"pinch_distance": 0.25}
        _process_painting_frame(session, (0.20, 0.20), pinch, 0.00)
        _process_painting_frame(session, (0.20, 0.20), pinch, 0.02)
        _process_painting_frame(session, (0.20, 0.20), pinch, 0.04)
        _process_painting_frame(session, (0.80, 0.80), pinch, 0.06)
        self.assertIsNotNone(session.painting_engine.active)
        last_pt = session.painting_engine.active.points[-1]
        self.assertTrue(0.20 < last_pt.x < 0.80)
        self.assertTrue(0.20 < last_pt.y < 0.80)

        _process_painting_frame(session, (0.80, 0.80), {"pinch_distance": 0.80}, 0.08)
        self.assertIsNone(session.painting_engine.active)
        self.assertEqual(len(session.painting_engine.strokes), 1)
        self.assertIsNone(session.cursor_filter.x._value)


if __name__ == "__main__":
    unittest.main()
