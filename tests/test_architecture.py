from __future__ import annotations

import ast
import os
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import global_commands
import launcher
import mp_runtime
import startup
from camera_controller import CameraController
from commands import Command, Priority
from input_arbitrator import InputArbitrator
from input_queue import InputQueue
from modes import Mode, ModeManager
from painting import Brush, PaintingEngine, StrokePoint
from settings_manager import SettingsManager


class ArchitectureTests(unittest.TestCase):
    def test_queue_emergency_clears_pending_commands(self) -> None:
        queue = InputQueue()
        queue.put(Command("MOVE", "hand", hand="right"))
        queue.put(Command("EMERGENCY_STOP", "keyboard", priority=Priority.EMERGENCY_STOP))
        self.assertEqual(len(queue), 1)
        self.assertTrue(queue.get().is_emergency)

    def test_arbitrator_has_single_owner(self) -> None:
        arbitrator = InputArbitrator()
        self.assertTrue(arbitrator.accept(Command("PAINT", "hand", hand="right"), 0.0))
        self.assertFalse(arbitrator.accept(Command("CAMERA", "hand", hand="left"), 0.01))
        self.assertTrue(arbitrator.accept(Command("RELEASE", "hand", hand="right"), 0.02))

    def test_modes_enforce_hand_ownership(self) -> None:
        modes = ModeManager()
        self.assertTrue(modes.can_use("right", "painting"))
        self.assertFalse(modes.can_use("left", "painting"))
        modes.set_mode(Mode.CAMERA)
        self.assertTrue(modes.can_use("left", "camera"))
        self.assertFalse(modes.can_use("right", "camera"))
        modes.set_mode(Mode.TWO_HAND)
        self.assertTrue(modes.can_use("right", "zoom"))
        self.assertFalse(modes.can_use("right", "painting"))

    def test_painting_stroke_undo_redo(self) -> None:
        engine = PaintingEngine()
        point = StrokePoint(0.1, 0.2, 0.0, 1.0, 0.5, 0.0)
        engine.begin(point, Brush())
        engine.append(StrokePoint(0.2, 0.3, 0.0, 1.1, 0.6, 0.2))
        engine.end()
        self.assertEqual(len(engine.strokes), 1)
        engine.undo()
        self.assertEqual(len(engine.strokes), 0)
        engine.redo()
        self.assertEqual(len(engine.strokes), 1)

    def test_settings_snapshot_restore_and_validation(self) -> None:
        manager = SettingsManager({"cursor_speed": 1.0})
        manager.snapshot()
        manager.update({"cursor_speed": 2.0})
        manager.restore()
        self.assertEqual(manager.values["cursor_speed"], 1.0)
        with self.assertRaises(ValueError):
            manager.update({"stabilizer_strength": 101})

    def test_camera_adapter_is_left_hand_intent_only(self) -> None:
        command = CameraController(speed=2.0).from_left_hand(0.5, -0.5)
        self.assertEqual(command.forward, 1.0)
        self.assertEqual(command.strafe, 1.0)

    def test_global_commands_clear_removes_stale_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            command_path = Path(tmpdir) / ".hand_command"
            with mock.patch.object(global_commands, "COMMAND_PATH", command_path):
                global_commands.send_command("QUIT")
                self.assertTrue(command_path.exists())
                global_commands.clear_command()
                self.assertFalse(command_path.exists())
                self.assertIsNone(global_commands.read_command())

    def test_startup_fails_safely_when_appdata_missing(self) -> None:
        with mock.patch.dict(os.environ, {"APPDATA": ""}, clear=False):
            self.assertFalse(startup.set_startup_enabled(True))
            self.assertFalse(startup.is_startup_enabled())

    def test_launcher_reads_last_non_empty_log_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "hand.log"
            log_path.write_text("line one\n\nAttributeError: missing cv2\n\n", encoding="utf-8")
            self.assertEqual(launcher._read_last_log_line(log_path), "AttributeError: missing cv2")
            self.assertEqual(launcher._read_last_log_line(Path(tmpdir) / "missing.log"), "")
            log_path.write_text(
                "===== 2026-12-06T01:00:00 hand.py started =====\n"
                "ERROR: Stale earlier error\n"
                "===== 2026-12-07T01:00:00 hand.py started =====\n"
                "ModuleNotFoundError: No module named 'cv2'\n",
                encoding="utf-8",
            )
            self.assertEqual(launcher._read_error_summary(log_path), "ModuleNotFoundError: No module named 'cv2'")

    def test_mp_runtime_falls_back_to_ascii_public_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            public_dir = Path(tmpdir)
            with (
                mock.patch("mp_runtime.tempfile.gettempdir", return_value="C:\\Users\\معین\\Temp"),
                mock.patch.dict(
                    os.environ,
                    {"LOCALAPPDATA": "C:\\Users\\معین\\AppData\\Local", "PUBLIC": str(public_dir)},
                    clear=False,
                ),
            ):
                resolved = mp_runtime.resolve_ascii_base_dir()
                self.assertEqual(resolved, public_dir)

    def test_core_modules_respect_dependency_rule(self) -> None:
        root = Path(__file__).resolve().parent.parent
        forbidden = {"cv2", "mediapipe", "pyautogui", "hand", "launcher"}
        pure_modules = (
            "acceleration.py",
            "app_metadata.py",
            "auth_module.py",
            "camera_controller.py",
            "commands.py",
            "external_links.py",
            "gestures.py",
            "hand_features.py",
            "input_arbitrator.py",
            "input_queue.py",
            "key_manager.py",
            "liveness.py",
            "localization.py",
            "modes.py",
            "one_euro.py",
            "painting.py",
            "preflight.py",
            "presence.py",
            "profiles.py",
            "security_logger.py",
            "security_manager.py",
            "security_state.py",
            "settings.py",
            "settings_manager.py",
            "smoother.py",
            "ui_theme.py",
            "zoom.py",
        )
        for name in pure_modules:
            tree = ast.parse((root / name).read_text(encoding="utf-8"))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertTrue(
                imported.isdisjoint(forbidden),
                f"{name} violates Dependency Rule by importing {sorted(imported & forbidden)}",
            )

    def test_cyclomatic_complexity_stays_bounded(self) -> None:
        root = Path(__file__).resolve().parent.parent

        def cyclomatic(fn_node: ast.AST) -> int:
            branches = 1
            for node in ast.walk(fn_node):
                if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.ExceptHandler, ast.IfExp, ast.With, ast.AsyncWith)):
                    branches += 1
                elif isinstance(node, ast.BoolOp):
                    branches += len(node.values) - 1
                elif isinstance(node, ast.comprehension):
                    branches += 1 + len(node.ifs)
            return branches

        paths = list(sorted(root.glob("*.py"))) + list(sorted((root / "scripts").glob("*.py")))
        for path in paths:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cc = cyclomatic(node)
                    self.assertLessEqual(cc, 10, f"{path.name}:{node.name} has cyclomatic complexity {cc} > 10")

    def test_pyproject_packages_all_runtime_modules_and_excludes_tests(self) -> None:
        root = Path(__file__).resolve().parent.parent
        pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        declared = set(pyproject["tool"]["setuptools"]["py-modules"])
        expected = {path.stem for path in root.glob("*.py")}
        self.assertEqual(declared, expected)
        self.assertNotIn("tests", declared)

    def test_launcher_cli_help_and_startup_exit_codes(self) -> None:
        self.assertEqual(launcher._handle_cli_flag(["launcher.py", "--help"]), 0)
        with mock.patch.dict(os.environ, {"APPDATA": ""}, clear=False):
            self.assertEqual(launcher._handle_cli_flag(["launcher.py", "--install-startup"]), 1)
            self.assertEqual(launcher._handle_cli_flag(["launcher.py", "--remove-startup"]), 0)
        with (
            mock.patch("launcher.set_startup_enabled", return_value=False),
            mock.patch("launcher.is_startup_enabled", return_value=True),
        ):
            self.assertEqual(launcher._handle_cli_flag(["launcher.py", "--remove-startup"]), 1)


if __name__ == "__main__":
    unittest.main()
