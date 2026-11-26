"""Local mouse movement and click operations."""

from __future__ import annotations

import pyautogui


class MouseController:
    """Bounded, local-only mouse controller with an enable switch."""

    def __init__(self, speed: float = 1.0) -> None:
        self.screen_width, self.screen_height = pyautogui.size()
        self.speed = max(0.1, speed)
        self.enabled = False
        self.drag_active = False
        pyautogui.PAUSE = 0
        pyautogui.FAILSAFE = True

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        return self.enabled

    def disable(self) -> None:
        self.enabled = False
        self.release_drag()

    def clamp(self, x: float, y: float) -> tuple[int, int]:
        margin = 8
        return (
            max(margin, min(self.screen_width - 1 - margin, round(x))),
            max(margin, min(self.screen_height - 1 - margin, round(y))),
        )

    def move_mouse(self, x: float, y: float) -> tuple[int, int] | None:
        if not self.enabled:
            return None
        screen_x, screen_y = self.clamp(x, y)
        try:
            pyautogui.moveTo(screen_x, screen_y, duration=0)
            return screen_x, screen_y
        except pyautogui.FailSafeException:
            self.disable()
            return None

    def move_relative(self, delta_x: float, delta_y: float) -> tuple[int, int] | None:
        if not self.enabled:
            return None
        current_x, current_y = pyautogui.position()
        return self.move_mouse(current_x + delta_x * self.speed, current_y + delta_y * self.speed)

    def left_click(self) -> bool:
        if not self.enabled:
            return False
        try:
            pyautogui.click(button="left")
            return True
        except pyautogui.FailSafeException:
            self.disable()
            return False

    def right_click(self) -> bool:
        if not self.enabled:
            return False
        try:
            pyautogui.click(button="right")
            return True
        except pyautogui.FailSafeException:
            self.disable()
            return False

    def double_click(self) -> bool:
        if not self.enabled:
            return False
        try:
            pyautogui.doubleClick(interval=0.08, button="left")
            return True
        except pyautogui.FailSafeException:
            self.disable()
            return False

    def press_drag(self) -> bool:
        if not self.enabled:
            return False
        try:
            pyautogui.mouseDown(button="left")
            self.drag_active = True
            return True
        except pyautogui.FailSafeException:
            self.disable()
            return False

    def release_drag(self) -> None:
        if not self.drag_active:
            return
        try:
            pyautogui.mouseUp(button="left")
        except pyautogui.FailSafeException:
            pass
        finally:
            self.drag_active = False

    def scroll(self, amount: int) -> bool:
        if not self.enabled or amount == 0:
            return False
        try:
            pyautogui.scroll(amount)
            return True
        except pyautogui.FailSafeException:
            self.disable()
            return False

    def zoom(self, direction: int) -> bool:
        if not self.enabled or direction == 0:
            return False
        try:
            pyautogui.keyDown("ctrl")
            pyautogui.scroll(direction)
            pyautogui.keyUp("ctrl")
            return True
        except pyautogui.FailSafeException:
            try:
                pyautogui.keyUp("ctrl")
            except pyautogui.FailSafeException:
                pass
            self.disable()
            return False
