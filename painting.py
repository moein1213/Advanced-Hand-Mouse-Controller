"""Hardware-independent digital painting stroke engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Brush:
    size: float = 10.0
    opacity: float = 1.0
    hardness: float = 1.0
    flow: float = 1.0
    color: tuple[int, int, int] = (0, 0, 0)
    eraser: bool = False


@dataclass(frozen=True)
class StrokePoint:
    x: float
    y: float
    z: float
    timestamp: float
    pressure: float
    velocity: float


@dataclass
class Stroke:
    brush: Brush
    points: list[StrokePoint] = field(default_factory=list)


class PaintingEngine:
    def __init__(self) -> None:
        self.active: Stroke | None = None
        self.strokes: list[Stroke] = []
        self.redo_stack: list[Stroke] = []

    def begin(self, point: StrokePoint, brush: Brush) -> None:
        if self.active is not None:
            self.end()
        self.active = Stroke(brush, [point])
        self.redo_stack.clear()

    def append(self, point: StrokePoint) -> bool:
        if self.active is None:
            return False
        self.active.points.append(point)
        return True

    def end(self) -> Stroke | None:
        stroke = self.active
        if stroke is not None and stroke.points:
            self.strokes.append(stroke)
        self.active = None
        return stroke

    def undo(self) -> Stroke | None:
        if not self.strokes:
            return None
        stroke = self.strokes.pop()
        self.redo_stack.append(stroke)
        return stroke

    def redo(self) -> Stroke | None:
        if not self.redo_stack:
            return None
        stroke = self.redo_stack.pop()
        self.strokes.append(stroke)
        return stroke

    def export(self) -> dict[str, Any]:
        return {"strokes": [{"brush": asdict(stroke.brush), "points": [asdict(point) for point in stroke.points]} for stroke in self.strokes]}
