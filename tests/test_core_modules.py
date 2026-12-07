from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import settings
from acceleration import calculate_acceleration, calculate_velocity, movement_gain
from hand_features import hand_shape, normalized_landmarks, swipe_direction
from hotkeys import virtual_key
from one_euro import OneEuroFilter, OneEuroPointFilter
from profiles import DEFAULT_PROFILES, profiles_from_dict, profiles_to_dict
from settings_manager import SettingsManager
from smoother import ExponentialSmoother


class CoreModuleTests(unittest.TestCase):
    def test_velocity_and_acceleration_curve(self) -> None:
        self.assertEqual(calculate_velocity(None, (0.5, 0.5), 0.1), 0.0)
        self.assertEqual(calculate_velocity((0.0, 0.0), (0.3, 0.4), 1.0), 0.5)
        self.assertEqual(calculate_acceleration(0.01, 0.02, 0.10, 0.8, 1.5, 2.5), 0.8)
        self.assertEqual(calculate_acceleration(0.20, 0.02, 0.10, 0.8, 1.5, 2.5), 2.5)
        mid = calculate_acceleration(0.06, 0.02, 0.10, 0.8, 1.5, 2.5)
        self.assertAlmostEqual(mid, 1.5, places=5)
        cfg = SimpleNamespace(
            base_mouse_gain=2.0,
            slow_threshold=0.02,
            fast_threshold=0.10,
            slow_acceleration=0.5,
            normal_acceleration=1.0,
            fast_acceleration=2.0,
        )
        self.assertEqual(movement_gain(0.20, cfg), 4.0)

    def test_exponential_smoother_dead_zone_and_reset(self) -> None:
        smoother = ExponentialSmoother(alpha=0.5, dead_zone_pixels=5.0)
        self.assertEqual(smoother.update_delta(2.0, 2.0), (0, 0))
        self.assertEqual(smoother.update_delta(10.0, 0.0), (5, 0))
        smoother.reset()
        self.assertEqual(smoother.update(100.0, 200.0), (100, 200))
        with self.assertRaises(ValueError):
            smoother.update(math.nan, 0.0)

    def test_one_euro_point_filter_reset_and_validation(self) -> None:
        point_filter = OneEuroPointFilter()
        self.assertEqual(point_filter.update((0.2, 0.3), 1.0), (0.2, 0.3))
        moved = point_filter.update((0.8, 0.9), 1.02)
        self.assertTrue(0.2 < moved[0] < 0.8)
        self.assertTrue(0.3 < moved[1] < 0.9)
        point_filter.reset()
        self.assertEqual(point_filter.update((0.1, 0.1), 2.0), (0.1, 0.1))
        with self.assertRaises(ValueError):
            OneEuroFilter(min_cutoff=math.nan)
        with self.assertRaises(ValueError):
            point_filter.update((math.inf, 0.1), 2.1)

    def test_hand_features_normalization_and_swipe(self) -> None:
        landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
        landmarks[9] = SimpleNamespace(x=0.5, y=0.3, z=0.0)
        landmarks[4] = SimpleNamespace(x=0.52, y=0.35, z=0.0)
        landmarks[8] = SimpleNamespace(x=0.53, y=0.35, z=0.0)
        landmarks[6] = SimpleNamespace(x=0.52, y=0.45, z=0.0)
        norm = normalized_landmarks(landmarks)
        self.assertEqual(len(norm), 63)
        shape = hand_shape(landmarks, pinch_start_threshold=0.42)
        self.assertTrue(shape["pinch"])
        self.assertEqual(swipe_direction([(0.5, 0.8), (0.5, 0.6), (0.5, 0.4), (0.5, 0.2)]), "SWIPE_UP")
        self.assertIsNone(swipe_direction([(0.5, 0.5), (0.5, 0.51)]))

    def test_profiles_validation_and_settings_defensive_loading(self) -> None:
        encoded = profiles_to_dict(DEFAULT_PROFILES)
        corrupted = dict(encoded)
        corrupted["DEFAULT"] = {"base_mouse_gain": -5.0, "smoothing_alpha": 0.0, "acceleration_scale": "bad"}
        decoded = profiles_from_dict(corrupted)
        self.assertEqual(decoded["DEFAULT"].base_mouse_gain, DEFAULT_PROFILES["DEFAULT"].base_mouse_gain)
        self.assertEqual(decoded["DEFAULT"].smoothing_alpha, DEFAULT_PROFILES["DEFAULT"].smoothing_alpha)
        self.assertEqual(decoded["DEFAULT"].acceleration_scale, DEFAULT_PROFILES["DEFAULT"].acceleration_scale)

        with tempfile.TemporaryDirectory() as tmpdir:
            settings_path = Path(tmpdir) / "settings.json"
            with mock.patch.object(settings, "SETTINGS_PATH", settings_path):
                settings_path.write_text("[1, 2, 3]", encoding="utf-8")
                fallback = settings.load_settings()
                self.assertEqual(fallback["profile"], "DEFAULT")
                settings.save_settings({"profile": "DEFAULT", "profiles": encoded})
                settings.save_settings({"profile": "CODING", "profiles": encoded})
                self.assertTrue(settings_path.with_suffix(".json.bak").exists())
                loaded = settings.load_settings()
                self.assertEqual(loaded["profile"], "CODING")
                self.assertEqual(json.loads(settings_path.with_suffix(".json.bak").read_text("utf-8"))["profile"], "DEFAULT")
                with self.assertRaises(ValueError):
                    settings.save_settings({"bad": math.nan})

    def test_settings_manager_rejects_invalid_painting_and_nan(self) -> None:
        manager = SettingsManager({"cursor_speed": 1.0, "painting": {"brush_size": 10.0, "opacity": 0.8}})
        with self.assertRaises(ValueError):
            manager.update({"cursor_speed": math.nan})
        with self.assertRaises(ValueError):
            manager.update({"painting": {"brush_size": 0, "opacity": 0.5}})
        with self.assertRaises(ValueError):
            manager.update({"painting": {"brush_size": 5, "opacity": 1.5}})

    def test_settings_manager_rejects_boolean_numeric_fields(self) -> None:
        manager = SettingsManager({"cursor_speed": 1.0, "stabilizer_strength": 75})
        for payload in (
            {"cursor_speed": True},
            {"stabilizer_strength": False},
            {"painting": {"brush_size": True, "opacity": 0.5}},
            {"painting": {"brush_size": 5.0, "opacity": True}},
        ):
            with self.assertRaises(ValueError):
                manager.update(payload)

    def test_virtual_key_resolution(self) -> None:
        self.assertEqual(virtual_key("f"), 0x46)
        self.assertEqual(virtual_key("f8"), 0x77)
        self.assertEqual(virtual_key("f24"), 0x87)
        self.assertIsNone(virtual_key("invalid_key"))


if __name__ == "__main__":
    unittest.main()
