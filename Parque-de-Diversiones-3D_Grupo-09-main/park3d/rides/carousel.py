"""Carrusel: plataforma, cubierta, luces y caballos."""

from __future__ import annotations

from math import cos, degrees, hypot, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_EMISSION, GL_FRONT_AND_BACK, GL_QUADS, GL_TRIANGLES, glBegin, glColor3f, glEnd, glMaterialfv,
    glNormal3f, glPopMatrix, glPushMatrix, glRotatef, glTranslatef, glVertex3f,
)

from park3d.rides.seats import CAROUSEL_CENTER, CAROUSEL_HORSES, carousel_horse_frame
from park3d.rides.common import CANOPY, GOLD, GONDOLA_COLORS, IVORY, RUBBER

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel


class CarouselMixin:
    """Carrusel: plataforma, cubierta, luces y caballos."""

    def _carousel_ground(self) -> None:
        self.cylinder(0, 0.01, 0, 2.29, 0.16, (0.51, 0.45, 0.36), 48)
        # Una corona externa de pilotes marca el límite de la plataforma.
        for i in range(12):
            if i in (2, 3, 4):
                continue
            a = i * tau / 12
            x, z = 2.20 * cos(a), 2.20 * sin(a)
            self.cylinder(x, 0.13, z, 0.029, 0.63, GOLD, 8)
            self._ride_sphere(x, 0.76, z, (0.052, 0.05, 0.052), GOLD, 8)
        self.box(0, 0.07, 2.26, 0.49, 0.07, 0.16, (0.62, 0.55, 0.41))

    def _carousel_turntable(self) -> None:
        self.cylinder(0, 0.174, 0, 2.07, 0.20, CANOPY, 48)
        self.cylinder(0, 0.38, 0, 0.16, 2.65, GOLD, 16)
        for i in range(12):
            a, b = i * tau / 12, (i + 1) * tau / 12
            glColor3f(*(IVORY if i % 2 else (0.66, 0.47, 0.285)))
            glBegin(GL_TRIANGLES)
            glNormal3f(0, 1, 0)
            glVertex3f(0, 0.375, 0)
            glVertex3f(2.07 * cos(b), 0.375, 2.07 * sin(b))
            glVertex3f(2.07 * cos(a), 0.375, 2.07 * sin(a))
            glEnd()
        for i in range(12):
            self._carousel_canopy_panel(i)
            a = (i + 0.5) * tau / 12
            x, z = 2.12 * cos(a), 2.12 * sin(a)
            self._ride_sphere(x, 2.68, z, (0.074, 0.075, 0.074), GOLD, 8)
        self._ride_sphere(0, 3.43, 0, (0.17, 0.16, 0.17), GOLD)
        self.cylinder(0, 3.42, 0, 0.043, 0.34, GOLD, 10)
        self._ride_sphere(0, 3.78, 0, (0.065, 0.076, 0.065), GOLD)
        for i in range(CAROUSEL_HORSES):
            a = i * tau / 8
            self.cylinder(1.40 * cos(a), 0.38, 1.40 * sin(a), 0.028, 2.41, GOLD, 8)

    def _carousel_canopy_panel(self, index: int) -> None:
        colors = (CANOPY, IVORY)
        profile = ((0.02, 3.47), (0.58, 3.33), (1.23, 3.04), (1.77, 2.86), (2.16, 2.80), (2.17, 2.66))
        for lo, hi in zip(profile, profile[1:]):
            r0, y0 = lo
            r1, y1 = hi
            length = hypot(y1 - y0, r1 - r0)
            nx, ny = (y0 - y1) / length, (r1 - r0) / length
            glColor3f(*colors[index % 2])
            glBegin(GL_QUADS)
            for j in range(5):
                a = (index + j / 5) * tau / 12
                b = (index + (j + 1) / 5) * tau / 12
                for radius, y, angle in ((r0, y0, a), (r0, y0, b), (r1, y1, b), (r1, y1, a)):
                    glNormal3f(nx * cos(angle), ny, nx * sin(angle))
                    glVertex3f(radius * cos(angle), y, radius * sin(angle))
            glEnd()

    def _carousel_horse(self, coat, saddle) -> None:
        self._ride_sphere(0, 0, 0, (0.166, 0.17, 0.36), coat)
        self._ride_sphere(0, 0.119, 0.20, (0.123, 0.22, 0.143), coat)
        self._ride_sphere(0, 0.282, 0.294, (0.125, 0.132, 0.195), coat)
        self._ride_sphere(0, 0.235, 0.423, (0.106, 0.081, 0.115), (0.68, 0.51, 0.38))
        self._ride_sphere(0, 0.185, -0.048, (0.179, 0.071, 0.164), saddle)
        self._ride_sphere(0, 0.16, 0.105, (0.102, 0.18, 0.092), RUBBER)
        self.tube((0, 0.018, -0.29), (0, -0.211, -0.42), 0.068, RUBBER, 8)
        for side in (-1, 1):
            x = side * 0.090
            self._ride_sphere(side * 0.056, 0.394, 0.229, (0.033, 0.074, 0.039), coat, 8)
            self._ride_sphere(side * 0.111, 0.303, 0.319, (0.018, 0.017, 0.016), RUBBER, 8)
            front_knee = (x, -0.233, 0.29 if side > 0 else 0.39)
            front_hoof = (x, -0.384 if side > 0 else -0.33, 0.28 if side > 0 else 0.45)
            hind_knee = (x, -0.239, -0.30)
            hind_hoof = (x, -0.386 if side < 0 else -0.34, -0.41 if side < 0 else -0.28)
            for knee, hoof, z in ((front_knee, front_hoof, 0.22), (hind_knee, hind_hoof, -0.24)):
                self.tube((x, -0.059, z), knee, 0.055, coat, 8)
                self.tube(knee, hoof, 0.041, coat, 8)
                self._ride_sphere(*hoof, (0.058, 0.045, 0.061), RUBBER, 8)

    def draw_carousel(self, park: ParkModel) -> None:
        glPushMatrix()
        glTranslatef(*CAROUSEL_CENTER)
        self._ride_list("carousel_ground", self._carousel_ground)
        glRotatef(park.carousel_angle, 0, 1, 0)
        self._ride_list("carousel_turntable", self._carousel_turntable)
        if not self.day_mode:
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.88, 0.57, 0.26, 1.0))
            self._ride_list("carousel_lights", self._carousel_lights)
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.0, 0.0, 0.0, 1.0))
        glPopMatrix()
        for i in range(8):
            position, yaw = carousel_horse_frame(park.carousel_angle, i)
            glPushMatrix()
            glTranslatef(*position)
            glRotatef(degrees(yaw), 0, 1, 0)
            self._ride_list(
                f"horse_{i % 2}",
                lambda: self._carousel_horse(IVORY if i % 2 else (0.76, 0.54, 0.38), CANOPY if i % 2 else GONDOLA_COLORS[1]),
            )
            glPopMatrix()

    def _carousel_lights(self) -> None:
        for i in range(24):
            angle = (i + 0.5) * tau / 24
            x, z = 2.142 * cos(angle), 2.142 * sin(angle)
            self._ride_sphere(x, 2.655, z, (0.041, 0.037, 0.041), IVORY, 8)
