"""Colores y piezas compartidas por las atracciones."""

from __future__ import annotations

from math import cos, hypot, sin, tau
from typing import Callable

from OpenGL.GL import (
    GL_COMPILE, GL_QUADS, glBegin, glCallList, glColor3f, glEnd, glEndList, glGenLists, glNewList,
    glNormal3f, glPopMatrix, glPushMatrix, glScalef, glTranslatef, glVertex3f,
)
from OpenGL.GLU import gluSphere

STEEL = (0.35, 0.42, 0.44)
IVORY = (0.91, 0.83, 0.65)
GOLD = (0.76, 0.47, 0.16)
TERRACOTTA = (0.65, 0.21, 0.115)
SUPPORT = (0.235, 0.30, 0.31)
RIM = (0.62, 0.77, 0.72)
CANOPY = (0.36, 0.10, 0.095)
RUBBER = (0.095, 0.107, 0.104)
GLASS = (0.24, 0.43, 0.46)
GONDOLA_COLORS = (
    (0.55, 0.17, 0.15),
    (0.19, 0.42, 0.40),
    (0.69, 0.43, 0.14),
    (0.33, 0.35, 0.55),
)


class RideMeshMixin:
    """Colores y piezas compartidas por las atracciones."""

    def _ride_list(self, name: str, draw: Callable[[], None]) -> None:
        # Cada instancia del renderizador pertenece a un único contexto OpenGL.
        if not hasattr(self, "_ride_lists"):
            self._ride_lists: dict[str, int] = {}
        if name not in self._ride_lists:
            handle = glGenLists(1)
            if not handle:
                draw()
                return
            glNewList(handle, GL_COMPILE)
            try:
                draw()
            finally:
                glEndList()
            self._ride_lists[name] = handle
        glCallList(self._ride_lists[name])

    def _ride_sphere(self, x, y, z, scale, color, slices=12) -> None:
        glPushMatrix()
        glTranslatef(x, y, z)
        glScalef(*scale)
        glColor3f(*color)
        gluSphere(self.quadric, 1, slices, 8)
        glPopMatrix()

    @staticmethod
    def _closed_ride_pipe(centers, radius, color, sides=8, plane=None) -> None:
        """Extruye una sección circular alrededor de una trayectoria cerrada."""
        rings = []
        count = len(centers)
        circle = [(cos(tau * j / sides), sin(tau * j / sides)) for j in range(sides)]
        for i, (x, y, z) in enumerate(centers):
            prev, after = centers[i - 1], centers[(i + 1) % count]
            dx, dy, dz = (a - b for a, b in zip(after, prev))
            length = hypot(dx, dy, dz)
            if length < 1e-9:
                tangent = (0.0, 0.0, 1.0)
            else:
                tangent = dx / length, dy / length, dz / length
            if plane == "xy":
                side = (0.0, 0.0, 1.0)
            else:
                horizontal = hypot(dx, dz)
                side = (dz / horizontal, 0.0, -dx / horizontal) if horizontal > 1e-9 else (1.0, 0.0, 0.0)
            tx, ty, tz = tangent
            sx, sy, sz = side
            up = (ty * sz - tz * sy, tz * sx - tx * sz, tx * sy - ty * sx)
            ring = []
            for a, b in circle:
                normal = tuple(a * s + b * u for s, u in zip(side, up))
                ring.append((normal, (x + radius * normal[0], y + radius * normal[1], z + radius * normal[2])))
            rings.append(ring)

        glColor3f(*color)
        glBegin(GL_QUADS)
        for i, ring in enumerate(rings):
            next_ring = rings[(i + 1) % count]
            for j in range(sides):
                k = (j + 1) % sides
                for normal, vertex in (ring[j], ring[k], next_ring[k], next_ring[j]):
                    glNormal3f(*normal)
                    glVertex3f(*vertex)
        glEnd()
