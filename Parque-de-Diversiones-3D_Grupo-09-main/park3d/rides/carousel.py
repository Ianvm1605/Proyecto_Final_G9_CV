"""Carrusel: plataforma, techo de revolución, luces y caballos."""

from __future__ import annotations

from math import cos, degrees, hypot, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_EMISSION, GL_FRONT_AND_BACK, GL_QUADS, GL_TRIANGLES, glBegin, glColor3f, glDeleteLists, glEnd,
    glMaterialfv, glNormal3f, glPopMatrix, glPushMatrix, glRotatef, glTranslatef, glVertex3f,
)

from park3d.geometry.color_models import hsv_to_rgb
from park3d.geometry.curves import bezier_tangent, de_casteljau_point
from park3d.rides.common import CANOPY, GOLD, GONDOLA_COLORS, IVORY, RUBBER
from park3d.rides.seats import CANOPY_VALANCE, CAROUSEL_RING, carousel_horse_frame

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

PROFILE_STEPS = 14     # muestras del perfil (parámetro v)
SECTOR_STEPS = 4       # muestras angulares por gajo (parámetro u)


def canopy_samples(profile, steps: int = PROFILE_STEPS):
    """Puntos (r, y) y normales del perfil Bézier, evaluados con De Casteljau."""
    samples = []
    for i in range(steps + 1):
        v = i / steps
        r, y = de_casteljau_point(profile, v)
        dr, dy = bezier_tangent(profile, v)
        length = hypot(dr, dy) or 1.0
        samples.append(((r, y), (-dy / length, dr / length)))
    return samples


def canopy_height_at(profile, radius: float) -> float:
    """Altura del techo sobre un radio dado (para que las barras lleguen a la lona)."""
    samples = [point for point, _ in canopy_samples(profile, 48)]
    for (r0, y0), (r1, y1) in zip(samples, samples[1:]):
        if min(r0, r1) <= radius <= max(r0, r1) and abs(r1 - r0) > 1e-9:
            return y0 + (radius - r0) / (r1 - r0) * (y1 - y0)
    return samples[-1][1]


class CarouselMixin:
    """Carrusel: plataforma, techo de revolución, luces y caballos."""

    def _carousel_part(self, kind: str, key: tuple, draw) -> None:
        """Lista de visualización por pieza; se recompila cuando cambian sus parámetros."""
        name = f"carousel_{kind}_{key}"
        keys = self.__dict__.setdefault("_carousel_keys", {})
        old = keys.get(kind)
        if old and old != name and old in getattr(self, "_ride_lists", {}):
            glDeleteLists(self._ride_lists.pop(old), 1)
        keys[kind] = name
        self._ride_list(name, draw)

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

    def _carousel_turntable(self, profile, horses: int, sectors: int) -> None:
        apex = profile[0][1]
        rim_r, rim_y = profile[-1]
        self.cylinder(0, 0.174, 0, 2.07, 0.20, CANOPY, 48)
        self.cylinder(0, 0.38, 0, 0.16, apex - 0.44, GOLD, 16)
        for i in range(12):
            a, b = i * tau / 12, (i + 1) * tau / 12
            glColor3f(*(IVORY if i % 2 else (0.66, 0.47, 0.285)))
            glBegin(GL_TRIANGLES)
            glNormal3f(0, 1, 0)
            glVertex3f(0, 0.375, 0)
            glVertex3f(2.07 * cos(b), 0.375, 2.07 * sin(b))
            glVertex3f(2.07 * cos(a), 0.375, 2.07 * sin(a))
            glEnd()
        for i in range(sectors):
            a = (i + 0.5) * tau / sectors
            x, z = (rim_r - 0.04) * cos(a), (rim_r - 0.04) * sin(a)
            self._ride_sphere(x, rim_y - 0.12, z, (0.074, 0.075, 0.074), GOLD, 8)
        self._ride_sphere(0, apex - 0.04, 0, (0.17, 0.16, 0.17), GOLD)
        self.cylinder(0, apex - 0.05, 0, 0.043, 0.34, GOLD, 10)
        self._ride_sphere(0, apex + 0.31, 0, (0.065, 0.076, 0.065), GOLD)
        pole_top = canopy_height_at(profile, CAROUSEL_RING)
        for i in range(horses):
            a = i * tau / horses
            self.cylinder(CAROUSEL_RING * cos(a), 0.38, CAROUSEL_RING * sin(a), 0.028, pole_top - 0.38, GOLD, 8)

    def _carousel_canopy(self, profile, sectors: int, colors) -> None:
        """Superficie de revolución S(u, v) = Ry(360°·u) · C(v) con un faldón vertical en el borde."""
        samples = canopy_samples(profile)
        (rim_r, rim_y), _ = samples[-1]
        samples.append(((rim_r + 0.01, rim_y - CANOPY_VALANCE), (1.0, 0.0)))
        paints = [hsv_to_rgb(color) for color in colors]
        for index in range(sectors):
            glColor3f(*paints[index % 2])
            glBegin(GL_QUADS)
            for ((r0, y0), (nr0, ny0)), ((r1, y1), (nr1, ny1)) in zip(samples, samples[1:]):
                for j in range(SECTOR_STEPS):
                    a = (index + j / SECTOR_STEPS) * tau / sectors
                    b = (index + (j + 1) / SECTOR_STEPS) * tau / sectors
                    for radius, y, nr, ny, angle in ((r0, y0, nr0, ny0, a), (r0, y0, nr0, ny0, b),
                                                     (r1, y1, nr1, ny1, b), (r1, y1, nr1, ny1, a)):
                        glNormal3f(nr * cos(angle), ny, nr * sin(angle))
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

    def _carousel_lights(self, profile, sectors: int) -> None:
        rim_r, rim_y = profile[-1]
        for i in range(2 * sectors):
            angle = (i + 0.5) * tau / (2 * sectors)
            x, z = (rim_r - 0.018) * cos(angle), (rim_r - 0.018) * sin(angle)
            self._ride_sphere(x, rim_y - 0.145, z, (0.041, 0.037, 0.041), IVORY, 8)

    def draw_carousel(self, park: ParkModel) -> None:
        profile = tuple(park.canopy_profile)
        horses, sectors = park.carousel_horses, park.carousel_sectors
        colors = tuple(tuple(round(value, 3) for value in color) for color in park.canopy_colors)
        glPushMatrix()
        glTranslatef(*park.carousel_center)
        self._ride_list("carousel_ground", self._carousel_ground)
        glRotatef(park.carousel_angle, 0, 1, 0)
        self._carousel_part("turntable", (profile, horses, sectors),
                            lambda: self._carousel_turntable(profile, horses, sectors))
        self._carousel_part("canopy", (profile, sectors, colors),
                            lambda: self._carousel_canopy(profile, sectors, colors))
        if not self.day_mode:
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.88, 0.57, 0.26, 1.0))
            self._carousel_part("lights", (profile, sectors), lambda: self._carousel_lights(profile, sectors))
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.0, 0.0, 0.0, 1.0))
        glPopMatrix()
        for i in range(horses):
            position, yaw = carousel_horse_frame(park.carousel_angle, i, horses, park.carousel_center)
            glPushMatrix()
            glTranslatef(*position)
            glRotatef(degrees(yaw), 0, 1, 0)
            self._ride_list(
                f"horse_{i % 2}",
                lambda: self._carousel_horse(IVORY if i % 2 else (0.76, 0.54, 0.38), CANOPY if i % 2 else GONDOLA_COLORS[1]),
            )
            glPopMatrix()
