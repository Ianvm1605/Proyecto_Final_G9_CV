"""Rueda panorámica: base, rotor, luces y cabinas."""

from __future__ import annotations

from math import cos, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_EMISSION, GL_FRONT_AND_BACK, glDeleteLists, glMaterialfv, glMultMatrixf, glPopMatrix, glPushMatrix,
    glRotatef, glTranslatef,
)

from park3d.rides.seats import gl_matrix, gondola_matrix, wheel_center
from park3d.rides.common import GLASS, GOLD, GONDOLA_COLORS, IVORY, RIM, RUBBER, STEEL, SUPPORT

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel


class WheelMixin:
    """Rueda panorámica: base, rotor, luces y cabinas."""

    def _wheel_part(self, kind: str, key: tuple, draw) -> None:
        """Lista de visualización por pieza; se recompila si cambian radio, cabinas o altura."""
        name = f"wheel_{kind}_{key}"
        keys = self.__dict__.setdefault("_wheel_keys", {})
        old = keys.get(kind)
        if old and old != name and old in getattr(self, "_ride_lists", {}):
            glDeleteLists(self._ride_lists.pop(old), 1)
        keys[kind] = name
        self._ride_list(name, draw)

    def _wheel_foundation(self, hub: float) -> None:
        self.box(0, 0.10, 0, 2.82, 0.10, 1.53, (0.46, 0.45, 0.39))
        self.box(0, 0.21, 0, 2.76, 0.025, 1.46, (0.61, 0.56, 0.43))
        self.box(0.64, 0.32, 1.07, 1.12, 0.093, 0.46, SUPPORT)
        self.box(0.64, 0.14, 1.58, 1.12, 0.07, 0.13, (0.62, 0.57, 0.48))
        self.box(0.64, 0.07, 1.77, 1.12, 0.065, 0.12, (0.62, 0.57, 0.48))
        for z in (-0.96, 0.96):
            for x in (-1.82, 1.82):
                self.box(x, 0.28, z, 0.23, 0.06, 0.23, STEEL)
                self.tube((x, 0.34, z), (0, hub, z * 0.57), 0.124, SUPPORT, 8)
                self.tube((x, 0.50, z), (x * 0.40, hub * 0.70, -z * 0.61), 0.041, STEEL, 6)
            self.tube((-1.39, 1.14, z * 0.84), (1.39, 1.14, z * 0.84), 0.052, SUPPORT, 7)
        self.tube((0, hub, -0.66), (0, hub, 0.66), 0.15, STEEL, 14)

    def _wheel_rotor(self, radius: float, count: int) -> None:
        for z in (-0.24, 0.24):
            ring = [(radius * cos(i * tau / 72), radius * sin(i * tau / 72), z) for i in range(72)]
            self._closed_ride_pipe(ring, 0.078, RIM, plane="xy")
            self._ride_sphere(0, 0, z * 1.32, (0.30, 0.30, 0.12), GOLD)
        for i in range(count):
            theta = i * tau / count
            x, y = radius * cos(theta), radius * sin(theta)
            for z in (-0.24, 0.24):
                self.tube((0, 0, z), (x, y, z), 0.036, STEEL, 6)
            self.tube((x, y, -0.24), (x, y, 0.42), 0.042, GOLD, 7)
            for j in range(3):
                a = theta + (j + 0.5) * tau / (3 * count)
                u, v = radius * cos(a), radius * sin(a)
                self._ride_sphere(u, v, 0.285, (0.045, 0.045, 0.040), IVORY, 8)

    def _wheel_lights(self, radius: float, count: int) -> None:
        for i in range(3 * count):
            angle = (i + 0.5) * tau / (3 * count)
            x, y = radius * cos(angle), radius * sin(angle)
            self._ride_sphere(x, y, 0.308, (0.044, 0.044, 0.036), IVORY, 8)

    def _wheel_gondola(self, paint) -> None:
        self.tube((0, -0.035, 0), (0, -0.18, 0), 0.038, STEEL, 7)
        self._ride_sphere(0, -0.213, 0, (0.285, 0.058, 0.253), IVORY)
        self.box(0, -0.258, 0, 0.247, 0.026, 0.219, paint)
        self.box(0, -0.642, 0, 0.247, 0.037, 0.215, STEEL)
        self.box(0, -0.60, 0, 0.216, 0.012, 0.185, (0.59, 0.51, 0.39))
        for side in (-1, 1):
            self.box(0, -0.567, side * 0.207, 0.245, 0.046, 0.018, paint)
            self.box(0, -0.518, side * 0.208, 0.244, 0.010, 0.021, GOLD)
            self.box(side * 0.232, -0.567, 0, 0.016, 0.046, 0.190, paint)
            self.box(side * 0.232, -0.518, 0, 0.021, 0.010, 0.190, GOLD)
            for depth in (-0.199, 0.199):
                self.box(side * 0.231, -0.408, depth, 0.017, 0.125, 0.017, IVORY)
        self.box(0, -0.544, -0.129, 0.188, 0.027, 0.060, RUBBER)
        self.box(0, -0.494, -0.177, 0.188, 0.049, 0.019, GLASS)

    def draw_wheel(self, park: ParkModel) -> None:
        radius, count = park.wheel_radius, park.wheel_gondolas
        cx, cy, cz = wheel_center(radius, park.wheel_base)
        glPushMatrix()
        glTranslatef(cx, 0, cz)
        self._wheel_part("foundation", (round(cy, 2),), lambda: self._wheel_foundation(cy))
        glTranslatef(0, cy, 0)
        glPushMatrix()
        glRotatef(park.wheel_angle, 0, 0, 1)
        self._wheel_part("rotor", (radius, count), lambda: self._wheel_rotor(radius, count))
        if not self.day_mode:
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.77, 0.47, 0.19, 1.0))
            self._wheel_part("lights", (radius, count), lambda: self._wheel_lights(radius, count))
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.0, 0.0, 0.0, 1.0))
        glPopMatrix()
        glPopMatrix()
        for i in range(count):
            index = i % len(GONDOLA_COLORS)
            glPushMatrix()
            # Matriz propia T(c)·Rz(θ)·T(r,0,d)·Rz(−θ): la cabina sigue al rayo sin girar.
            glMultMatrixf(gl_matrix(gondola_matrix(park.wheel_angle, i, radius, count, park.wheel_base)))
            self._ride_list(f"gondola_{index}", lambda: self._wheel_gondola(GONDOLA_COLORS[index]))
            glPopMatrix()
