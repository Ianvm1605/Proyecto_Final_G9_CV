"""Representación por fronteras (B-rep) con semiaristas y validación topológica.

Un sólido se guarda como vértices y caras; cada cara es un ciclo de índices en
sentido antihorario visto desde fuera. A partir de ellas se construyen las
semiaristas: cada arista del sólido aparece dos veces, una por cada cara vecina
y con sentidos opuestos. Esa condición caracteriza una superficie cerrada y
orientable, para la que se cumple la fórmula de Euler-Poincaré

    V − E + F = 2 − 2g,

donde g es el género (número de agujeros pasantes).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

Point3 = tuple[float, float, float]


@dataclass
class BRep:
    vertices: list[Point3]
    faces: list[tuple[int, ...]]
    half_edges: dict[tuple[int, int], int] = field(init=False)

    def __post_init__(self) -> None:
        self.half_edges = {}
        self.all_half_edges: list[tuple[int, int]] = []
        self.repeated: list[tuple[int, int]] = []
        for index, face in enumerate(self.faces):
            if len(face) < 3:
                raise ValueError("Cada cara necesita al menos tres vértices")
            for a, b in zip(face, face[1:] + face[:1]):
                self.all_half_edges.append((a, b))
                if (a, b) in self.half_edges:
                    self.repeated.append((a, b))
                self.half_edges[(a, b)] = index

    @property
    def edges(self) -> set[tuple[int, int]]:
        return {tuple(sorted(edge)) for edge in self.half_edges}

    def twin(self, half_edge: tuple[int, int]) -> int | None:
        """Cara al otro lado de una semiarista, o None si la frontera está abierta."""
        return self.half_edges.get((half_edge[1], half_edge[0]))

    @property
    def euler_characteristic(self) -> int:
        used = {v for face in self.faces for v in face}
        return len(used) - len(self.edges) + len(self.faces)

    def report(self) -> dict:
        """Conteos y comprobaciones topológicas del sólido."""
        uses = Counter(tuple(sorted(edge)) for edge in self.all_half_edges)
        open_edges = [edge for edge, count in uses.items() if count == 1]
        non_manifold = [edge for edge, count in uses.items() if count > 2]
        closed = not open_edges and not non_manifold
        oriented = closed and not self.repeated
        chi = self.euler_characteristic
        genus = (2 - chi) // 2 if oriented and chi % 2 == 0 else None
        return {
            'V': len({v for face in self.faces for v in face}), 'E': len(self.edges), 'F': len(self.faces),
            'chi': chi, 'closed': closed, 'oriented': oriented, 'genus': genus,
            'valid': oriented and genus is not None and genus >= 0,
            'open_edges': len(open_edges), 'repeated': len(self.repeated),
        }


def prism(profile: list[tuple[float, float]], depth: float) -> BRep:
    """Extruye un polígono simple del plano XY (antihorario) entre z = 0 y z = depth."""
    n = len(profile)
    vertices = [(x, y, 0.0) for x, y in profile] + [(x, y, depth) for x, y in profile]
    back = tuple(reversed(range(n)))
    front = tuple(range(n, 2 * n))
    sides = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return BRep(vertices, [back, front, *sides])


def box(width: float, height: float, depth: float) -> BRep:
    return prism([(0, 0), (width, 0), (width, height), (0, height)], depth)


def kiosk(width: float = 2.6, wall: float = 1.9, ridge: float = 2.6, depth: float = 2.0) -> BRep:
    """Caseta de los quioscos: prisma pentagonal con techo a dos aguas."""
    return prism([(0, 0), (width, 0), (width, wall), (width / 2, ridge), (0, wall)], depth)


def frame(outer: float = 4.0, inner: float = 2.0, depth: float = 1.0) -> BRep:
    """Bloque con un túnel cuadrado pasante: un sólido de género 1."""
    a, b = (outer - inner) / 2, (outer + inner) / 2
    ring = [(0, 0), (outer, 0), (outer, outer), (0, outer)]
    hole = [(a, a), (b, a), (b, b), (a, b)]
    vertices = [(x, y, z) for z in (0.0, depth) for x, y in ring + hole]
    # Índices: anillo exterior 0-3 e interior 4-7 en z = 0; 8-15 en z = depth.
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces.append((i, j, 8 + j, 8 + i))                 # paredes exteriores
        faces.append((4 + j, 4 + i, 12 + i, 12 + j))       # paredes del túnel
        faces.append((j, i, 4 + i, 4 + j))                 # cara trasera (z = 0)
        faces.append((8 + i, 8 + j, 12 + j, 12 + i))       # cara delantera
    return BRep(vertices, faces)
