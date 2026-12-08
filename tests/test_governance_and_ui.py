from __future__ import annotations

import logging
import tempfile
import tkinter as tk
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import app_metadata
import external_links
import localization
import preflight
import settings
import settings_ui
from ui_theme import DEFAULT_THEME, contrast_ratio


ROOT = Path(__file__).resolve().parent.parent


class GovernanceAndMetadataTests(unittest.TestCase):
    def test_license_and_codeowners_declare_creator_ownership(self) -> None:
        license_lines = (ROOT / "LICENSE").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any("Copyright (c) 2026 Moein Eshaghian" in line for line in license_lines[:5]))

        codeowners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8")
        self.assertIn("* @moein1213", codeowners)

    def test_pyproject_and_version_info_match_creator_metadata(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = pyproject["project"]
        self.assertEqual(project["version"], app_metadata.APP_VERSION)
        self.assertEqual(project["authors"][0]["name"], app_metadata.AUTHOR_NAME)
        self.assertEqual(project["maintainers"][0]["name"], app_metadata.AUTHOR_NAME)
        self.assertEqual(project["urls"]["Repository"], app_metadata.REPOSITORY_URL)

        meta = pyproject["tool"]["hand_mouse"]["metadata"]
        self.assertEqual(meta["company"], app_metadata.COMPANY)
        self.assertEqual(meta["publisher"], app_metadata.PUBLISHER)
        self.assertEqual(meta["copyright"], app_metadata.COPYRIGHT)

        version_info = (ROOT / "assets" / "version_info.txt").read_text(encoding="utf-8")
        self.assertIn("Moein Eshaghian", version_info)
        self.assertIn("Copyright © 2026 Moein Eshaghian", version_info)
        self.assertIn(app_metadata.REPOSITORY_URL, version_info)

    def test_contributing_and_docs_preserve_governance_rules(self) -> None:
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("Governance & Attribution", contributing)
        self.assertIn("Fork -> Feature Branch -> Pull Request", contributing)
        self.assertIn("Moein Eshaghian", contributing)


class ExternalUrlSecurityTests(unittest.TestCase):
    def test_url_allowlist_accepts_trusted_https_hosts_only(self) -> None:
        trusted = (
            "https://github.com/moein1213",
            "https://www.github.com/moein1213/Advanced-Hand-Mouse-Controller",
            "https://linkedin.com/in/example",
            app_metadata.LINKEDIN_URL,
        )
        for url in trusted:
            self.assertTrue(external_links.is_allowed_external_url(url), f"Expected allow for {url}")
            self.assertTrue(external_links.IsAllowedExternalUrl(url))

    def test_url_allowlist_rejects_insecure_schemes_and_lookalikes(self) -> None:
        rejected = (
            "",
            "   ",
            "http://github.com/moein1213",
            "file:///C:/Windows/System32/calc.exe",
            "javascript:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "https://github.com.evil.com/moein1213",
            "https://evilgithub.com/moein1213",
            "https://github.com@evil.com/moein1213",
            "https://gist.github.com/moein1213",
            "https://github.com:8443/moein1213",
            " https://github.com/moein1213",
            "https://github.com\\moein1213",
            "//github.com/moein1213",
            "https://github.com./moein1213",
            "https://github.com/\nmoein1213",
            "https://github.com/moein 1213",
            "https://github.com/moein\t1213",
        )
        for url in rejected:
            self.assertFalse(external_links.is_allowed_external_url(url), f"Expected block for {url!r}")

    def test_open_external_url_logs_and_reports_errors_without_swallowing(self) -> None:
        captured_errors: list[str] = []
        test_logger = logging.getLogger("test.external_links")

        def failing_opener(_url: str) -> bool:
            raise OSError("No browser registered")

        with self.assertLogs(test_logger, level="ERROR") as logs:
            ok = external_links.open_external_url(
                app_metadata.GITHUB_PROFILE_URL,
                opener=failing_opener,
                logger=test_logger,
                on_error=captured_errors.append,
                failure_message="Localized failure fallback",
            )
        self.assertFalse(ok)
        self.assertEqual(captured_errors, ["Localized failure fallback"])
        self.assertTrue(any("Failed to open external URL" in entry for entry in logs.output))

        called_with_bad = mock.Mock(return_value=True)
        blocked_errors: list[str] = []
        with self.assertLogs(test_logger, level="WARNING"):
            blocked_ok = external_links.open_external_url(
                "http://github.com/moein1213",
                opener=called_with_bad,
                logger=test_logger,
                on_error=blocked_errors.append,
                blocked_message="Blocked",
            )
        self.assertFalse(blocked_ok)
        called_with_bad.assert_not_called()
        self.assertEqual(blocked_errors, ["Blocked"])


class ThemeAndLocalizationTests(unittest.TestCase):
    def test_wcag_aa_contrast_passes_for_all_text_and_controls(self) -> None:
        text_pairs = (
            (DEFAULT_THEME.text_primary, DEFAULT_THEME.bg_surface),
            (DEFAULT_THEME.text_primary, DEFAULT_THEME.bg_canvas),
            (DEFAULT_THEME.text_secondary, DEFAULT_THEME.bg_surface),
            (DEFAULT_THEME.text_footer, DEFAULT_THEME.bg_footer),
            (DEFAULT_THEME.link_default, DEFAULT_THEME.bg_footer),
            (DEFAULT_THEME.link_hover, DEFAULT_THEME.bg_footer),
            (DEFAULT_THEME.link_default, DEFAULT_THEME.bg_surface),
            (DEFAULT_THEME.accent_text, DEFAULT_THEME.accent_primary),
            (DEFAULT_THEME.success_fg, DEFAULT_THEME.success_bg),
            (DEFAULT_THEME.warning_fg, DEFAULT_THEME.warning_bg),
            (DEFAULT_THEME.error_fg, DEFAULT_THEME.error_bg),
        )
        for fg, bg in text_pairs:
            self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, f"Text pair {fg}/{bg} failed WCAG AA 4.5:1")

        non_text_pairs = (
            (DEFAULT_THEME.focus_ring, DEFAULT_THEME.bg_footer),
            (DEFAULT_THEME.focus_ring, DEFAULT_THEME.bg_surface),
            (DEFAULT_THEME.border_input, DEFAULT_THEME.bg_surface),
        )
        for fg, bg in non_text_pairs:
            self.assertGreaterEqual(contrast_ratio(fg, bg), 3.0, f"Control pair {fg}/{bg} failed WCAG 3.0:1")

    def test_localization_has_full_key_parity_and_no_em_dash(self) -> None:
        expected_keys = localization.all_translation_keys()
        for spec in localization.SUPPORTED_LANGUAGES:
            catalog = localization.translation_dict(spec.code)
            self.assertEqual(set(catalog.keys()), expected_keys, f"Key mismatch for {spec.code}")
            for key, value in catalog.items():
                self.assertTrue(value.strip(), f"Empty translation {spec.code}.{key}")
                self.assertNotIn("\u2014", value, f"Forbidden em dash in {spec.code}.{key}")
        self.assertTrue(localization.get_language_spec("fa").rtl)
        self.assertTrue(localization.get_language_spec("ar").rtl)
        self.assertFalse(localization.get_language_spec("en").rtl)

    def test_preflight_checks_return_structured_items(self) -> None:
        checks = preflight.run_preflight_checks()
        keys = {item.key for item in checks}
        self.assertIn("python", keys)
        self.assertIn("ascii_bridge", keys)
        self.assertIn("settings", keys)
        self.assertIn("security", keys)


class SettingsUiAccessibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._tmp_settings = Path(self._tmpdir.name) / "settings.json"
        self._tmp_settings.write_text('{"profile": "DEFAULT", "language": "en"}', encoding="utf-8")
        self._patcher = mock.patch.object(settings, "SETTINGS_PATH", self._tmp_settings)
        self._patcher.start()
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self) -> None:
        try:
            self.root.update()
            self.root.destroy()
        except tk.TclError:
            pass
        self._patcher.stop()
        self._tmpdir.cleanup()

    def test_footer_attribution_link_accessibility_tooltip_and_ltr_isolation(self) -> None:
        opened_urls: list[str] = []
        app = settings_ui.SettingsApp(self.root, url_opener=lambda url: opened_urls.append(url) or True)
        self.root.deiconify()
        self.root.geometry("920x770+40+40")
        self.root.update_idletasks()
        self.root.update()

        prefix = app.footer_prefix_label.cget("text").strip("\u202A\u202C")
        link_text = app.footer_link_label.cget("text").strip("\u202A\u202C")
        self.assertEqual(prefix + link_text, "Advanced Hand Mouse Controller v1.0.0 \u2022 Created by Moein Eshaghian")
        self.assertEqual(link_text, "Moein Eshaghian")
        self.assertEqual(getattr(app.footer_link_label, "accessible_role"), "Link")
        self.assertIn("Moein Eshaghian", getattr(app.footer_link_label, "accessible_name"))
        self.assertIn(app_metadata.GITHUB_PROFILE_URL, getattr(app.footer_link_label, "accessible_name"))
        self.assertEqual(app.footer_link_label.cget("cursor"), "hand2")
        self.assertEqual(str(app.footer_link_label.cget("takefocus")), "1")
        self.assertEqual(app.footer_tooltip.text, app_metadata.GITHUB_PROFILE_URL)

        app._on_link_enter()
        self.assertIn("underline", str(app.footer_link_label.cget("font")))
        self.assertIsNotNone(app.footer_tooltip._tip_window)
        app._on_link_leave()
        self.assertNotIn("underline", str(app.footer_link_label.cget("font")))
        self.assertIsNone(app.footer_tooltip._tip_window)

        app.footer_link_label.focus_force()
        self.root.update()
        app.footer_link_label.event_generate("<Return>")
        app.footer_link_label.event_generate("<space>")
        self.root.update()
        self.assertEqual(opened_urls, [app_metadata.GITHUB_PROFILE_URL, app_metadata.GITHUB_PROFILE_URL])

        # Verify LTR isolation and zero horizontal overflow across every supported language.
        for spec in localization.SUPPORTED_LANGUAGES:
            app.set_language(spec.code)
            self.root.update_idletasks()
            self.assertLess(app.footer_prefix_label.winfo_x(), app.footer_link_label.winfo_x())
            self.assertLessEqual(
                app.footer_link_label.winfo_x() + app.footer_link_label.winfo_width(),
                self.root.winfo_width(),
            )

    def test_browser_launch_failure_shows_localized_fallback_in_every_language(self) -> None:
        errors: list[tuple[str, str]] = []
        app = settings_ui.SettingsApp(
            self.root,
            url_opener=lambda _url: False,
            error_presenter=lambda title, body: errors.append((title, body)),
        )
        for spec in localization.SUPPORTED_LANGUAGES:
            errors.clear()
            app.set_language(spec.code)
            with self.assertLogs(settings_ui._LOGGER, level="ERROR"):
                launched = app.open_creator_link(app_metadata.GITHUB_PROFILE_URL)
            self.assertFalse(launched)
            self.assertEqual(len(errors), 1)
            expected_title = localization.translate(spec.code, "external_link_error_title")
            expected_body = localization.translate(spec.code, "external_link_error_body", url=app_metadata.GITHUB_PROFILE_URL)
            self.assertEqual(errors[0], (expected_title, expected_body))

    def test_settings_save_reset_and_blocked_url_dialog(self) -> None:
        errors: list[tuple[str, str]] = []
        called_urls: list[str] = []
        app = settings_ui.SettingsApp(
            self.root,
            url_opener=lambda url: called_urls.append(url) or True,
            error_presenter=lambda title, body: errors.append((title, body)),
        )
        app.profile_var.set("PRECISION")
        app.cursor_speed_var.set(1.4)
        app.invert_x_var.set(True)
        with mock.patch("settings_ui.set_startup_enabled", return_value=True):
            self.assertTrue(app.save_settings_action())
        saved = settings.load_settings()
        self.assertEqual(saved["profile"], "PRECISION")
        self.assertEqual(saved["cursor_speed"], 1.4)
        self.assertTrue(saved["invert_cursor_x"])
        self.assertTrue(self._tmp_settings.with_suffix(".json.bak").exists())

        app.reset_defaults_action()
        self.assertEqual(app.profile_var.get(), "DEFAULT")
        self.assertFalse(app.invert_x_var.get())

        with self.assertLogs(settings_ui._LOGGER, level="WARNING"):
            blocked = app.open_creator_link("http://github.com/moein1213")
        self.assertFalse(blocked)
        self.assertEqual(called_urls, [])
        self.assertEqual(len(errors), 1)

    def test_minsize_zero_overflow_across_all_tabs_and_languages(self) -> None:
        app = settings_ui.SettingsApp(self.root, url_opener=lambda _url: True)
        self.root.deiconify()
        self.root.geometry("780x720+40+40")
        self.root.update_idletasks()
        self.root.update()

        def collect_overflows(container: tk.Misc, root_w: int, root_h: int, root_x: int, root_y: int) -> list[str]:
            overflows: list[str] = []
            for child in container.winfo_children():
                if isinstance(child, tk.Toplevel) or not child.winfo_ismapped():
                    continue
                x = child.winfo_rootx() - root_x
                y = child.winfo_rooty() - root_y
                w = child.winfo_width()
                h = child.winfo_height()
                if x < 0 or y < 0 or x + w > root_w + 1 or y + h > root_h + 1:
                    overflows.append(f"{type(child).__name__} bounds ({x},{y},{w},{h}) > ({root_w},{root_h})")
                if child.winfo_reqwidth() > w + 1 or child.winfo_reqheight() > h + 1:
                    overflows.append(
                        f"{type(child).__name__} req ({child.winfo_reqwidth()}x{child.winfo_reqheight()}) > ({w}x{h})"
                    )
                overflows.extend(collect_overflows(child, root_w, root_h, root_x, root_y))
            return overflows

        tabs = (app.general_tab, app.controls_tab, app.diagnostics_tab)
        for spec in localization.SUPPORTED_LANGUAGES:
            app.set_language(spec.code)
            for tab_idx, tab in enumerate(tabs):
                app.notebook.select(tab)
                self.root.update_idletasks()
                self.root.update()
                self.assertLessEqual(tab.winfo_reqwidth(), tab.winfo_width(), f"Width overflow {spec.code} tab {tab_idx}")
                self.assertLessEqual(tab.winfo_reqheight(), tab.winfo_height(), f"Height overflow {spec.code} tab {tab_idx}")
                issues = collect_overflows(
                    self.root,
                    self.root.winfo_width(),
                    self.root.winfo_height(),
                    self.root.winfo_rootx(),
                    self.root.winfo_rooty(),
                )
                self.assertEqual(issues, [], f"Widget overflow in {spec.code} tab {tab_idx}: {issues}")

    def test_rtl_ltr_isolation_and_focus_outline_configuration(self) -> None:
        app = settings_ui.SettingsApp(self.root, url_opener=lambda _url: True)
        self.root.deiconify()
        self.root.update_idletasks()

        interactive_buttons = (
            app.save_btn,
            app.reset_btn,
            app.cal_reset_btn,
            app.preflight_btn,
            app.guide_btn,
            app.github_btn,
            app.linkedin_btn,
        )
        for btn in interactive_buttons:
            self.assertEqual(str(btn.cget("takefocus")), "1")
            self.assertGreaterEqual(int(btn.cget("highlightthickness")), 1)
            self.assertEqual(str(btn.cget("highlightcolor")).upper(), DEFAULT_THEME.focus_ring.upper())

        for box, _label, _key in app._check_rows:
            self.assertEqual(str(box.cget("takefocus")), "1")
            self.assertGreaterEqual(int(box.cget("highlightthickness")), 1)
            self.assertEqual(str(box.cget("highlightcolor")).upper(), DEFAULT_THEME.focus_ring.upper())

        for _label, spin, _key in app._spin_rows:
            self.assertGreaterEqual(int(spin.cget("highlightthickness")), 1)
            self.assertEqual(str(spin.cget("highlightcolor")).upper(), DEFAULT_THEME.focus_ring.upper())

        for spec in localization.SUPPORTED_LANGUAGES:
            app.set_language(spec.code)
            self.root.update_idletasks()
            legal_text = app.about_legal_label.cget("text")
            self.assertTrue(legal_text.startswith("\u202A") and legal_text.endswith("\u202C"))
            for key_badge, _desc, _key in app.hotkey_labels:
                badge_text = key_badge.cget("text")
                self.assertTrue(badge_text.startswith("\u202A") and badge_text.endswith("\u202C"))
                self.assertIn("Ctrl + Alt + Shift", badge_text)

    def test_startup_sync_failure_resets_checkbox_and_reports_error(self) -> None:
        app = settings_ui.SettingsApp(self.root, url_opener=lambda _url: True)
        app.set_language("fa")
        app.startup_var.set(True)
        with (
            mock.patch("settings_ui.set_startup_enabled", return_value=False),
            mock.patch("settings_ui.is_startup_enabled", return_value=False),
        ):
            self.assertFalse(app.save_settings_action())
        self.assertFalse(app.startup_var.get())
        self.assertEqual(app.status_label.cget("fg").upper(), DEFAULT_THEME.error_fg.upper())
        self.assertEqual(app.status_var.get(), localization.translate("fa", "status_startup_error"))

        app.set_language("en")
        app.startup_var.set(False)
        with (
            mock.patch("settings_ui.set_startup_enabled", return_value=False),
            mock.patch("settings_ui.is_startup_enabled", return_value=True),
        ):
            self.assertFalse(app.save_settings_action())
        self.assertTrue(app.startup_var.get())
        self.assertEqual(app.status_label.cget("fg").upper(), DEFAULT_THEME.error_fg.upper())
        self.assertEqual(app.status_var.get(), localization.translate("en", "status_startup_error"))

    def test_rtl_preflight_formatting_and_corrupted_settings_recovery(self) -> None:
        formatted = localization.format_preflight_text("fa", "chk_ascii_bridge", r"C:\Users\Moein")
        self.assertTrue(formatted.startswith("\u202B") and formatted.endswith("\u202C"))
        self.assertIn("\u200F: \u202AC:\\Users\\Moein\u202C", formatted)
        link_err = localization.translate("fa", "external_link_error_body", url=app_metadata.GITHUB_PROFILE_URL)
        self.assertIn(f"\u202A{app_metadata.GITHUB_PROFILE_URL}\u202C", link_err)

        self._tmp_settings.write_text('{"profile": "DEFAULT", "cursor_speed": -5}', encoding="utf-8")
        app = settings_ui.SettingsApp(self.root, url_opener=lambda _url: True)
        self.assertEqual(app.status_label.cget("fg").upper(), DEFAULT_THEME.error_fg.upper())
        self.assertIn("cursor_speed", app.status_var.get())

        with mock.patch.object(app.manager, "save", side_effect=OSError("read-only")):
            app.reset_calibration_action()
        self.assertEqual(app.status_label.cget("fg").upper(), DEFAULT_THEME.error_fg.upper())
        self.assertIn("read-only", app.status_var.get())

    def test_readme_contains_creator_attribution_and_verified_badge(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Moein Eshaghian", readme)
        self.assertIn("https://github.com/moein1213", readme)
        self.assertIn("https://www.linkedin.com/in/", readme)
        self.assertIn("Tests-64%20PASS", readme)
        self.assertIn("چکیده و معرفی پروژه", readme)
        self.assertNotIn("| — |", readme)


if __name__ == "__main__":
    unittest.main()
