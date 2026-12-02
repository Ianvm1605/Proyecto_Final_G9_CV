"""Diseño editable del parque: ubicación de atracciones, casetas, mobiliario y senderos.

Todo lo que el editor del plano puede mover vive aquí como datos. La escena 3D, las
cámaras y el editor leen las posiciones de este modelo en lugar de constantes, y un
diseño completo se guarda o se abre como JSON. Las plantillas son diseños de partida.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from math import cos, dist, hypot, radians, sin
from pathlib import Path

from park3d.geometry.curves import sample_bezier

Point2 = tuple[float, float]

LAYOUT_FOLDER = Path(__file__).resolve().parents[2] / "assets" / "layouts"
LAYOUT_LIMIT_X, LAYOUT_LIMIT_Z = (-20.5, 20.5), (-19.0, 12.5)
KIOSK_LABELS = ("BOCADOS", "RECUERDOS", "CAFÉ DEL PARQUE", "HELADOS", "BOLETOS", "JUEGOS")
KIOSK_COLORS = ((0.61, 0.33, 0.27), (0.36, 0.51, 0.45), (0.49, 0.56, 0.60), (0.70, 0.52, 0.28),
                (0.45, 0.38, 0.58), (0.55, 0.42, 0.33))
PROP_KINDS = ("bench", "lamp", "tree", "flowers")
PROP_NAMES = {"bench": "Banco", "lamp": "Farol", "tree": "Árbol", "flowers": "Macizo de flores"}
# Radio de la huella de cada elemento en el plano (m), para comprobar choques y el cerco.
FOOTPRINT = {"kiosk": 1.25, "bench": 0.4, "lamp": 0.15, "tree": 0.5, "flowers": 0.4, "carousel": 2.3,
             "wheel": 1.6}
MAJOR = ("wheel", "carousel", "kiosk")
TRACK_CLEARANCE = 0.55     # separación mínima entre una huella y el eje del riel
FIXED_OBSTACLES = (        # piezas fijas del terreno: fuente y plaza, laguna, bóveda, mirador
    ("Fuente", (0.0, -0.63), 1.6), ("Laguna", (13.6, 4.25), 3.3), ("Bóveda", (0.0, 8.95), 2.4),
    ("Mirador", (14.6, 8.9), 2.4),
)


@dataclass
class Kiosk:
    x: float
    z: float
    angle: float = 0.0
    label: str = "BOCADOS"
    color: tuple[float, float, float] = (0.61, 0.33, 0.27)


@dataclass
class Prop:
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
        """Punto a una fracción de la longitud de arco y su rumbo, para los visitantes."""
        points = self.samples(40)
        lengths = [dist(a, b) for a, b in zip(points, points[1:])]
        target = max(0.0, min(1.0, fraction)) * sum(lengths)
        for (a, b), step in zip(zip(points, points[1:]), lengths):
            if target <= step or step == lengths[-1]:
                t = 0.0 if step < 1e-9 else min(1.0, target / step)
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), _heading(a, b)
            target -= step
        return points[-1], _heading(points[-2], points[-1])


def _heading(a: Point2, b: Point2) -> float:
    from math import atan2, degrees
    return degrees(atan2(b[0] - a[0], b[1] - a[1]))


@dataclass
class ParkLayout:
    name: str = "Clásico"
    wheel: Point2 = (7.0, -7.0)
    carousel: Point2 = (-7.1, 5.5)
    kiosks: list[Kiosk] = field(default_factory=list)
    props: list[Prop] = field(default_factory=list)
    paths: list[Path_] = field(default_factory=list)

    # ------------------------------------------------------------------ persistencia
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> ParkLayout:
        return cls(
            name=data.get("name", "Diseño"),
            wheel=tuple(data["wheel"]), carousel=tuple(data["carousel"]),
            kiosks=[Kiosk(k["x"], k["z"], k.get("angle", 0.0), k.get("label", "BOCADOS"), tuple(k.get("color", KIOSK_COLORS[0])))
                    for k in data.get("kiosks", [])],
            props=[Prop(p["kind"], p["x"], p["z"], p.get("angle", 0.0), p.get("scale", 1.0))
                   for p in data.get("props", []) if p.get("kind") in PROP_KINDS],
            paths=[Path_(p["width"], [tuple(c) for c in p["controls"]]) for p in data.get("paths", [])
                   if len(p.get("controls", [])) == 4],
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> ParkLayout:
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def key(self) -> str:
        """Firma del diseño: cambia cuando se mueve, agrega o quita cualquier elemento."""
        return json.dumps(self.to_dict(), sort_keys=True)

    # ------------------------------------------------------------------ edición
    @staticmethod
    def clamp(point: Point2) -> Point2:
        x, z = point
        return (round(max(LAYOUT_LIMIT_X[0], min(LAYOUT_LIMIT_X[1], x)), 2),
                round(max(LAYOUT_LIMIT_Z[0], min(LAYOUT_LIMIT_Z[1], z)), 2))

    def add_kiosk(self, point: Point2) -> int:
        used = {kiosk.label for kiosk in self.kiosks}
        label = next((name for name in KIOSK_LABELS if name not in used), KIOSK_LABELS[len(self.kiosks) % 6])
        color = KIOSK_COLORS[KIOSK_LABELS.index(label) % len(KIOSK_COLORS)]
        self.kiosks.append(Kiosk(*self.clamp(point), 0.0, label, color))
        return len(self.kiosks) - 1

    def add_prop(self, kind: str, point: Point2) -> int:
        self.props.append(Prop(kind, *self.clamp(point), 0.0, 1.0))
        return len(self.props) - 1

    def add_path(self, point: Point2) -> int:
        x, z = self.clamp(point)
        self.paths.append(Path_(1.6, [(x - 3.0, z), (x - 1.0, z + 1.5), (x + 1.0, z - 1.5), (x + 3.0, z)]))
        return len(self.paths) - 1

    def items(self):
        """Elementos con huella: (tipo, índice, nombre, centro, radio)."""
        yield "wheel", 0, "Rueda panorámica", self.wheel, FOOTPRINT["wheel"]
        yield "carousel", 0, "Carrusel", self.carousel, FOOTPRINT["carousel"]
        for index, kiosk in enumerate(self.kiosks):
            yield "kiosk", index, f"Caseta {kiosk.label.title()}", (kiosk.x, kiosk.z), FOOTPRINT["kiosk"]
        for index, prop in enumerate(self.props):
            yield "prop", index, PROP_NAMES[prop.kind], (prop.x, prop.z), FOOTPRINT[prop.kind] * prop.scale


def inside_convex(point: Point2, polygon: list[Point2], margin: float = 0.0) -> bool:
    """Un punto está dentro de un polígono convexo antihorario si queda a la izquierda de cada borde."""
    if len(polygon) < 3:
        return False
    px, pz = point
    for (ax, az), (bx, bz) in zip(polygon, polygon[1:] + polygon[:1]):
        length = hypot(bx - ax, bz - az)
        if length < 1e-9:
            continue
        if ((bx - ax) * (pz - az) - (bz - az) * (px - ax)) / length < margin:
            return False
    return True


def layout_issues(layout: ParkLayout, hull: list[Point2], track: list[Point2]) -> dict[tuple[str, int], list[str]]:
    """Problemas de cada elemento: fuera del cerco, choque con el riel o con otro elemento.

    Las huellas son círculos: dos elementos chocan si la distancia entre centros es menor que
    la suma de sus radios; el riel, si algún punto del eje queda dentro de la huella ampliada.
    El mobiliario (bancos, faroles, árboles y flores) no se compara entre sí, solo con las
    atracciones y las casetas.
    """
    items = list(layout.items())
    issues: dict[tuple[str, int], list[str]] = {}
    for kind, index, _, center, radius in items:
        found = []
        if not inside_convex(center, hull, radius * 0.6):
            found.append("Fuera del cerco")
        if any(dist(center, point) < radius + TRACK_CLEARANCE for point in track[::2]):
            found.append("Choca con el riel")
        for name, fixed, fixed_radius in FIXED_OBSTACLES:
            if dist(center, fixed) < radius + fixed_radius - 0.2:
                found.append(f"Choca con {name.lower()}")
        for other_kind, other_index, other_name, other_center, other_radius in items:
            if (other_kind, other_index) == (kind, index):
                continue
            if kind not in MAJOR and other_kind not in MAJOR:
                continue          # el mobiliario puede quedar junto a otro mobiliario
            if dist(center, other_center) < radius + other_radius - 0.3:
                found.append(f"Choca con {other_name.lower()}")
        if found:
            issues[(kind, index)] = sorted(set(found))
    return issues


# ------------------------------------------------------------------ plantillas
def _classic() -> ParkLayout:
    kiosks = [Kiosk(-9.8, -2.0, 0.0, "BOCADOS", KIOSK_COLORS[0]), Kiosk(10.4, 7.7, 0.0, "RECUERDOS", KIOSK_COLORS[1]),
              Kiosk(-8.7, -8.4, 0.0, "CAFÉ DEL PARQUE", KIOSK_COLORS[2])]
    benches = ((-2.75, 2.25, 125), (2.65, -1.95, -55), (-2.70, -2.06, 42), (3.95, 6.34, -30), (-8.76, -0.71, 0),
               (6.51, -5.12, 150), (-4.56, -11.3, -60), (-2.61, -11.27, 60), (18.99, 2.62, -31), (17.54, 7.05, -58))
    lamps = ((-2.12, 12.35), (2.12, 12.35), (-1.97, 6.48), (1.94, 5.21), (-5.1, 3.58), (-3.54, -2.82), (2.84, -4.34),
             (7.91, -4.93), (8.92, 7.08), (-8.9, -1.05), (-7.4, -7.93), (-9.4, 2.7), (11.5, 9.05), (16.2, 11.1),
             (18.15, 5.8), (-5.65, -10.87))
    trees = ((-10.75, -7.42, 1.42), (-15.7, -4.0, 1.36), (-15.65, 3.7, 1.10), (-14.2, 6.3, 1.13), (-11, 10.4, 1.42),
             (-8.0, 12.1, 1.09), (-5.3, 12.64, 0.96), (5.0, 12.2, 0.90), (9.8, 10.8, 1.0), (16.9, 11.4, 1.08),
             (19.15, 6.2, 0.98), (12.8, -6.5, 1.35), (12.5, -9.8, 1.42), (9.1, -10.9, 1.28), (3.5, -10.6, 0.95),
             (-1.8, -12.20, 1.18), (-6.1, -12.43, 1.34), (-9.3, -11.2, 1.32), (-4.1, 1.6, 0.74), (3.8, -3.3, 0.78),
             (3.3, 7.0, 0.84), (8.8, -3.4, 0.83), (-16.7, -8.1, 1.30), (-16.2, -11.8, 1.15), (-13.4, -15.9, 1.44),
             (-7.4, -17.5, 1.10), (2.0, -17.0, 1.26), (7.4, -16.9, 0.96), (11.1, -17.35, 1.22), (15.25, -16.65, 1.27),
             (18.45, -13.6, 0.97), (19.25, -7.7, 0.97), (18.7, -2.4, 1.27), (18.1, 0.52, 0.92), (11.3, 0.9, 0.83))
    flowers = ((-4, 11.95, 1.5), (4, 12.05, 1.5), (-3.5, 5.0, 1.3), (2.7, 4.3, 1.4), (8.7, 6.3, 1.0),
               (-4, -3.0, 1.1), (2.0, -8.5, 1.3), (-9, -5.5, 1.6), (5.7, -10.6, 1.7), (10.0, 3.0, 1.0),
               (-4.0, -10.3, 1.26), (-3.8, -12.25, 1.45), (17.8, 8.8, 1.31), (17.6, 10.6, 1.15), (19.35, 3.6, 1.14),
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
    return ParkLayout("Clásico", (7.0, -7.0), (-7.1, 5.5), kiosks, props, paths)


def _rotated(layout: ParkLayout, name: str, wheel: Point2, carousel: Point2, kiosks, keep_props) -> ParkLayout:
    new = ParkLayout(name, wheel, carousel, [Kiosk(*k) for k in kiosks],
                     [p for p in layout.props if keep_props(p)], [Path_(p.width, list(p.controls)) for p in layout.paths])
    return new


def _plaza() -> ParkLayout:
    """Feria: las atracciones intercambian su lugar y las casetas forman una calle de comidas."""
    base = _classic()
    kiosks = ((-9.6, -1.6, 90.0, "BOCADOS", KIOSK_COLORS[0]), (-9.6, -5.0, 90.0, "HELADOS", KIOSK_COLORS[3]),
              (-9.6, -8.4, 90.0, "CAFÉ DEL PARQUE", KIOSK_COLORS[2]), (10.4, 7.7, 0.0, "RECUERDOS", KIOSK_COLORS[1]))
    return _rotated(base, "Feria", (-6.6, 5.2), (7.2, -6.6), kiosks,
                    lambda p: not (p.kind == "flowers" and p.x < -7) and not (p.kind == "tree" and p.x < -9 and -9 < p.z < 0)
                    and not (p.kind in ("bench", "lamp") and (dist((p.x, p.z), (7.2, -6.6)) < 2.9
                                                            or (p.x < -8 and -2 < p.z < 0))))


def _garden() -> ParkLayout:
    """Jardín: menos casetas, más árboles y flores en el centro."""
    base = _classic()
    props = [p for p in base.props if p.kind != "bench" or p.x > -5]
    extra = [Prop("tree", x, z, 0.0, s) for x, z, s in ((-3.6, -6.8, 1.2), (4.6, 2.6, 1.0), (-6.0, 2.4, 0.9))]
    extra += [Prop("flowers", x, z, 0.0, s) for x, z, s in ((-1.2, 3.4, 1.4), (1.6, -5.2, 1.2), (4.4, 1.6, 1.1))]
    return ParkLayout("Jardín", (7.0, -7.0), (-7.1, 5.5), [Kiosk(10.4, 7.7, 0.0, "RECUERDOS", KIOSK_COLORS[1])],
                      props + extra, [Path_(p.width, list(p.controls)) for p in base.paths])


TEMPLATES = (_classic, _plaza, _garden)


def template(index: int) -> ParkLayout:
    return TEMPLATES[index % len(TEMPLATES)]()


def walker_route(path: Path_, seconds: float, index: int) -> tuple[Point2, float]:
    """Ida y vuelta a 0,61 m/s sobre la longitud de arco del sendero."""
    length = max(1e-6, path.length())
    phase = (seconds * 0.61 / length + index * 0.251 + 0.15) % 2
    point, heading = path.point_at(1 - abs(1 - phase))
    return point, heading + (180 if phase > 1 else 0)


def footprint_circle(center: Point2, radius: float, steps: int = 24) -> list[Point2]:
    return [(center[0] + radius * cos(radians(360 * i / steps)), center[1] + radius * sin(radians(360 * i / steps)))
            for i in range(steps)]


def free_spot(layout: ParkLayout, hull: list[Point2], track: list[Point2], radius: float,
              start: Point2 = (2.0, -4.0)) -> Point2:
    """Primer lugar libre en una espiral alrededor de start: dentro del cerco, lejos del riel y de lo demás."""
    taken = [(center, other) for _, _, _, center, other in layout.items()]
    taken += [(center, other) for _, center, other in FIXED_OBSTACLES]
    for step in range(400):
        angle, distance = step * 2.4, 0.45 * step ** 0.5 * 2
        point = layout.clamp((start[0] + distance * cos(angle), start[1] + distance * sin(angle)))
        if not inside_convex(point, hull, radius):
            continue
        if any(dist(point, sample) < radius + TRACK_CLEARANCE for sample in track[::2]):
            continue
        if all(dist(point, center) >= radius + other for center, other in taken):
            return point
    return start
