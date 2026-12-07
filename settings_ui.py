"""Accessible, multilingual Settings and About UI for Advanced Hand Mouse Controller."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

import config
from app_metadata import (
    APP_NAME,
    APP_VERSION,
    AUTHOR_NAME,
    COPYRIGHT,
    FOOTER_LINK_TEXT,
    FOOTER_PREFIX,
    GITHUB_PROFILE_URL,
    LINKEDIN_URL,
)
from external_links import open_external_url
from localization import SUPPORTED_LANGUAGES, format_preflight_text, get_language_spec, translate
from preflight import PreflightCheck, run_preflight_checks
from profiles import DEFAULT_PROFILES
from settings import load_settings
from settings_manager import SettingsManager
from startup import is_startup_enabled, set_startup_enabled
from ui_theme import DEFAULT_THEME, ThemePalette


_LOGGER = logging.getLogger("hand.settings_ui")
ROOT_DIR = Path(__file__).resolve().parent
ICON_ICO_PATH = ROOT_DIR / "assets" / "app.ico"
ICON_PNG_PATH = ROOT_DIR / "docs" / "images" / "app_icon.png"
HELP_TXT_PATH = ROOT_DIR / "help.txt"

HOTKEY_ROWS: tuple[tuple[str, str], ...] = (
    ("Ctrl + Alt + Shift + F", "hk_start"),
    ("Ctrl + Alt + Shift + F8", "hk_toggle"),
    ("Ctrl + Alt + Shift + F6", "hk_precision"),
    ("Ctrl + Alt + Shift + F9", "hk_emergency"),
    ("Ctrl + Alt + Shift + P", "hk_painting"),
    ("Ctrl + Alt + Shift + C", "hk_calibrate"),
    ("Ctrl + Alt + Shift + Q", "hk_quit"),
)

GESTURE_KEYS: tuple[str, ...] = ("g_move", "g_click", "g_drag", "g_rclick", "g_scroll", "g_zoom")


class UrlTooltip:
    """Lightweight high-contrast tooltip displaying external destination URLs."""

    def __init__(self, widget: tk.Widget, text: str, theme: ThemePalette) -> None:
        self.widget = widget
        self.text = text
        self.theme = theme
        self._tip_window: tk.Toplevel | None = None

    def show(self, _event: Any = None) -> None:
        if self._tip_window is not None:
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() - 30
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{max(0, y)}")
        label = tk.Label(
            tip,
            text=self.text,
            bg=self.theme.text_primary,
            fg=self.theme.accent_text,
            font=("Segoe UI", 9),
            padx=8,
            pady=4,
            relief="solid",
            bd=1,
        )
        label.pack()
        self._tip_window = tip

    def hide(self, _event: Any = None) -> None:
        if self._tip_window is not None:
            self._tip_window.destroy()
            self._tip_window = None


def _default_calibration_dict() -> dict[str, float]:
    return {
        "active_left": config.ACTIVE_LEFT,
        "active_right": config.ACTIVE_RIGHT,
        "active_top": config.ACTIVE_TOP,
        "active_bottom": config.ACTIVE_BOTTOM,
    }


def _open_local_file(path: Path) -> bool:
    if not path.exists():
        return False
    if os.name == "nt" and hasattr(os, "startfile"):
        os.startfile(str(path))
        return True
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    result = subprocess.run([opener, str(path)], check=False)
    return result.returncode == 0


def _load_settings_manager() -> tuple[SettingsManager, str | None]:
    try:
        return SettingsManager(load_settings()), None
    except ValueError as error:
        return SettingsManager({}), str(error)


class SettingsApp:
    """Interactive control center and About footer for Advanced Hand Mouse Controller."""

    def __init__(
        self,
        root: tk.Tk,
        theme: ThemePalette = DEFAULT_THEME,
        url_opener: Callable[[str], bool] | None = None,
        error_presenter: Callable[[str, str], None] | None = None,
    ) -> None:
        self.root = root
        self.theme = theme
        self.url_opener = url_opener
        self.error_presenter = error_presenter or self._default_error_dialog
        self.manager, load_error = _load_settings_manager()
        initial_lang = str(self.manager.values.get("language", "en"))
        self.language_code = get_language_spec(initial_lang).code
        self.rtl = get_language_spec(self.language_code).rtl

        self._icon_photo: tk.PhotoImage | None = None
        self._header_logo: tk.PhotoImage | None = None
        self._preflight_results: list[PreflightCheck] = []
        self._spin_rows: list[tuple[tk.Label, tk.Spinbox, str]] = []
        self._check_rows: list[tuple[tk.Checkbutton, tk.Label, str]] = []
        self._status_key = "status_error" if load_error else "status_ready"
        self._status_kwargs: dict[str, object] = {"detail": load_error} if load_error else {}
        self._status_error = bool(load_error)

        self._init_variables()
        self._configure_window()
        self._configure_styles()
        self._build_layout()
        self.run_diagnostics(update_status=False)
        self._apply_language(self.language_code)

    def _init_variables(self) -> None:
        values = self.manager.values
        painting = values.get("painting") if isinstance(values.get("painting"), dict) else {}
        self.lang_var = tk.StringVar(value=get_language_spec(self.language_code).native_name)
        self.profile_var = tk.StringVar(value=str(values.get("profile", "DEFAULT")).upper())
        self.cursor_speed_var = tk.DoubleVar(value=float(values.get("cursor_speed", config.MOUSE_SPEED)))
        self.stabilizer_var = tk.IntVar(value=int(values.get("stabilizer_strength", config.PAINTING_STABILIZER_STRENGTH)))
        self.brush_size_var = tk.DoubleVar(value=float(painting.get("brush_size", config.PAINTING_BRUSH_SIZE)))
        self.brush_opacity_var = tk.DoubleVar(value=float(painting.get("opacity", config.PAINTING_OPACITY)))
        self.invert_x_var = tk.BooleanVar(value=bool(values.get("invert_cursor_x", config.INVERT_CURSOR_X)))
        self.invert_y_var = tk.BooleanVar(value=bool(values.get("invert_cursor_y", config.INVERT_CURSOR_Y)))
        self.edge_warp_var = tk.BooleanVar(value=bool(values.get("edge_warping", config.EDGE_WARPING)))
        self.startup_var = tk.BooleanVar(value=is_startup_enabled())
        self.status_var = tk.StringVar(value="")

    def _configure_window(self) -> None:
        self.root.title(translate(self.language_code, "window_title"))
        self.root.configure(bg=self.theme.bg_canvas)
        self.root.geometry("920x770")
        self.root.minsize(780, 720)
        self.root.bind("<Escape>", self._on_escape)
        self._attach_window_icon()

    def _attach_window_icon(self) -> None:
        if os.name == "nt" and ICON_ICO_PATH.exists():
            try:
                self.root.iconbitmap(default=str(ICON_ICO_PATH))
            except tk.TclError:
                pass
        if ICON_PNG_PATH.exists():
            try:
                self._icon_photo = tk.PhotoImage(file=str(ICON_PNG_PATH))
                self.root.iconphoto(True, self._icon_photo)
                self._header_logo = self._icon_photo.subsample(6, 6)
            except tk.TclError:
                self._icon_photo = None
                self._header_logo = None

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("App.TNotebook", background=self.theme.bg_canvas, borderwidth=0)
        style.configure("App.TNotebook.Tab", padding=(14, 6), font=("Segoe UI", 10, "bold"))
        style.map(
            "App.TNotebook.Tab",
            background=[("selected", self.theme.bg_surface), ("!selected", self.theme.bg_footer)],
            foreground=[("selected", self.theme.text_primary), ("!selected", self.theme.text_secondary)],
        )

    def _build_layout(self) -> None:
        # Pack bottom footer and status bar first so resizing never clips the creator attribution.
        self._build_header()
        self._build_footer()
        self._build_status_bar()
        self.notebook = ttk.Notebook(self.root, style="App.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=18, pady=(6, 4))
        self.general_tab = tk.Frame(self.notebook, bg=self.theme.bg_canvas)
        self.controls_tab = tk.Frame(self.notebook, bg=self.theme.bg_canvas)
        self.diagnostics_tab = tk.Frame(self.notebook, bg=self.theme.bg_canvas)
        self.notebook.add(self.general_tab, text="")
        self.notebook.add(self.controls_tab, text="")
        self.notebook.add(self.diagnostics_tab, text="")
        self._build_general_tab()
        self._build_controls_tab()
        self._build_diagnostics_tab()

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=self.theme.bg_surface, highlightbackground=self.theme.border_subtle, highlightthickness=1)
        header.pack(fill="x", padx=18, pady=(12, 4))
        self.header_inner = tk.Frame(header, bg=self.theme.bg_surface)
        self.header_inner.pack(fill="x", padx=16, pady=10)

        self.logo_label = tk.Label(self.header_inner, bg=self.theme.bg_surface, image=self._header_logo) if self._header_logo else None
        if self.logo_label is not None:
            self.logo_label.pack(side="left", padx=(0, 12))

        self.title_block = tk.Frame(self.header_inner, bg=self.theme.bg_surface)
        self.title_block.pack(side="left", fill="x", expand=True)
        self.title_label = tk.Label(self.title_block, text=APP_NAME, bg=self.theme.bg_surface, fg=self.theme.text_primary, font=("Segoe UI", 14, "bold"), anchor="w")
        self.title_label.pack(fill="x")
        self.subtitle_label = tk.Label(self.title_block, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w")
        self.subtitle_label.pack(fill="x", pady=(1, 4))
        self.privacy_badge = tk.Label(self.title_block, text="", bg=self.theme.success_bg, fg=self.theme.success_fg, font=("Segoe UI", 9, "bold"), padx=8, pady=2)
        self.privacy_badge.pack(anchor="w")

        self.lang_block = tk.Frame(self.header_inner, bg=self.theme.bg_surface)
        self.lang_block.pack(side="right", padx=(12, 0))
        self.lang_caption = tk.Label(self.lang_block, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9, "bold"))
        self.lang_caption.pack(anchor="e")
        self.lang_combo = ttk.Combobox(
            self.lang_block,
            textvariable=self.lang_var,
            state="readonly",
            values=[spec.native_name for spec in SUPPORTED_LANGUAGES],
            width=20,
            cursor="hand2",
        )
        self.lang_combo.pack(pady=(3, 0))
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_language_selected)

    def _build_card(
        self,
        parent: tk.Widget,
        pady: int = 4,
        heading_pady: tuple[int, int] = (6, 2),
    ) -> tuple[tk.Frame, tk.Label]:
        card = tk.Frame(parent, bg=self.theme.bg_surface, highlightbackground=self.theme.border_subtle, highlightthickness=1)
        card.pack(fill="x", padx=4, pady=pady)
        heading = tk.Label(card, text="", bg=self.theme.bg_surface, fg=self.theme.text_primary, font=("Segoe UI", 11, "bold"), anchor="w")
        heading.pack(fill="x", padx=14, pady=heading_pady)
        return card, heading

    def _build_general_tab(self) -> None:
        profile_card, self.profile_heading = self._build_card(self.general_tab)
        row = tk.Frame(profile_card, bg=self.theme.bg_surface)
        row.pack(fill="x", padx=14, pady=(0, 6))
        self.profile_label = tk.Label(row, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 10))
        self.profile_label.pack(side="left", padx=(0, 10))
        self.profile_combo = ttk.Combobox(row, textvariable=self.profile_var, state="readonly", values=list(DEFAULT_PROFILES.keys()), width=18, cursor="hand2")
        self.profile_combo.pack(side="left")
        self.profile_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_profile_metrics())
        self.profile_metrics_label = tk.Label(profile_card, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w")
        self.profile_metrics_label.pack(fill="x", padx=14, pady=(0, 8))

        motion_card, self.motion_heading = self._build_card(self.general_tab)
        self._add_spin_row(motion_card, "cursor_speed_label", self.cursor_speed_var, 0.2, 3.0, 0.1)
        self._add_spin_row(motion_card, "stabilizer_label", self.stabilizer_var, 0, 100, 5)
        self._add_spin_row(motion_card, "brush_size_label", self.brush_size_var, 1.0, 60.0, 1.0)
        self._add_spin_row(motion_card, "brush_opacity_label", self.brush_opacity_var, 0.1, 1.0, 0.1)

        self._add_check_row(motion_card, "invert_x_label", self.invert_x_var)
        self._add_check_row(motion_card, "invert_y_label", self.invert_y_var)
        self._add_check_row(motion_card, "edge_warp_label", self.edge_warp_var)
        self._add_check_row(motion_card, "startup_label", self.startup_var)

        self.general_actions = tk.Frame(self.general_tab, bg=self.theme.bg_canvas)
        self.general_actions.pack(fill="x", padx=4, pady=8)
        self.save_btn = tk.Button(
            self.general_actions,
            text="",
            command=self.save_settings_action,
            bg=self.theme.accent_primary,
            fg=self.theme.accent_text,
            activebackground=self.theme.accent_hover,
            activeforeground=self.theme.accent_text,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=6,
            relief="flat",
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.theme.bg_canvas,
            highlightcolor=self.theme.focus_ring,
        )
        self.save_btn.pack(side="left", padx=(0, 8))
        self.reset_btn = tk.Button(
            self.general_actions,
            text="",
            command=self.reset_defaults_action,
            bg=self.theme.bg_surface,
            fg=self.theme.text_primary,
            font=("Segoe UI", 10),
            padx=14,
            pady=6,
            relief="solid",
            bd=1,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.theme.bg_canvas,
            highlightcolor=self.theme.focus_ring,
        )
        self.reset_btn.pack(side="left")

    def _add_spin_row(self, parent: tk.Frame, key: str, var: tk.Variable, minimum: float, maximum: float, step: float) -> None:
        row = tk.Frame(parent, bg=self.theme.bg_surface)
        row.pack(fill="x", padx=14, pady=2)
        label = tk.Label(row, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 10), anchor="w")
        label.pack(side="left", fill="x", expand=True)
        spin = tk.Spinbox(
            row,
            textvariable=var,
            from_=minimum,
            to=maximum,
            increment=step,
            width=8,
            bg=self.theme.bg_input,
            fg=self.theme.text_primary,
            highlightbackground=self.theme.border_input,
            highlightcolor=self.theme.focus_ring,
            highlightthickness=1,
            relief="flat",
            font=("Segoe UI", 10),
        )
        spin.pack(side="right")
        self._spin_rows.append((label, spin, key))

    def _add_check_row(self, parent: tk.Frame, key: str, var: tk.BooleanVar) -> None:
        row = tk.Frame(parent, bg=self.theme.bg_surface)
        row.pack(fill="x", padx=14, pady=2)
        box = tk.Checkbutton(
            row,
            text="",
            variable=var,
            bg=self.theme.bg_surface,
            activebackground=self.theme.bg_surface,
            selectcolor=self.theme.bg_surface,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.theme.bg_surface,
            highlightcolor=self.theme.focus_ring,
        )
        box.pack(side="left")
        label = tk.Label(row, text="", bg=self.theme.bg_surface, fg=self.theme.text_primary, font=("Segoe UI", 10), anchor="w", cursor="hand2")
        label.pack(side="left", fill="x", expand=True, padx=4)
        label.bind("<Button-1>", lambda _e: var.set(not var.get()))
        self._check_rows.append((box, label, key))

    def _build_controls_tab(self) -> None:
        hk_card, self.hotkeys_heading = self._build_card(self.controls_tab, pady=3)
        self.hotkey_labels: list[tuple[tk.Label, tk.Label, str]] = []
        for shortcut, key in HOTKEY_ROWS:
            row = tk.Frame(hk_card, bg=self.theme.bg_surface)
            row.pack(fill="x", padx=14, pady=0)
            key_badge = tk.Label(
                row,
                text=f"\u202A{shortcut}\u202C",
                bg=self.theme.bg_footer,
                fg=self.theme.text_primary,
                font=("Consolas", 9, "bold"),
                padx=6,
                pady=1,
            )
            key_badge.pack(side="left")
            desc = tk.Label(row, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w")
            desc.pack(side="left", padx=10, fill="x", expand=True)
            self.hotkey_labels.append((key_badge, desc, key))

        g_card, self.gestures_heading = self._build_card(self.controls_tab, pady=3)
        self.gesture_labels: list[tuple[tk.Label, str]] = []
        for key in GESTURE_KEYS:
            lbl = tk.Label(g_card, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w")
            lbl.pack(fill="x", padx=14, pady=0)
            self.gesture_labels.append((lbl, key))

        cal_card, self.cal_heading = self._build_card(self.controls_tab, pady=3)
        cal_top_row = tk.Frame(cal_card, bg=self.theme.bg_surface)
        cal_top_row.pack(fill="x", padx=14, pady=(0, 2))
        self.cal_bounds_label = tk.Label(cal_top_row, text="", bg=self.theme.bg_surface, fg=self.theme.text_primary, font=("Consolas", 9, "bold"), anchor="w")
        self.cal_bounds_label.pack(side="left")
        self.cal_reset_btn = tk.Button(
            cal_top_row,
            text="",
            command=self.reset_calibration_action,
            bg=self.theme.bg_footer,
            fg=self.theme.text_primary,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=3,
            relief="solid",
            bd=1,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.theme.bg_surface,
            highlightcolor=self.theme.focus_ring,
        )
        self.cal_reset_btn.pack(side="right")
        self.cal_hint_label = tk.Label(cal_card, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w", wraplength=680, justify="left")
        self.cal_hint_label.pack(fill="x", padx=14, pady=(0, 6))

    def _build_diagnostics_tab(self) -> None:
        pre_card, self.preflight_heading = self._build_card(self.diagnostics_tab, pady=4)
        self.preflight_rows_frame = tk.Frame(pre_card, bg=self.theme.bg_surface)
        self.preflight_rows_frame.pack(fill="x", padx=14, pady=(0, 4))
        self.preflight_btn = tk.Button(
            pre_card,
            text="",
            command=lambda: self.run_diagnostics(update_status=True),
            bg=self.theme.accent_primary,
            fg=self.theme.accent_text,
            activebackground=self.theme.accent_hover,
            activeforeground=self.theme.accent_text,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=5,
            relief="flat",
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=self.theme.bg_surface,
            highlightcolor=self.theme.focus_ring,
        )
        self.preflight_btn.pack(anchor="w", padx=14, pady=(2, 8))

        about_card, self.about_heading = self._build_card(self.diagnostics_tab, pady=4)
        self.about_privacy_label = tk.Label(about_card, text="", bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=("Segoe UI", 9), anchor="w", wraplength=680, justify="left")
        self.about_privacy_label.pack(fill="x", padx=14, pady=(0, 4))
        self.about_legal_label = tk.Label(about_card, text=f"\u202A{APP_NAME} v{APP_VERSION} | {COPYRIGHT}\u202C", bg=self.theme.bg_surface, fg=self.theme.text_primary, font=("Segoe UI", 9, "bold"), anchor="w")
        self.about_legal_label.pack(fill="x", padx=14, pady=(0, 6))

        btn_row = tk.Frame(about_card, bg=self.theme.bg_surface)
        btn_row.pack(fill="x", padx=14, pady=(0, 10))
        self.guide_btn = tk.Button(btn_row, text="", command=self.open_user_guide, bg=self.theme.bg_footer, fg=self.theme.text_primary, font=("Segoe UI", 9), padx=10, pady=4, relief="solid", bd=1, cursor="hand2", takefocus=1, highlightthickness=1, highlightbackground=self.theme.bg_surface, highlightcolor=self.theme.focus_ring)
        self.guide_btn.pack(side="left", padx=4)
        self.github_btn = tk.Button(btn_row, text="", command=lambda: self.open_creator_link(GITHUB_PROFILE_URL), bg=self.theme.bg_footer, fg=self.theme.link_default, font=("Segoe UI", 9, "bold"), padx=10, pady=4, relief="solid", bd=1, cursor="hand2", takefocus=1, highlightthickness=1, highlightbackground=self.theme.bg_surface, highlightcolor=self.theme.focus_ring)
        self.github_btn.pack(side="left", padx=4)
        self.linkedin_btn = tk.Button(btn_row, text="", command=lambda: self.open_creator_link(LINKEDIN_URL), bg=self.theme.bg_footer, fg=self.theme.link_default, font=("Segoe UI", 9, "bold"), padx=10, pady=4, relief="solid", bd=1, cursor="hand2", takefocus=1, highlightthickness=1, highlightbackground=self.theme.bg_surface, highlightcolor=self.theme.focus_ring)
        self.linkedin_btn.pack(side="left", padx=4)

    def _build_status_bar(self) -> None:
        self.status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg=self.theme.bg_canvas,
            fg=self.theme.text_secondary,
            font=("Segoe UI", 9),
            anchor="w",
            padx=20,
            pady=3,
        )
        self.status_label.pack(fill="x", side="bottom")

    def _build_footer(self) -> None:
        footer_bar = tk.Frame(self.root, bg=self.theme.bg_footer, highlightbackground=self.theme.border_subtle, highlightthickness=1)
        footer_bar.pack(fill="x", side="bottom")
        # Force strict LTR layout inside footer regardless of active UI language direction.
        self.footer_ltr_frame = tk.Frame(footer_bar, bg=self.theme.bg_footer)
        self.footer_ltr_frame.pack(pady=7, padx=18)

        self.footer_prefix_label = tk.Label(
            self.footer_ltr_frame,
            text=f"\u202A{FOOTER_PREFIX}\u202C",
            bg=self.theme.bg_footer,
            fg=self.theme.text_footer,
            font=("Segoe UI", 9),
        )
        self.footer_prefix_label.pack(side="left")

        self.footer_link_font_normal = ("Segoe UI", 9, "bold")
        self.footer_link_font_hover = ("Segoe UI", 9, "bold underline")
        self.footer_link_label = tk.Label(
            self.footer_ltr_frame,
            text=f"\u202A{FOOTER_LINK_TEXT}\u202C",
            bg=self.theme.bg_footer,
            fg=self.theme.link_default,
            font=self.footer_link_font_normal,
            cursor="hand2",
            takefocus=1,
            highlightthickness=2,
            highlightbackground=self.theme.bg_footer,
            highlightcolor=self.theme.focus_ring,
            padx=2,
            pady=1,
        )
        self.footer_link_label.accessible_role = "Link"  # type: ignore[attr-defined]
        self.footer_link_label.accessible_name = f"{AUTHOR_NAME} ({GITHUB_PROFILE_URL})"  # type: ignore[attr-defined]
        self.footer_link_label.target_url = GITHUB_PROFILE_URL  # type: ignore[attr-defined]
        self.footer_link_label.pack(side="left")

        self.footer_tooltip = UrlTooltip(self.footer_link_label, GITHUB_PROFILE_URL, self.theme)
        self._bind_footer_link()

    def _bind_footer_link(self) -> None:
        link = self.footer_link_label
        link.bind("<Button-1>", lambda _e: self.open_creator_link(GITHUB_PROFILE_URL))
        link.bind("<Return>", lambda _e: self.open_creator_link(GITHUB_PROFILE_URL))
        link.bind("<space>", lambda _e: self.open_creator_link(GITHUB_PROFILE_URL))
        link.bind("<Enter>", self._on_link_enter)
        link.bind("<Leave>", self._on_link_leave)
        link.bind("<FocusIn>", self._on_link_focus_in)
        link.bind("<FocusOut>", self._on_link_focus_out)

    def _on_link_enter(self, _event: Any = None) -> None:
        self.footer_link_label.configure(fg=self.theme.link_hover, font=self.footer_link_font_hover)
        self.footer_tooltip.show()

    def _on_link_leave(self, _event: Any = None) -> None:
        self.footer_link_label.configure(fg=self.theme.link_default, font=self.footer_link_font_normal)
        self.footer_tooltip.hide()

    def _on_link_focus_in(self, _event: Any = None) -> None:
        self.footer_link_label.configure(fg=self.theme.link_hover, font=self.footer_link_font_hover)
        self.footer_tooltip.show()

    def _on_link_focus_out(self, _event: Any = None) -> None:
        self.footer_link_label.configure(fg=self.theme.link_default, font=self.footer_link_font_normal)
        self.footer_tooltip.hide()

    def _on_escape(self, _event: Any = None) -> None:
        self.footer_tooltip.hide()

    def _default_error_dialog(self, title: str, message: str) -> None:
        messagebox.showerror(title, message, parent=self.root)

    def open_creator_link(self, url: str) -> bool:
        title = translate(self.language_code, "external_link_error_title")
        blocked = translate(self.language_code, "external_link_blocked_body", url=url)
        failed = translate(self.language_code, "external_link_error_body", url=url)

        def handle_error(message: str) -> None:
            self._set_status_direct(message, error=True)
            self.error_presenter(title, message)

        return open_external_url(
            url,
            opener=self.url_opener,
            logger=_LOGGER,
            on_error=handle_error,
            blocked_message=blocked,
            failure_message=failed,
        )

    def open_user_guide(self) -> bool:
        try:
            if not _open_local_file(HELP_TXT_PATH):
                raise FileNotFoundError(str(HELP_TXT_PATH))
            return True
        except Exception as error:
            _LOGGER.exception("Failed to open user guide: %s", error)
            msg = translate(self.language_code, "guide_error_body", path=HELP_TXT_PATH)
            self._set_status_direct(msg, error=True)
            self.error_presenter(translate(self.language_code, "external_link_error_title"), msg)
            return False

    def _on_language_selected(self, _event: Any = None) -> None:
        selected_native = self.lang_var.get()
        for spec in SUPPORTED_LANGUAGES:
            if spec.native_name == selected_native:
                self._apply_language(spec.code)
                self.manager.update({"language": spec.code})
                return

    def set_language(self, code: str) -> None:
        spec = get_language_spec(code)
        self.lang_var.set(spec.native_name)
        self._apply_language(spec.code)

    def _ui_font(self, size: int, weight: str = "normal") -> tuple[str, int, str]:
        family = "Tahoma" if self.rtl else "Segoe UI"
        return (family, size, weight)

    def _apply_language(self, code: str) -> None:
        spec = get_language_spec(code)
        self.language_code = spec.code
        self.rtl = spec.rtl
        anchor = "e" if self.rtl else "w"
        justify = "right" if self.rtl else "left"
        side = "right" if self.rtl else "left"
        opposite = "left" if self.rtl else "right"

        self.root.title(translate(code, "window_title"))
        self._apply_header_direction(code, anchor, justify, side, opposite)
        self.notebook.tab(self.general_tab, text=translate(code, "tab_general"))
        self.notebook.tab(self.controls_tab, text=translate(code, "tab_controls"))
        self.notebook.tab(self.diagnostics_tab, text=translate(code, "tab_diagnostics"))
        self._apply_general_texts(code, anchor, side, opposite)
        self._apply_controls_texts(code, anchor, justify, side, opposite)
        self._apply_diagnostics_texts(code, anchor, justify, side)
        self._set_status(self._status_key, error=self._status_error, **self._status_kwargs)

    def _apply_header_direction(self, code: str, anchor: str, justify: str, side: str, opposite: str) -> None:
        if self.logo_label is not None:
            self.logo_label.pack_configure(side=side, padx=(12, 0) if self.rtl else (0, 12))
        self.title_block.pack_configure(side=side)
        self.lang_block.pack_configure(side=opposite, padx=(0, 12) if self.rtl else (12, 0))
        self.title_label.configure(anchor=anchor)
        self.subtitle_label.configure(text=translate(code, "header_subtitle"), anchor=anchor, justify=justify, font=self._ui_font(9))
        self.privacy_badge.configure(text=translate(code, "privacy_badge"), font=self._ui_font(9, "bold"))
        self.privacy_badge.pack_configure(anchor=anchor)
        self.lang_caption.configure(text=translate(code, "language_label"), font=self._ui_font(9, "bold"))
        self.lang_caption.pack_configure(anchor="w" if self.rtl else "e")

    def _apply_general_texts(self, code: str, anchor: str, side: str, opposite: str) -> None:
        self.profile_heading.configure(text=translate(code, "profile_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        self.profile_label.configure(text=translate(code, "profile_label"), font=self._ui_font(10))
        self.profile_label.pack_configure(side=side, padx=(10, 0) if self.rtl else (0, 10))
        self.profile_combo.pack_configure(side=side)
        self.profile_metrics_label.configure(anchor=anchor, font=self._ui_font(9))
        self.motion_heading.configure(text=translate(code, "motion_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        for label, spin, key in self._spin_rows:
            label.configure(text=translate(code, key), anchor=anchor, font=self._ui_font(10))
            label.pack_configure(side=side)
            spin.pack_configure(side=opposite)
        for box, label, key in self._check_rows:
            box.pack_configure(side=side)
            label.configure(text=translate(code, key), anchor=anchor, font=self._ui_font(10))
            label.pack_configure(side=side)
        self.save_btn.configure(text=translate(code, "save_button"), font=self._ui_font(10, "bold"))
        self.reset_btn.configure(text=translate(code, "reset_button"), font=self._ui_font(10))
        self.save_btn.pack_configure(side=side, padx=(8, 0) if self.rtl else (0, 8))
        self.reset_btn.pack_configure(side=side)
        self._update_profile_metrics()

    def _apply_controls_texts(self, code: str, anchor: str, justify: str, side: str, opposite: str) -> None:
        self.hotkeys_heading.configure(text=translate(code, "hotkeys_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        for key_badge, label, key in self.hotkey_labels:
            key_badge.pack_configure(side=side)
            label.configure(text=translate(code, key), anchor=anchor, font=self._ui_font(9))
            label.pack_configure(side=side)
        self.gestures_heading.configure(text=translate(code, "gestures_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        for label, key in self.gesture_labels:
            label.configure(text=translate(code, key), anchor=anchor, font=self._ui_font(9))
        self.cal_heading.configure(text=translate(code, "calibration_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        self.cal_bounds_label.configure(anchor=anchor)
        self.cal_bounds_label.pack_configure(side=side)
        self.cal_reset_btn.configure(text=translate(code, "calibration_reset_btn"), font=self._ui_font(9, "bold"))
        self.cal_reset_btn.pack_configure(side=opposite)
        self.cal_hint_label.configure(text=translate(code, "calibration_hint"), anchor=anchor, justify=justify, font=self._ui_font(9))
        self._refresh_calibration_label()

    def _apply_diagnostics_texts(self, code: str, anchor: str, justify: str, side: str) -> None:
        self.preflight_heading.configure(text=translate(code, "preflight_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        self.preflight_btn.configure(text=translate(code, "preflight_run_btn"), font=self._ui_font(9, "bold"))
        self.preflight_btn.pack_configure(anchor=anchor)
        self.about_heading.configure(text=translate(code, "about_section"), anchor=anchor, font=self._ui_font(11, "bold"))
        self.about_privacy_label.configure(text=translate(code, "about_privacy_note"), anchor=anchor, justify=justify, font=self._ui_font(9))
        self.about_legal_label.configure(anchor=anchor)
        self.guide_btn.configure(text=translate(code, "open_guide_btn"), font=self._ui_font(9))
        self.github_btn.configure(text=translate(code, "open_github_btn"), font=self._ui_font(9, "bold"))
        self.linkedin_btn.configure(text=translate(code, "open_linkedin_btn"), font=self._ui_font(9, "bold"))
        for btn in (self.guide_btn, self.github_btn, self.linkedin_btn):
            btn.pack_configure(side=side)
        self.status_label.configure(anchor=anchor, font=self._ui_font(9))
        self._render_preflight_rows()

    def _update_profile_metrics(self) -> None:
        name = self.profile_var.get().upper()
        profile = DEFAULT_PROFILES.get(name, DEFAULT_PROFILES["DEFAULT"])
        enabled_text = translate(self.language_code, "enabled_yes" if profile.enabled else "enabled_no")
        text = translate(
            self.language_code,
            "profile_metrics",
            gain=profile.base_mouse_gain,
            alpha=profile.smoothing_alpha,
            accel=profile.acceleration_scale,
            enabled=enabled_text,
        )
        self.profile_metrics_label.configure(text=text)

    def _refresh_calibration_label(self) -> None:
        raw = self.manager.values.get("calibration")
        cal = raw if isinstance(raw, dict) else _default_calibration_dict()
        self.cal_bounds_label.configure(
            text=translate(
                self.language_code,
                "calibration_bounds",
                left=float(cal.get("active_left", config.ACTIVE_LEFT)),
                right=float(cal.get("active_right", config.ACTIVE_RIGHT)),
                top=float(cal.get("active_top", config.ACTIVE_TOP)),
                bottom=float(cal.get("active_bottom", config.ACTIVE_BOTTOM)),
            )
        )

    def _render_preflight_rows(self) -> None:
        for child in self.preflight_rows_frame.winfo_children():
            child.destroy()
        side = "right" if self.rtl else "left"
        anchor = "e" if self.rtl else "w"
        for item in self._preflight_results:
            row = tk.Frame(self.preflight_rows_frame, bg=self.theme.bg_surface)
            row.pack(fill="x", pady=0)
            badge_bg = self.theme.success_bg if item.passed else self.theme.error_bg
            badge_fg = self.theme.success_fg if item.passed else self.theme.error_fg
            badge_txt = translate(self.language_code, "check_pass" if item.passed else "check_fail")
            badge = tk.Label(row, text=badge_txt, bg=badge_bg, fg=badge_fg, font=self._ui_font(8, "bold"), width=7, pady=1)
            badge.pack(side=side)
            line_text = format_preflight_text(self.language_code, f"chk_{item.key}", item.detail)
            detail_label = tk.Label(row, text=line_text, bg=self.theme.bg_surface, fg=self.theme.text_secondary, font=self._ui_font(9), anchor=anchor)
            detail_label.pack(side=side, padx=8, fill="x", expand=True)

    def run_diagnostics(self, update_status: bool = True) -> list[PreflightCheck]:
        self._preflight_results = run_preflight_checks()
        self._render_preflight_rows()
        if update_status:
            passed = sum(1 for item in self._preflight_results if item.passed)
            total = len(self._preflight_results)
            key = "status_preflight_ok" if passed == total else "status_preflight_warn"
            self._set_status(key, passed=passed, total=total)
        return self._preflight_results

    def save_settings_action(self) -> bool:
        try:
            payload = {
                "profile": self.profile_var.get().upper(),
                "language": self.language_code,
                "cursor_speed": float(self.cursor_speed_var.get()),
                "stabilizer_strength": int(self.stabilizer_var.get()),
                "invert_cursor_x": bool(self.invert_x_var.get()),
                "invert_cursor_y": bool(self.invert_y_var.get()),
                "edge_warping": bool(self.edge_warp_var.get()),
                "painting": {
                    "brush_size": float(self.brush_size_var.get()),
                    "opacity": float(self.brush_opacity_var.get()),
                    "pressure_mode": config.PAINTING_PRESSURE_MODE,
                },
            }
            self.manager.update(payload)
            self.manager.save()
            desired_startup = bool(self.startup_var.get())
            startup_ok = set_startup_enabled(desired_startup)
            if not startup_ok and (desired_startup or is_startup_enabled()):
                self.startup_var.set(is_startup_enabled())
                self._set_status("status_startup_error", error=True)
                return False
            self._set_status("status_saved")
            return True
        except Exception as error:
            self._set_status("status_error", detail=str(error), error=True)
            return False

    def reset_defaults_action(self) -> None:
        self.profile_var.set("DEFAULT")
        self.cursor_speed_var.set(config.MOUSE_SPEED)
        self.stabilizer_var.set(config.PAINTING_STABILIZER_STRENGTH)
        self.brush_size_var.set(config.PAINTING_BRUSH_SIZE)
        self.brush_opacity_var.set(config.PAINTING_OPACITY)
        self.invert_x_var.set(config.INVERT_CURSOR_X)
        self.invert_y_var.set(config.INVERT_CURSOR_Y)
        self.edge_warp_var.set(config.EDGE_WARPING)
        self.manager.update({"calibration": _default_calibration_dict()})
        self._refresh_calibration_label()
        self._update_profile_metrics()
        self._set_status("status_reset")

    def reset_calibration_action(self) -> None:
        try:
            self.manager.update({"calibration": _default_calibration_dict()})
            self.manager.save()
            self._refresh_calibration_label()
            self._set_status("status_cal_reset")
        except Exception as error:
            self._set_status("status_error", detail=str(error), error=True)

    def _set_status(self, key: str, error: bool = False, **kwargs: object) -> None:
        self._status_key = key
        self._status_kwargs = kwargs
        self._status_error = error
        self._set_status_direct(translate(self.language_code, key, **kwargs), error=error)

    def _set_status_direct(self, text: str, error: bool = False) -> None:
        self._status_error = error
        self.status_var.set(text)
        self.status_label.configure(fg=self.theme.error_fg if error else self.theme.text_secondary)


def enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    SettingsApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
