"""Capture rendered screenshots of the live SettingsApp window via Win32 PrintWindow."""

from __future__ import annotations

import ctypes
import sys
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from settings_ui import SettingsApp, enable_dpi_awareness  # noqa: E402


OUTPUT_DIR = ROOT / "docs" / "images"
PW_RENDERFULLCONTENT = 2


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def _grab_window(root: tk.Tk, dest: Path) -> None:
    root.update_idletasks()
    root.update()
    time.sleep(0.15)
    root.update()

    hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width = max(1, rect.right - rect.left)
    height = max(1, rect.bottom - rect.top)

    hdc_win = ctypes.windll.user32.GetWindowDC(hwnd)
    hdc_mem = ctypes.windll.gdi32.CreateCompatibleDC(hdc_win)
    hbmp = ctypes.windll.gdi32.CreateCompatibleBitmap(hdc_win, width, height)
    old_obj = ctypes.windll.gdi32.SelectObject(hdc_mem, hbmp)
    try:
        ctypes.windll.user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)
        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = width
        bmi.biHeight = -height
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        buffer = ctypes.create_string_buffer(width * height * 4)
        ctypes.windll.gdi32.GetDIBits(hdc_mem, hbmp, 0, height, buffer, ctypes.byref(bmi), 0)
        image = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA", 0, 1)
        image.save(dest, format="PNG")
    finally:
        ctypes.windll.gdi32.SelectObject(hdc_mem, old_obj)
        ctypes.windll.gdi32.DeleteObject(hbmp)
        ctypes.windll.gdi32.DeleteDC(hdc_mem)
        ctypes.windll.user32.ReleaseDC(hwnd, hdc_win)


def capture_all() -> list[Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    enable_dpi_awareness()
    root = tk.Tk()
    root.geometry("920x770+80+40")
    app = SettingsApp(root)
    saved: list[Path] = []

    try:
        app.set_language("en")
        app.notebook.select(app.general_tab)
        target = OUTPUT_DIR / "settings_en_general.png"
        _grab_window(root, target)
        saved.append(target)

        app.notebook.select(app.controls_tab)
        target = OUTPUT_DIR / "settings_en_controls.png"
        _grab_window(root, target)
        saved.append(target)

        app.notebook.select(app.diagnostics_tab)
        app.run_diagnostics(update_status=True)
        target = OUTPUT_DIR / "settings_en_diagnostics.png"
        _grab_window(root, target)
        saved.append(target)

        app.set_language("fa")
        app.notebook.select(app.general_tab)
        target = OUTPUT_DIR / "settings_fa_rtl.png"
        _grab_window(root, target)
        saved.append(target)
    finally:
        root.destroy()
    return saved


if __name__ == "__main__":
    for path in capture_all():
        print(f"Captured {path}")
