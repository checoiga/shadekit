"""3D scene: roofs, obstacles and PV modules down to the cell.

World frame: x = east, y = north, z = up, in metres. A plane's azimuth is the
compass direction its front faces (180 = south); its tilt is measured from
horizontal.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

DEG = math.pi / 180.0
Vec = tuple[float, float, float]


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a: Vec, k: float) -> Vec:
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def plane_axes(tilt: float, azimuth: float) -> tuple[Vec, Vec, Vec]:
    """(u, v, n): u along the horizontal edge, v up the slope, n the front normal.

    Standing in front of the plane and looking at it, u points to the right,
    so u x v = n and a rectangle's corner is its lower-left corner.
    """
    t, a = tilt * DEG, azimuth * DEG
    u = (-math.cos(a), math.sin(a), 0.0)
    v = (-math.sin(a) * math.cos(t), -math.cos(a) * math.cos(t), math.sin(t))
    n = (math.sin(a) * math.sin(t), math.cos(a) * math.sin(t), math.cos(t))
    return u, v, n


@dataclass(frozen=True)
class Rect:
    """A planar rectangle: corner + width along u + length along v."""

    corner: Vec
    width: float
    length: float
    tilt: float
    azimuth: float

    def axes(self) -> tuple[Vec, Vec, Vec]:
        return plane_axes(self.tilt, self.azimuth)

    def point(self, s: float, t: float) -> Vec:
        """Point at local coordinates s (along u, metres) and t (along v)."""
        u, v, _ = self.axes()
        return add(self.corner, add(scale(u, s), scale(v, t)))

    def corners(self) -> list[Vec]:
        return [self.point(0, 0), self.point(self.width, 0),
                self.point(self.width, self.length), self.point(0, self.length)]

    def local(self, p: Vec) -> tuple[float, float, float]:
        """(s, t, height above the plane) of a world point."""
        u, v, n = self.axes()
        d = sub(p, self.corner)
        return dot(d, u), dot(d, v), dot(d, n)

    def contains_local(self, s: float, t: float, tol: float = 1e-6) -> bool:
        return -tol <= s <= self.width + tol and -tol <= t <= self.length + tol

    @property
    def area(self) -> float:
        return self.width * self.length


@dataclass(frozen=True)
class Roof:
    name: str
    surface: Rect


@dataclass(frozen=True)
class Box:
    """Upright box (water tank base, parapet, stair housing, neighbour wall)."""

    name: str
    center_x: float
    center_y: float
    base_z: float
    size_x: float
    size_y: float
    height: float
    rotation: float = 0.0     # degrees, counter-clockwise about z

    def footprint(self) -> list[tuple[float, float]]:
        c, s = math.cos(self.rotation * DEG), math.sin(self.rotation * DEG)
        hx, hy = self.size_x / 2, self.size_y / 2
        return [(self.center_x + c * x - s * y, self.center_y + s * x + c * y)
                for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]

    @property
    def top_z(self) -> float:
        return self.base_z + self.height


@dataclass(frozen=True)
class Cylinder:
    """Upright cylinder (water tank, chimney, pole)."""

    name: str
    center_x: float
    center_y: float
    base_z: float
    radius: float
    height: float

    @property
    def top_z(self) -> float:
        return self.base_z + self.height


Obstacle = Box | Cylinder


@dataclass(frozen=True)
class CellLayout:
    """Cells of one module: columns across the width, rows along the length.

    Bypass diodes split the columns into equal groups (substrings).
    """

    columns: int
    rows: int
    bypass_diodes: int

    def substring_of(self, column: int) -> int:
        per = self.columns // self.bypass_diodes
        return min(self.bypass_diodes - 1, column // per)


@dataclass(frozen=True)
class Cell:
    column: int
    row: int
    substring: int
    center: Vec


@dataclass(frozen=True)
class PlacedModule:
    array: str
    index: int
    row: int
    column: int
    model: str
    surface: Rect
    cells: CellLayout
    landscape: bool = False

    def cell_centers(self) -> list[Cell]:
        """Cell centres; cell columns run across the module's short side.

        Portrait: the short side lies along the rectangle's width (u).
        Landscape: it lies along the rectangle's length (v).
        """
        out = []
        cols, rows = self.cells.columns, self.cells.rows
        for col in range(cols):
            for row in range(rows):
                a, b = (col + 0.5) / cols, (row + 0.5) / rows
                if self.landscape:
                    s, t = b * self.surface.width, a * self.surface.length
                else:
                    s, t = a * self.surface.width, b * self.surface.length
                out.append(Cell(col, row, self.cells.substring_of(col), self.surface.point(s, t)))
        return out


@dataclass
class Scene:
    roofs: list[Roof] = field(default_factory=list)
    obstacles: list[Obstacle] = field(default_factory=list)
    modules: list[PlacedModule] = field(default_factory=list)
