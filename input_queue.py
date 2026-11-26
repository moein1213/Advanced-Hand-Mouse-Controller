"""Thread-safe command queue with emergency-stop clearing."""

from __future__ import annotations

from collections import deque
from threading import Lock

from commands import Command


class InputQueue:
    def __init__(self) -> None:
        self._items: deque[Command] = deque()
        self._lock = Lock()

    def put(self, command: Command) -> bool:
        with self._lock:
            if command.is_emergency:
                self._items.clear()
                self._items.append(command)
                return True
            self._items.append(command)
            return True

    def get(self) -> Command | None:
        with self._lock:
            return self._items.popleft() if self._items else None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
