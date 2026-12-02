"""Diseño editable del parque: ubicación de las atracciones, las casetas, los senderos y las personas.

Lo que el editor del plano puede cambiar vive aquí como datos. La escena 3D, las cámaras y el
editor leen las posiciones de este modelo en lugar de constantes. Los bancos, los faroles, los
árboles y las flores forman parte del escenario y no se editan.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from math import atan2, degrees, dist

from park3d.geometry.curves import sample_bezier

Point2 = tuple[float, float]

LAYOUT_LIMIT_X, LAYOUT_LIMIT_Z = (-20.5, 20.5), (-19.0, 12.5)
KIOSK_LABELS = ("BOCADOS", "RECUERDOS", "CAFÉ DEL PARQUE", "HELADOS", "BOLETOS", "JUEGOS")
KIOSK_COLORS = ((0.61, 0.33, 0.27), (0.36, 0.51, 0.45), (0.49, 0.56, 0.60), (0.70, 0.52, 0.28),
                (0.45, 0.38, 0.58), (0.55, 0.42, 0.33))
WALK_SPEED = 0.61          # m/s de las personas sobre los senderos
NEW_ITEM_SPOT = (2.0, -4.0)


@dataclass
class Kiosk:
    x: float
    z: float
    angle: float = 0.0
    label: str = "BOCADOS"
    color: tuple[float, float, float] = (0.61, 0.33, 0.27)


@dataclass
class Prop:
    """Elemento fijo del escenario: banco, farol, árbol o macizo de flores."""

    kind: str
    x: float
    z: float
    angle: float = 0.0
    scale: float = 1.0


@dataclass
class Path_:
    """Sendero: cinta de ancho dado que sigue una Bézier cúbica de cuatro controles."""

    width: float
    controls: list[Point2]

    def samples(self, count: int = 25) -> list[Point2]:
        return sample_bezier(list(self.controls), count)

    def length(self) -> float:
        points = self.samples(40)
        return sum(dist(a, b) for a, b in zip(points, points[1:]))

    def point_at(self, fraction: float) -> tuple[Point2, float]:
        """Punto a una fracción de la longitud de arco y su rumbo."""
        points = self.samples(40)
        lengths = [dist(a, b) for a, b in zip(points, points[1:])]
        target = max(0.0, min(1.0, fraction)) * sum(lengths)
        for (a, b), step in zip(zip(points, points[1:]), lengths):
            if target <= step:
                t = 0.0 if step < 1e-9 else target / step
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), _heading(a, b)
            target -= step
        return points[-1], _heading(points[-2], points[-1])

    def fraction_of(self, point: Point2) -> float:
        """Fracción de longitud de arco del punto del sendero más cercano al dado."""
        points = self.samples(40)
        lengths = [0.0]
        for a, b in zip(points, points[1:]):
            lengths.append(lengths[-1] + dist(a, b))
        nearest = min(range(len(points)), key=lambda i: dist(points[i], point))
        return lengths[nearest] / max(1e-9, lengths[-1])


@dataclass
class Visitor:
    """Persona que va y vuelve por un sendero; offset fija en qué punto del recorrido está."""

    path: int
    offset: float = 0.0
    look: int = 0


def _heading(a: Point2, b: Point2) -> float:
    return degrees(atan2(b[0] - a[0], b[1] - a[1]))


@dataclass
class ParkLayout:
    wheel: Point2 = (7.0, -7.0)
    carousel: Point2 = (-7.1, 5.5)
    kiosks: list[Kiosk] = field(default_factory=list)
    props: list[Prop] = field(default_factory=list)
    paths: list[Path_] = field(default_factory=list)
    visitors: list[Visitor] = field(default_factory=list)

    def key(self) -> str:
        """Firma del diseño: cambia cuando se mueve, agrega o quita cualquier elemento."""
        return json.dumps(asdict(self), sort_keys=True)

    @staticmethod
    def clamp(point: Point2) -> Point2:
        x, z = point
        return (round(max(LAYOUT_LIMIT_X[0], min(LAYOUT_LIMIT_X[1], x)), 2),
                round(max(LAYOUT_LIMIT_Z[0], min(LAYOUT_LIMIT_Z[1], z)), 2))

    def add_kiosk(self, point: Point2 = NEW_ITEM_SPOT) -> int:
        used = {kiosk.label for kiosk in self.kiosks}
        label = next((name for name in KIOSK_LABELS if name not in used), KIOSK_LABELS[len(self.kiosks) % 6])
        color = KIOSK_COLORS[KIOSK_LABELS.index(label) % len(KIOSK_COLORS)]
        self.kiosks.append(Kiosk(*self.clamp(point), 0.0, label, color))
        return len(self.kiosks) - 1

    def add_path(self, point: Point2 = NEW_ITEM_SPOT) -> int:
        x, z = self.clamp(point)
        self.paths.append(Path_(1.6, [(x - 3.0, z), (x - 1.0, z + 1.5), (x + 1.0, z - 1.5), (x + 3.0, z)]))
        return len(self.paths) - 1

    def add_visitor(self, path: int, offset: float | None = None) -> int | None:
        """Agrega una persona al sendero; sin offset, la ubica en el mayor hueco entre las que ya caminan por él."""
        if not self.paths:
            return None
        path %= len(self.paths)
        if offset is None:
            taken = sorted(v.offset % 2 for v in self.visitors if v.path == path)
            if not taken:
                offset = 0.5
            else:
                gaps = [((b - a) % 2 or 2, a) for a, b in zip(taken, taken[1:] + taken[:1])]
                size, start = max(gaps)
                offset = round((start + size / 2) % 2, 4)
        self.visitors.append(Visitor(path, offset, len(self.visitors)))
        return len(self.visitors) - 1

    def remove_path(self, index: int) -> None:
        """Quita el sendero y a las personas que caminaban por él; las demás conservan su sendero."""
        del self.paths[index]
        self.visitors = [Visitor(v.path - (v.path > index), v.offset, v.look) for v in self.visitors if v.path != index]

    def place_visitor(self, index: int, point: Point2, seconds: float) -> None:
        """Lleva a la persona al sendero más cercano al punto, justo en ese lugar del recorrido."""
        if not self.paths:
            return
        path = min(range(len(self.paths)), key=lambda i: min(dist(point, q) for q in self.paths[i].samples(24)))
        fraction = self.paths[path].fraction_of(point)
        length = max(1e-6, self.paths[path].length())
        visitor = self.visitors[index]
        visitor.path = path
        visitor.offset = round((fraction - seconds * WALK_SPEED / length) % 2, 4)


def walker_route(path: Path_, seconds: float, offset: float) -> tuple[Point2, float]:
    """Ida y vuelta a velocidad constante sobre la longitud de arco del sendero."""
    length = max(1e-6, path.length())
    phase = (seconds * WALK_SPEED / length + offset) % 2
    point, heading = path.point_at(1 - abs(1 - phase))
    return point, heading + (180 if phase > 1 else 0)


def visitor_position(layout: ParkLayout, index: int, seconds: float) -> tuple[Point2, float]:
    visitor = layout.visitors[index]
    return walker_route(layout.paths[visitor.path], seconds, visitor.offset)


def default_layout() -> ParkLayout:
    """Distribución inicial del parque."""
    kiosks = [Kiosk(-9.8, -2.0, 0.0, "BOCADOS", KIOSK_COLORS[0]), Kiosk(10.4, 7.7, 0.0, "RECUERDOS", KIOSK_COLORS[1]),
              Kiosk(-8.7, -8.4, 0.0, "CAFÉ DEL PARQUE", KIOSK_COLORS[2])]
    benches = ((-2.75, 2.25, 125), (2.65, -1.95, -55), (-2.70, -2.06, 42), (3.95, 6.34, -30), (-8.76, -0.71, 0),
               (6.51, -5.12, 150), (-4.56, -11.3, -60), (-2.61, -11.27, 60), (18.99, 2.62, -31), (17.54, 7.05, -58))
    lamps = ((-2.12, 12.35), (2.12, 12.35), (-1.97, 6.48), (1.94, 5.21), (-5.1, 3.58), (-3.54, -2.82), (2.84, -4.34),
             (7.91, -4.93), (8.92, 7.08), (-8.9, -1.05), (-7.4, -7.93), (-8.2, 3.78), (11.5, 9.05), (16.2, 11.1),
             (18.15, 5.8), (-5.65, -10.87))
    trees = ((-10.75, -7.42, 1.42), (-15.7, -4.0, 1.36), (-15.65, 3.7, 1.10), (-14.2, 6.3, 1.13), (-11, 10.4, 1.42),
             (-8.0, 12.1, 1.09), (-5.3, 12.64, 0.96), (5.0, 13.05, 0.90), (9.8, 10.8, 1.0), (16.9, 11.4, 1.08),
             (19.15, 6.2, 0.98), (12.8, -6.5, 1.35), (12.5, -9.8, 1.42), (9.1, -10.9, 1.28), (3.5, -10.6, 0.95),
             (-1.8, -12.20, 1.18), (-6.1, -12.43, 1.34), (-9.3, -11.2, 1.32), (-4.1, 1.6, 0.74), (3.8, -3.3, 0.78),
             (3.3, 7.0, 0.84), (8.8, -3.4, 0.83), (-16.7, -8.1, 1.30), (-16.2, -11.8, 1.15), (-13.4, -15.9, 1.44),
             (-7.4, -17.5, 1.10), (2.0, -17.0, 1.26), (7.4, -16.9, 0.96), (11.1, -17.35, 1.22), (15.25, -16.65, 1.27),
             (18.45, -13.6, 0.97), (19.25, -7.7, 0.97), (18.7, -2.4, 1.27), (18.1, 0.52, 0.92), (11.3, 0.9, 0.83))
    flowers = ((-4, 11.95, 1.5), (4, 12.05, 1.5), (-3.5, 5.0, 1.3), (2.7, 4.3, 1.4), (9, 7.7, 1.25), (8.7, 6.3, 1.0),
               (-4, -3.0, 1.1), (2.0, -8.5, 1.3), (-9, -5.5, 1.6), (5.7, -10.6, 1.7), (10.0, 3.0, 1.0),
               (-4.0, -10.3, 1.26), (-3.8, -12.25, 1.45), (17.8, 8.8, 1.31), (17.0, 10.0, 1.15), (19.35, 3.6, 1.14),
               (17.55, 0.4, 1.4))
    props = ([Prop("bench", x, z, a) for x, z, a in benches] + [Prop("lamp", x, z) for x, z in lamps]
             + [Prop("tree", x, z, 0.0, s) for x, z, s in trees] + [Prop("flowers", x, z, 0.0, s) for x, z, s in flowers])
    paths = [Path_(w, [tuple(p) for p in c]) for w, c in (
        (3.2, ((0, 15), (0, 9), (0, 6), (0, 1))), (2.1, ((0, 0), (-2.0, 1.5), (-3.0, 5.8), (-6.0, 5.6))),
        (2.3, ((1.0, -1), (2.8, -2.0), (1.5, -6.8), (6.9, -7.5))), (1.9, ((2.4, 1.0), (6.0, 1.4), (6.5, 7.8), (10.5, 8.8))),
        (1.55, ((-3, -1), (-5, -3), (-7, -2.1), (-10.5, -2))), (1.4, ((-2.2, 0.43), (-5.2, 2.15), (-8.9, 3.45), (-10.36, 2.14))),
        (1.6, ((-1.5, -2.2), (-3.6, -4.9), (-5.5, -6.4), (-8.8, -8.4))), (1.60, ((10.4, 8.8), (12.8, 9.80), (14.1, 11.2), (16.35, 10.4))),
        (1.45, ((16.35, 10.4), (18.35, 9.4), (18.4, 6.5), (18.55, 3.1))), (1.26, ((-8.8, -8.4), (-8.7, -11.1), (-6.9, -11.2), (-3.7, -11.25))),
        (1.22, ((-3.7, -11.25), (-0.1, -11.2), (1.95, -9.6), (5.26, -8.02))),
    )]
    visitors = [Visitor(index, round(index * 0.251 + 0.15, 4), index) for index in range(8)]
    return ParkLayout((7.0, -7.0), (-7.1, 5.5), kiosks, props, paths, visitors)
