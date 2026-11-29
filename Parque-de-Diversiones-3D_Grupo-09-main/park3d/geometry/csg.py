"""Geometría constructiva de sólidos con funciones de distancia con signo.

Cada forma devuelve una distancia negativa dentro, cero en la frontera y positiva
fuera. Las operaciones combinan esas distancias:

    unión          min(a, b)
    intersección   max(a, b)
    diferencia     max(a, −b)

El signo resultante clasifica cualquier punto con exactitud. La magnitud solo es
una cota de la distancia real, suficiente para interpolar la frontera.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

Point2 = tuple[float, float]
Point3 = tuple[float, float, float]


class Shape:
    """Región del plano; las subclases definen distance(p)."""

    def distance(self, point: Point2) -> float:
        raise NotImplementedError

    def contains(self, point: Point2) -> bool:
        return self.distance(point) <= 0.0

    def __or__(self, other: Shape) -> Shape:
        return Union(self, other)

    def __and__(self, other: Shape) -> Shape:
        return Intersection(self, other)

    def __sub__(self, other: Shape) -> Shape:
        return Difference(self, other)


@dataclass(frozen=True)
class Circle(Shape):
    cx: float
    cy: float
    radius: float

    def distance(self, point: Point2) -> float:
        return hypot(point[0] - self.cx, point[1] - self.cy) - self.radius


@dataclass(frozen=True)
class Box(Shape):
    """Rectángulo alineado con los ejes, dado por su centro y sus semilados."""

    cx: float
    cy: float
    half_width: float
    half_height: float

    def distance(self, point: Point2) -> float:
        dx = abs(point[0] - self.cx) - self.half_width
        dy = abs(point[1] - self.cy) - self.half_height
        outside = hypot(max(dx, 0.0), max(dy, 0.0))
        return outside + min(max(dx, dy), 0.0)


@dataclass(frozen=True)
class HalfPlane(Shape):
    """Semiplano y ≥ altura."""

    height: float

    def distance(self, point: Point2) -> float:
        return self.height - point[1]


@dataclass(frozen=True)
class Union(Shape):
    left: Shape
    right: Shape

    def distance(self, point: Point2) -> float:
        return min(self.left.distance(point), self.right.distance(point))


@dataclass(frozen=True)
class Intersection(Shape):
    left: Shape
    right: Shape

    def distance(self, point: Point2) -> float:
        return max(self.left.distance(point), self.right.distance(point))


@dataclass(frozen=True)
class Difference(Shape):
    left: Shape
    right: Shape

    def distance(self, point: Point2) -> float:
        return max(self.left.distance(point), -self.right.distance(point))


@dataclass(frozen=True)
class Extrusion:
    """Sólido obtenido al extruir una región entre los planos z0 y z1."""

    profile: Shape
    z0: float
    z1: float

    def distance(self, point: Point3) -> float:
        middle, half = (self.z0 + self.z1) / 2, (self.z1 - self.z0) / 2
        return max(self.profile.distance(point[:2]), abs(point[2] - middle) - half)

    def contains(self, point: Point3) -> bool:
        return self.distance(point) <= 0.0


def gradient(shape: Shape, point: Point2, step: float = 1e-4) -> Point2:
    """Dirección exterior de la frontera, estimada con diferencias centradas."""
    x, y = point
    gx = shape.distance((x + step, y)) - shape.distance((x - step, y))
    gy = shape.distance((x, y + step)) - shape.distance((x, y - step))
    length = hypot(gx, gy)
    return (gx / length, gy / length) if length > 1e-12 else (0.0, 0.0)


def polygonize(shape: Shape, bounds: tuple[float, float, float, float], step: float
               ) -> tuple[list[tuple[Point2, Point2]], list[tuple[Point2, Point2, Point2]]]:
    """Marching squares: devuelve los segmentos de frontera y los triángulos del interior.

    En cada celda se recorre el borde; se conservan las esquinas interiores y los
    cortes con la frontera, interpolados linealmente entre las distancias.
    """
    xmin, ymin, xmax, ymax = bounds
    columns, rows = max(1, round((xmax - xmin) / step)), max(1, round((ymax - ymin) / step))
    dx, dy = (xmax - xmin) / columns, (ymax - ymin) / rows
    values = [[shape.distance((xmin + i * dx, ymin + j * dy)) for j in range(rows + 1)] for i in range(columns + 1)]
    segments, triangles = [], []
    for i in range(columns):
        for j in range(rows):
            corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            polygon, cuts = [], []
            for k in range(4):
                (ai, aj), (bi, bj) = corners[k], corners[(k + 1) % 4]
                a, b = values[ai][aj], values[bi][bj]
                pa = (xmin + ai * dx, ymin + aj * dy)
                pb = (xmin + bi * dx, ymin + bj * dy)
                if a <= 0:
                    polygon.append(pa)
                if (a <= 0) != (b <= 0):
                    t = a / (a - b)
                    cut = (pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]))
                    polygon.append(cut)
                    cuts.append(cut)
            for k in range(1, len(polygon) - 1):
                triangles.append((polygon[0], polygon[k], polygon[k + 1]))
            if len(cuts) == 2:
                segments.append((cuts[0], cuts[1]))
            elif len(cuts) == 4:
                # Celda ambigua: el valor central decide cómo se unen los cuatro cortes.
                center = shape.distance((xmin + (i + 0.5) * dx, ymin + (j + 0.5) * dy))
                inside_first = values[i][j] <= 0
                if (center <= 0) == inside_first:
                    segments += [(cuts[0], cuts[1]), (cuts[2], cuts[3])]
                else:
                    segments += [(cuts[1], cuts[2]), (cuts[3], cuts[0])]
    return segments, triangles


def area(triangles: list[tuple[Point2, Point2, Point2]]) -> float:
    return sum(abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2 for a, b, c in triangles)
