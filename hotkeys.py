"""Windows global hotkey registration without third-party hooks."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes


WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
VK_BY_NAME = {
    "f": 0x46,
    "q": 0x51,
    "p": 0x50,
    "c": 0x43,
    "f6": 0x75,
    "f8": 0x77,
    "f9": 0x78,
}
AUTHORIZED_HOTKEY = "ctrl+alt+shift+f"


def virtual_key(name: str) -> int | None:
    """Resolve a key name to a Windows virtual-key code (letters, digits, F1-F24)."""
    normalized = name.lower().strip()
    if normalized in VK_BY_NAME:
        return VK_BY_NAME[normalized]
    if len(normalized) == 1:
        character = normalized.upper()
        if "A" <= character <= "Z" or "0" <= character <= "9":
            return ord(character)
    if len(normalized) >= 2 and normalized[0] == "f" and normalized[1:].isdigit():
        number = int(normalized[1:])
        if 1 <= number <= 24:
            return 0x70 + number - 1
    return None


class GlobalHotkey:
    def __init__(self, specification: str) -> None:
        self.specification = specification.lower().replace(" ", "")
        self.hotkey_id = 1
        self.registered = False

    def register(self) -> bool:
        if not hasattr(ctypes, "windll"):
            return False
        parts = self.specification.split("+")
        modifiers = MOD_NOREPEAT
        for modifier, flag in (("ctrl", MOD_CONTROL), ("shift", MOD_SHIFT), ("alt", MOD_ALT)):
            if modifier in parts:
                modifiers |= flag
        key = next((virtual_key(item) for item in parts if virtual_key(item) is not None), None)
        if key is None:
            return False
        self.registered = bool(ctypes.windll.user32.RegisterHotKey(None, self.hotkey_id, modifiers, key))
        return self.registered

    def unregister(self) -> None:
        if self.registered and hasattr(ctypes, "windll"):
            ctypes.windll.user32.UnregisterHotKey(None, self.hotkey_id)
        self.registered = False

    def wait_for_press(self, timeout: float = 0.25) -> bool:
        if not self.registered:
            return False
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.poll():
                return True
            time.sleep(0.01)
        return False

    def poll(self) -> bool:
        if not self.registered:
            return False
        message = wintypes.MSG()
        while ctypes.windll.user32.PeekMessageW(ctypes.byref(message), None, WM_HOTKEY, WM_HOTKEY, 1):
            if message.message == WM_HOTKEY and message.wParam == self.hotkey_id:
                return True
        return False


class GlobalHotkeySet:
    """Register reserved combinations and return their action names globally."""

    def __init__(self, actions: dict[str, str]) -> None:
        self.actions = {spec.lower().replace(" ", ""): action for spec, action in actions.items()}
        self.hotkeys: dict[int, GlobalHotkey] = {}
        self.registered = False
        self.failed_specification: str | None = None

    def register(self) -> bool:
        self.failed_specification = None
        if not hasattr(ctypes, "windll"):
            return False
        for hotkey_id, specification in enumerate(self.actions, start=1):
            hotkey = GlobalHotkey(specification)
            hotkey.hotkey_id = hotkey_id
            if not hotkey.register():
                self.failed_specification = specification
                self.unregister()
                return False
            self.hotkeys[hotkey_id] = hotkey
        self.registered = True
        return True

    def poll(self) -> str | None:
        if not self.registered:
            return None
        message = wintypes.MSG()
        while ctypes.windll.user32.PeekMessageW(ctypes.byref(message), None, WM_HOTKEY, WM_HOTKEY, 1):
            hotkey = self.hotkeys.get(int(message.wParam))
            if hotkey is not None:
                return self.actions[hotkey.specification]
        return None

    def unregister(self) -> None:
        for hotkey in self.hotkeys.values():
            hotkey.unregister()
        self.hotkeys.clear()
        self.registered = False
