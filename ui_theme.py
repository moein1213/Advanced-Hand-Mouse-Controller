"""Calibrated color tokens and WCAG 2.x contrast verification helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    bg_canvas: str = "#F4F6F8"
    bg_surface: str = "#FFFFFF"
    bg_footer: str = "#EDF2F7"
    bg_input: str = "#FFFFFF"
    border_subtle: str = "#CBD5E1"
    border_input: str = "#64748B"
    text_primary: str = "#111827"
    text_secondary: str = "#374151"
    text_footer: str = "#334155"
    accent_primary: str = "#0F6E65"
    accent_hover: str = "#0B564F"
    accent_text: str = "#FFFFFF"
    link_default: str = "#0B5CAD"
    link_hover: str = "#08427A"
    focus_ring: str = "#0B5CAD"
    success_bg: str = "#DCFCE7"
    success_fg: str = "#14532D"
    warning_bg: str = "#FEF3C7"
    warning_fg: str = "#78350F"
    error_bg: str = "#FEE2E2"
    error_fg: str = "#7F1D1D"


DEFAULT_THEME = ThemePalette()


def _linearize_channel(channel_byte: int) -> float:
    scaled = channel_byte / 255.0
    if scaled <= 0.03928:
        return scaled / 12.92
    return ((scaled + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    red = _linearize_channel(int(cleaned[0:2], 16))
    green = _linearize_channel(int(cleaned[2:4], 16))
    blue = _linearize_channel(int(cleaned[4:6], 16))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(foreground_hex: str, background_hex: str) -> float:
    lum_a = relative_luminance(foreground_hex)
    lum_b = relative_luminance(background_hex)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)
