"""Distribución del parque construida por el usuario sobre una cuadrícula.

Cada objeto ocupa un rectángulo de celdas de 1 m. Girarlo 90° intercambia su ancho y su
fondo, de modo que la ocupación sigue siendo exacta y dos objetos nunca se superponen.
La posición en el mundo se obtiene con la matriz homogénea M = T(centro) · R(giro).
"""

from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from itertools import chain
from math import atan2, ceil, degrees, floor
from pathlib import Path

from park3d.geometry.hull import graham_scan
from park3d.geometry.transforms import multiply3, rotate2, transform2, translate2

Point2 = tuple[float, float]
Cell = tuple[int, int]

CELL = 1.0                       # metros por celda
COLUMNS, ROWS = 40, 30           # zona edificable: X ∈ [−20, 20), Z ∈ [−18, 12)
ORIGIN_X, ORIGIN_Z = -20.0, -18.0
FENCE_MARGIN = 0.6               # el cerco pasa a esta distancia de lo construido
GATE_Z = 13.04                   # línea de la portada; el cerco se abre frente a ella
GATE_GAP = 2.45                  # medio ancho del hueco del cerco en la portada
LAYOUT_VERSION = 1
WALK_SPEED = 1.05                 # metros por segundo de simulación


@dataclass(frozen=True)
class ItemType:
    name: str
    width: int                   # celdas a lo largo de X sin girar
    depth: int                   # celdas a lo largo de Z sin girar
    unique: bool = False         # solo puede haber uno en el parque
    fixed: bool = False          # no se mueve ni se borra (la entrada)


CATALOG: dict[str, ItemType] = {
    "entrance": ItemType("Entrada", 6, 4, unique=True, fixed=True),
    "coaster": ItemType("Montaña rusa", 18, 12, unique=True),
    "wheel": ItemType("Rueda panorámica", 8, 4, unique=True),
    "carousel": ItemType("Carrusel", 6, 6, unique=True),
    "kiosk": ItemType("Caseta", 3, 3),
    "fountain": ItemType("Fuente", 3, 3),
    "garden": ItemType("Jardín", 3, 3),
    "tree": ItemType("Árbol", 1, 1),
    "bench": ItemType("Banco", 2, 1),
    "lamp": ItemType("Farol", 1, 1),
    "path": ItemType("Camino", 1, 1),
    "visitor": ItemType("Persona", 1, 1),
}
RIDE_KINDS = ("coaster", "wheel", "carousel")
# La entrada queda centrada en el borde norte, frente a la portada (z ≈ 13).
ENTRANCE_CELL = (COLUMNS // 2 - 3, ROWS - 4)


def cell_center(cell: Cell) -> Point2:
    column, row = cell
    return ORIGIN_X + (column + 0.5) * CELL, ORIGIN_Z + (row + 0.5) * CELL


def world_to_cell(point: Point2) -> Cell:
    x, z = point
    return int((x - ORIGIN_X) // CELL), int((z - ORIGIN_Z) // CELL)


def inside_grid(cell: Cell) -> bool:
    column, row = cell
    return 0 <= column < COLUMNS and 0 <= row < ROWS


def footprint_size(kind: str, rotation: int) -> tuple[int, int]:
    item_type = CATALOG[kind]
    return (item_type.depth, item_type.width) if rotation % 2 else (item_type.width, item_type.depth)


def footprint_cells(kind: str, cell: Cell, rotation: int) -> list[Cell]:
    """Celdas ocupadas; `cell` es la esquina de menor X y menor Z."""
    width, depth = footprint_size(kind, rotation)
    column, row = cell
    return [(column + dx, row + dz) for dz in range(depth) for dx in range(width)]


@dataclass
class Item:
    ident: int
    kind: str
    column: int
    row: int
    rotation: int = 0            # cuartos de vuelta: 0, 1, 2, 3

    @property
    def cell(self) -> Cell:
        return self.column, self.row

    @property
    def size(self) -> tuple[int, int]:
        return footprint_size(self.kind, self.rotation)

    @property
    def angle(self) -> float:
        return 90.0 * self.rotation

    def cells(self) -> list[Cell]:
        return footprint_cells(self.kind, self.cell, self.rotation)

    def center(self) -> Point2:
        width, depth = self.size
        return ORIGIN_X + (self.column + width / 2) * CELL, ORIGIN_Z + (self.row + depth / 2) * CELL

    def matrix(self) -> list[list[float]]:
        """M = T(centro) · R(giro): lleva coordenadas locales del objeto al plano del parque."""
        return multiply3(translate2(*self.center()), rotate2(self.angle))

    def to_world(self, point: Point2) -> Point2:
        return transform2(point, self.matrix())

    def corners(self) -> list[Point2]:
        width, depth = self.size
        x0, z0 = ORIGIN_X + self.column * CELL, ORIGIN_Z + self.row * CELL
        return [(x0, z0), (x0 + width * CELL, z0), (x0 + width * CELL, z0 + depth * CELL), (x0, z0 + depth * CELL)]

    def key(self) -> tuple:
        return self.ident, self.kind, self.column, self.row, self.rotation


class Layout:
    """Lista de objetos del parque más un mapa de ocupación celda → objeto."""

    def __init__(self) -> None:
        self.items: list[Item] = []
        self.occupancy: dict[Cell, int] = {}
        self.visitors: dict[Cell, Item] = {}
        self._visitor_routes: dict[Cell, list[Cell]] = {}
        self._next_ident = 1
        self.revision = 0            # cambia con cada edición (sirve de clave de caché)
        self.clear()

    # ------------------------------------------------------------------ consultas
    def get(self, ident: int) -> Item | None:
        return next((item for item in chain(self.items, self.visitors.values()) if item.ident == ident), None)

    def item_at(self, cell: Cell) -> Item | None:
        ident = self.occupancy.get(cell)
        return None if ident is None else self.get(ident)

    def first(self, kind: str) -> Item | None:
        if kind == "visitor":
            return next(iter(self.visitors.values()), None)
        return next((item for item in self.items if item.kind == kind), None)

    def count(self, kind: str) -> int:
        if kind == "visitor":
            return len(self.visitors)
        return sum(item.kind == kind for item in self.items)

    def has(self, kind: str) -> bool:
        return self.first(kind) is not None

    def check(self, kind: str, cell: Cell, rotation: int = 0, ignore: int | None = None) -> str | None:
        """Motivo por el que no se puede colocar, o None si cabe."""
        if kind not in CATALOG:
            return "Tipo de objeto desconocido."
        if kind == "visitor":
            visitor = self.visitors.get(cell)
            if visitor is not None and visitor.ident != ignore:
                return "Ya hay una persona asignada a esta celda."
            path = self.item_at(cell)
            return None if path is not None and path.kind == "path" else "Coloca a la persona sobre un camino."
        if CATALOG[kind].unique and any(item.kind == kind and item.ident != ignore for item in self.items):
            return f"Ya existe: {CATALOG[kind].name} (solo se permite uno por parque)."
        for target in footprint_cells(kind, cell, rotation):
            if not inside_grid(target):
                return "Se sale del terreno."
            owner = self.occupancy.get(target)
            if owner is not None and owner != ignore:
                return "Choca con otro objeto."
        return None

    # ------------------------------------------------------------------ edición
    def _occupy(self, item: Item) -> None:
        for target in item.cells():
            self.occupancy[target] = item.ident

    def _release(self, item: Item) -> None:
        for target in item.cells():
            if self.occupancy.get(target) == item.ident:
                del self.occupancy[target]

    def _changed(self) -> None:
        self.revision += 1
        self._visitor_routes.clear()

    def add(self, kind: str, cell: Cell, rotation: int = 0) -> Item | None:
        rotation %= 4
        if self.check(kind, cell, rotation) is not None:
            return None
        item = Item(self._next_ident, kind, cell[0], cell[1], rotation)
        self._next_ident += 1
        if kind == "visitor":
            self.visitors[cell] = item
        else:
            self.items.append(item)
            self._occupy(item)
        self._changed()
        return item

    def move(self, ident: int, cell: Cell) -> bool:
        item = self.get(ident)
        if item is None or CATALOG[item.kind].fixed or cell == item.cell:
            return False
        if self.check(item.kind, cell, item.rotation, ignore=ident) is not None:
            return False
        visitor = self.visitors.pop(item.cell, None) if item.kind in ("path", "visitor") else None
        if item.kind != "visitor":
            self._release(item)
        item.column, item.row = cell
        if item.kind != "visitor":
            self._occupy(item)
        if visitor is not None:
            visitor.column, visitor.row = cell
            self.visitors[cell] = visitor
        self._changed()
        return True

    def rotated_anchor(self, item: Item, rotation: int) -> Cell:
        """Esquina que conserva el centro del objeto al girarlo (redondeado a la cuadrícula)."""
        width, depth = item.size
        new_width, new_depth = footprint_size(item.kind, rotation)
        return item.column + (width - new_width) // 2, item.row + (depth - new_depth) // 2

    def rotate(self, ident: int, turns: int = 1) -> bool:
        item = self.get(ident)
        if item is None or CATALOG[item.kind].fixed or item.kind == "visitor":
            return False
        rotation = (item.rotation + turns) % 4
        cell = self.rotated_anchor(item, rotation)
        if self.check(item.kind, cell, rotation, ignore=ident) is not None:
            return False
        self._release(item)
        item.column, item.row, item.rotation = cell[0], cell[1], rotation
        self._occupy(item)
        self._changed()
        return True

    def remove(self, ident: int) -> bool:
        item = self.get(ident)
        if item is None or CATALOG[item.kind].fixed:
            return False
        if item.kind in ("path", "visitor"):
            self.visitors.pop(item.cell, None)
        if item.kind != "visitor":
            self._release(item)
            self.items.remove(item)
        self._changed()
        return True

    def clear(self) -> None:
        """Terreno vacío: solo queda la entrada."""
        self.items.clear()
        self.occupancy.clear()
        self.visitors.clear()
        self._next_ident = 1
        self.add("entrance", ENTRANCE_CELL)
        self._changed()

    # ------------------------------------------------------------------ visitantes
    def visitor_pose(self, start: Cell, seconds: float) -> tuple[Point2, float, bool]:
        """Ida y vuelta entre centros de celdas contiguas; un camino aislado deja a la persona quieta."""
        if start not in self._visitor_routes:
            paths = {item.cell for item in self.items if item.kind == "path"}
            queue = deque([start])
            previous: dict[Cell, Cell | None] = {start: None}
            farthest = start
            while queue:
                farthest = queue.popleft()
                x, z = farthest
                for cell in ((x + 1, z), (x, z + 1), (x - 1, z), (x, z - 1)):
                    if cell in paths and cell not in previous:
                        previous[cell] = farthest
                        queue.append(cell)
            reversed_route = [farthest]
            while (parent := previous[reversed_route[-1]]) is not None:
                reversed_route.append(parent)
            self._visitor_routes[start] = reversed_route[::-1]
        route = self._visitor_routes[start]
        length = len(route) - 1
        if not length:
            return cell_center(start), 0.0, False
        phase = (seconds * WALK_SPEED / CELL) % (2 * length)
        outward = phase < length
        distance = phase if outward else 2 * length - phase
        segment = floor(distance) if outward else ceil(distance) - 1
        fraction = distance - segment
        x, z = cell_center(route[segment])
        dx, dz = cell_center(route[segment + 1])
        direction = 1 if outward else -1
        heading = degrees(atan2(direction * (dx - x), direction * (dz - z)))
        return (x + fraction * (dx - x), z + fraction * (dz - z)), heading, True

    # ------------------------------------------------------------------ cerco
    def fence_posts(self) -> list[Point2]:
        """Esquinas de lo construido, separadas FENCE_MARGIN hacia afuera."""
        posts = []
        for item in self.items:
            (x0, z0), _, (x1, z1), _ = item.corners()
            # La entrada lleva el cerco hasta la línea de la portada.
            top = GATE_Z if item.kind == "entrance" else z1 + FENCE_MARGIN
            posts += [(x0 - FENCE_MARGIN, z0 - FENCE_MARGIN), (x1 + FENCE_MARGIN, z0 - FENCE_MARGIN),
                      (x1 + FENCE_MARGIN, top), (x0 - FENCE_MARGIN, top)]
        return posts

    def fence_hull(self) -> list[Point2]:
        """Envolvente convexa de Graham alrededor de todo lo construido."""
        return graham_scan(self.fence_posts())

    def key(self) -> tuple:
        return tuple(item.key() for item in self.items)

    # ------------------------------------------------------------------ archivo
    def to_dict(self) -> dict:
        return {"version": LAYOUT_VERSION,
                "items": [{"kind": item.kind, "column": item.column, "row": item.row, "rotation": item.rotation}
                          for item in self.items if not CATALOG[item.kind].fixed],
                "visitors": [{"column": column, "row": row} for column, row in self.visitors]}

    def load_dict(self, data: dict) -> int:
        """Reemplaza la distribución; ignora entradas inválidas y devuelve cuántas descartó."""
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise ValueError("El archivo no contiene una distribución del parque.")
        self.clear()
        skipped = 0
        for entry in data["items"]:
            try:
                kind = entry["kind"]
                cell = (int(entry["column"]), int(entry["row"]))
                rotation = int(entry.get("rotation", 0))
            except (KeyError, TypeError, ValueError, OverflowError):
                skipped += 1
                continue
            if not isinstance(kind, str) or kind not in CATALOG or kind == "visitor" or CATALOG[kind].fixed \
                    or self.add(kind, cell, rotation) is None:
                skipped += 1
        visitors = data.get("visitors", [])
        if not isinstance(visitors, list):
            return skipped + 1
        for entry in visitors:
            try:
                cell = (entry["column"], entry["row"])
            except (KeyError, TypeError):
                skipped += 1
                continue
            if any(type(value) is not int for value in cell) or self.add("visitor", cell) is None:
                skipped += 1
        return skipped


# Parque de ejemplo: (tipo, columna, fila, giro). Todos caben sin superponerse.
EXAMPLE = (
    ("coaster", 1, 0, 0), ("wheel", 24, 2, 0), ("carousel", 26, 17, 0),
    ("fountain", 15, 18, 0), ("kiosk", 11, 17, 0), ("kiosk", 22, 20, 0), ("kiosk", 33, 9, 0),
    ("garden", 5, 18, 0), ("garden", 34, 19, 0),
    ("bench", 16, 15, 0), ("bench", 23, 15, 0), ("bench", 30, 11, 0),
    ("lamp", 18, 24, 0), ("lamp", 21, 24, 0), ("lamp", 18, 16, 0), ("lamp", 21, 18, 0),
    ("lamp", 26, 12, 0), ("lamp", 12, 12, 0), ("lamp", 29, 7, 0),
    *(("tree", column, row, 0) for column, row in (
        (2, 16), (3, 22), (8, 24), (12, 24), (25, 25), (30, 25), (36, 24), (38, 15), (37, 4),
        (38, 8), (21, 4), (21, 8), (19, 1), (33, 15), (9, 21))),
    *(("path", column, row, 0) for column in (19, 20) for row in range(13, 26)),
    *(("path", column, row, 0) for column in range(3, 37) for row in (13, 14) if column not in (19, 20)),
    *(("path", column, 12, 0) for column in (4, 5, 27, 28)),
    *(("path", column, row, 0) for column in (27, 28) for row in range(6, 12)),
    *(("path", column, row, 0) for column in (28, 29) for row in (15, 16)),
)


def example_layout() -> Layout:
    """Parque de ejemplo con las tres atracciones, decoración y caminos."""
    layout = Layout()
    for kind, column, row, rotation in EXAMPLE:
        if layout.add(kind, (column, row), rotation) is None:
            raise ValueError(f"El parque de ejemplo no cabe: {kind} en ({column}, {row}).")
    for cell in ((8, 13), (19, 22), (26, 14), (28, 8)):
        layout.add("visitor", cell)
    return layout


def write_json(path: Path, data: dict) -> None:
    """Escribe en un archivo temporal y lo renombra: un fallo no deja el archivo a medias."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
