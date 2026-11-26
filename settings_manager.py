"""Transactional in-memory settings snapshots with JSON persistence."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from settings import load_settings, save_settings


class SettingsManager:
    def __init__(self, initial: dict[str, Any] | None = None) -> None:
        self.values = deepcopy(initial if initial is not None else load_settings())
        self._snapshot: dict[str, Any] | None = None

    def snapshot(self) -> dict[str, Any]:
        self._snapshot = deepcopy(self.values)
        return deepcopy(self._snapshot)

    def restore(self) -> dict[str, Any]:
        if self._snapshot is None:
            raise RuntimeError("no settings snapshot exists")
        self.values = deepcopy(self._snapshot)
        return deepcopy(self.values)

    def update(self, values: dict[str, Any]) -> None:
        candidate = deepcopy(self.values)
        candidate.update(values)
        self._validate(candidate)
        self.values = candidate

    def save(self) -> None:
        save_settings(self.values)

    @staticmethod
    def _validate(values: dict[str, Any]) -> None:
        if "cursor_speed" in values and float(values["cursor_speed"]) <= 0:
            raise ValueError("cursor_speed must be positive")
        if "stabilizer_strength" in values and not 0 <= float(values["stabilizer_strength"]) <= 100:
            raise ValueError("stabilizer_strength must be between 0 and 100")
