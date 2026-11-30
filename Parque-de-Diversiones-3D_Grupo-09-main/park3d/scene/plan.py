"""Plano del parque: cerco por envolvente convexa y parterres recortados y rellenados."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import cos, sin, tau

from park3d.geometry.clipping import polygon_area, sutherland_hodgman
from park3d.geometry.hull import graham_scan
from park3d.geometry.raster import scanline_fill
from park3d.geometry.transforms import multiply3, rotate2, scale2, transform2, translate2

Point2 = tuple[float, float]

PLAN_LIMIT_X, PLAN_LIMIT_Z = (-21.0, 21.0), (-19.5, 14.5)   # zona llana del terreno
GATE_GAP = 2.45            # el cerco se abre frente a la portada (|x| < 2.45 en el borde norte)
TILE = 0.5                 # tamaño de celda del relleno scan-line (m)
ZONE_SCALE_RANGE = (0.5, 2.0)
MIN_FENCE_POSTS = 3
# Postes del cerco. El borde norte pasa justo detrás de la portada (z = 13.04).
DEFAULT_FENCE = ((-15.6, 13.1), (-18.0, 11.6), (-18.0, -15.3), (-15.5, -18.4), (16.4, -18.4),
                 (20.0, -15.0), (20.0, 11.6), (17.6, 13.1))


def _blob(radius: float, count: int, wobble: tuple[float, ...]) -> list[Point2]:
    return [(radius * wobble[i % len(wobble)] * cos(tau * i / count),
             radius * wobble[i % len(wobble)] * sin(tau * i / count)) for i in range(count)]


@dataclass
class Zone:
    """Parterre: forma local + transformación T(x, z) · R(ángulo) · S(escala)."""

    name: str
    hue: float
    shape: list[Point2]
    x: float
    z: float
    angle: float = 0.0
    scale: float = 1.0
    home: tuple[float, float, float, float] = field(init=False)

    def __post_init__(self) -> None:
        self.home = (self.x, self.z, self.angle, self.scale)

    def matrix(self) -> list[list[float]]:
        return multiply3(translate2(self.x, self.z), multiply3(rotate2(self.angle), scale2(self.scale, self.scale)))

    def polygon(self) -> list[Point2]:
        matrix = self.matrix()
        return [transform2(point, matrix) for point in self.shape]

    def reset(self) -> None:
        self.x, self.z, self.angle, self.scale = self.home

    def key(self) -> tuple:
        return (self.name, round(self.x, 3), round(self.z, 3), round(self.angle, 2), round(self.scale, 3))


def default_zones() -> list[Zone]:
    return [
        Zone("Jardín oeste", 330.0, _blob(2.6, 7, (1.0, 0.82, 1.08, 0.9)), -17.2, -1.2),
        Zone("Jardín este", 48.0, _blob(2.3, 6, (1.0, 1.15, 0.85)), 19.3, -5.6, 15.0),
        Zone("Parterre sur", 265.0, [(-3.2, -1.2), (3.2, -1.2), (3.2, 1.2), (-3.2, 1.2)], 5.2, -18.0),
    ]


def fence_hull(posts: list[Point2]) -> list[Point2]:
    """Envolvente convexa de Graham, en sentido antihorario."""
    return graham_scan(posts)


def clip_zone(zone: Zone, hull: list[Point2]) -> list[Point2]:
    """Sutherland–Hodgman necesita una ventana convexa: la envolvente lo es."""
    return sutherland_hodgman(zone.polygon(), hull) if len(hull) >= 3 else []


def fill_tiles(polygon: list[Point2]) -> list[Point2]:
    """Relleno scan-line en una cuadrícula de TILE metros: centro de cada baldosa."""
    if len(polygon) < 3:
        return []
    cells = scanline_fill([(x / TILE, z / TILE) for x, z in polygon])
    return [(x * TILE, z * TILE) for x, z in cells]


def point_in_polygon(point: Point2, polygon: list[Point2]) -> bool:
    """Regla par-impar: un rayo horizontal cruza el borde un número impar de veces si el punto está dentro."""
    x, z = point
    inside = False
    for (ax, az), (bx, bz) in zip(polygon, polygon[1:] + polygon[:1]):
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            inside = not inside
    return inside


def zone_report(zone: Zone, hull: list[Point2]) -> dict:
    clipped = clip_zone(zone, hull)
    return {"area": polygon_area(zone.polygon()), "kept": polygon_area(clipped) if clipped else 0.0,
            "clipped": clipped, "tiles": fill_tiles(clipped)}
