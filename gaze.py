"""Calibrated gaze-to-screen mapping with a safe uncalibrated state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np


@dataclass
class GazeCalibrator:
    minimum_samples: int = 9
    features: list[tuple[float, ...]] = field(default_factory=list)
    targets: list[tuple[float, float]] = field(default_factory=list)
    coefficients: np.ndarray | None = None

    @property
    def ready(self) -> bool:
        return self.coefficients is not None and len(self.features) >= self.minimum_samples

    def reset(self) -> None:
        self.features.clear()
        self.targets.clear()
        self.coefficients = None

    def add_sample(self, feature: Sequence[float], target: tuple[float, float]) -> bool:
        if len(feature) < 2:
            raise ValueError("gaze feature vector is too short")
        self.features.append(tuple(float(value) for value in feature))
        self.targets.append((float(target[0]), float(target[1])))
        if len(self.features) < self.minimum_samples:
            return False
        design = np.asarray([[1.0, *values] for values in self.features], dtype=float)
        outputs = np.asarray(self.targets, dtype=float)
        self.coefficients, _, _, _ = np.linalg.lstsq(design, outputs, rcond=None)
        return True

    def predict(self, feature: Sequence[float]) -> tuple[float, float] | None:
        if not self.ready:
            return None
        vector = np.asarray([[1.0, *feature]], dtype=float)
        prediction = vector @ self.coefficients
        x, y = prediction[0]
        return max(0.0, min(1.0, float(x))), max(0.0, min(1.0, float(y)))
