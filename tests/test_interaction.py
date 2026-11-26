from __future__ import annotations

from types import SimpleNamespace
import unittest

from face_tracker import extract_gaze_features
from gestures import GestureEngine
from hand import orient_cursor_delta
from hand_tracker import get_hand_state
from one_euro import OneEuroFilter
from zoom import TwoHandZoom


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


if __name__ == "__main__":
    unittest.main()
