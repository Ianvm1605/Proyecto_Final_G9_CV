"""Terreno, senderos, agua, vegetación y sombras de contacto."""

from __future__ import annotations

from math import cos, hypot, pi, sin
from random import Random

from OpenGL.GL import (
    GL_EMISSION, GL_FRONT_AND_BACK, GL_LIGHTING, GL_QUADS, GL_TEXTURE_2D, GL_TRIANGLES, GL_TRIANGLE_FAN,
    glBegin, glColor3f, glColor4f, glDepthMask, glDisable, glEnable, glEnd, glMaterialfv, glNormal3f,
    glPopMatrix, glPushMatrix, glScalef, glTexCoord2f, glTranslatef, glVertex3f,
)
from OpenGL.GLU import gluSphere

from park3d.geometry.algorithms import sample_bezier
from park3d.scenery.architecture import KIOSKS, OVERLOOK
from park3d.scenery.materials import GRASS, PATH, WOOD

LAGOON = (13.6, 4.25, 3.45, 2.82)
# Senderos: (ancho, puntos de control de una Bézier cúbica).
PATH_BRANCHES = (
    (3.2, ((0, 15), (0, 9), (0, 6), (0, 1))),
    (2.1, ((0, 0), (-2.0, 1.5), (-3.0, 5.8), (-6.0, 5.6))),
    (2.3, ((1.0, -1), (2.8, -2.0), (1.5, -6.8), (6.9, -7.5))),
    (1.9, ((2.4, 1.0), (6.0, 1.4), (6.5, 7.8), (10.5, 8.8))),
    (1.55, ((-3, -1), (-5, -3), (-7, -2.1), (-10.5, -2))),
    (1.4, ((-2.2, 0.43), (-5.2, 2.15), (-8.9, 3.45), (-10.36, 2.14))),
    (1.6, ((-1.5, -2.2), (-3.6, -4.9), (-5.5, -6.4), (-8.8, -8.4))),
    (1.60, ((10.4, 8.8), (12.8, 9.80), (14.1, 11.2), (16.35, 10.4))),
    (1.45, ((16.35, 10.4), (18.35, 9.4), (18.4, 6.5), (18.55, 3.1))),
    (1.26, ((-8.8, -8.4), (-8.7, -11.1), (-6.9, -11.2), (-3.7, -11.25))),
    (1.22, ((-3.7, -11.25), (-0.1, -11.2), (1.95, -9.6), (5.26, -8.02))),
)
PLAZAS = ((0, -0.2, 4.05, 3.62), (-3.6, -11.18, 1.88, 1.08), (18.55, 3.1, 1.17, 1.11))


class TerrainMixin:
    """Terreno, senderos, agua, vegetación y sombras de contacto."""

    @staticmethod
    def _terrain_height(x: float, z: float) -> float:
        margin = max(abs(x) - 21, -z - 19, z - 15)
        wind = max(0, min(1.0, margin / 13))
        rolling = 0.7 + 1.25 * sin(x * 0.18 + z * 0.08) + 0.9 * cos(z * 0.20 + x * 0.05)
        return -0.025 + wind * wind * rolling

    def _terrain(self) -> None:
        # All cell indices share vertices, so UVs stay continuous across edges.
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0, 0, 0, 1))
        self._ground_material("grass", (0.82, 0.87, 0.69))
        coordinates = range(-68, 68, 2)
        glBegin(GL_QUADS)
        for z in coordinates:
            for x in coordinates:
                for px, pz in ((x, z), (x, z + 2), (x + 2, z + 2), (x + 2, z)):
                    h = self._terrain_height(px, pz)
                    glNormal3f(h - self._terrain_height(px + 0.5, pz), 0.5, h - self._terrain_height(px, pz + 0.5))
                    tint = 0.93 + 0.08 * sin(px * 0.52 + 2 * cos(pz * 0.28)) * cos(pz * 0.35)
                    tint += 0.03 * cos((px - pz) * 0.81)
                    base = (0.82, 0.87, 0.69) if self.show_texture else GRASS
                    glColor3f(*(tint * component for component in base))
                    glTexCoord2f((px + 0.24 * pz) / 4.6, (pz - 0.24 * px) / 4.6)
                    glVertex3f(px, h, pz)
        glEnd()
        glDisable(GL_TEXTURE_2D)

    @staticmethod
    def _ribbon(points, width: float, y: float) -> None:
        offsets = []
        for index, (x, z) in enumerate(points):
            ax, az = points[max(0, index - 1)]
            bx, bz = points[min(len(points) - 1, index + 1)]
            factor = width / (2 * hypot(bx - ax, bz - az))
            offsets.append(((x + (bz - az) * factor, z - (bx - ax) * factor),
                            (x - (bz - az) * factor, z + (bx - ax) * factor)))
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        for (right, left), (right_next, left_next) in zip(offsets, offsets[1:]):
            for x, z in (left, left_next, right_next, right):
                glTexCoord2f(x * 0.63, z * 0.63)
                glVertex3f(x, y, z)
        glEnd()

    @staticmethod
    def _disk(x: float, y: float, z: float, rx: float, rz: float, color, slices: int = 36) -> None:
        glColor3f(*color)
        glBegin(GL_TRIANGLE_FAN)
        glNormal3f(0, 1, 0)
        glTexCoord2f(x * 0.63, z * 0.63)
        glVertex3f(x, y, z)
        for index in range(slices + 1):
            angle = -2 * pi * index / slices
            px, pz = x + rx * cos(angle), z + rz * sin(angle)
            glTexCoord2f(px * 0.63, pz * 0.63)
            glVertex3f(px, y, pz)
        glEnd()

    def _paths(self) -> None:
        ribbons = [(width, sample_bezier(list(points), 25)) for width, points in PATH_BRANCHES]
        for width, points in ribbons:
            glColor3f(0.46, 0.42, 0.32)
            self._ribbon(points, width + 0.24, 0.012)
        self._disk(0, 0.013, -0.2, 4.18, 3.75, (0.43, 0.37, 0.29))
        self._disk(-3.6, 0.013, -11.18, 2.00, 1.19, (0.43, 0.37, 0.29))
        self._disk(18.55, 0.013, 3.1, 1.28, 1.24, (0.43, 0.37, 0.29))
        for width, points in ribbons:
            self._ground_material("stone", PATH)
            self._ribbon(points, width, 0.021)
        self._disk(0, 0.025, -0.2, 4.05, 3.62, PATH)
        self._disk(-3.6, 0.025, -11.18, 1.88, 1.08, PATH)
        self._disk(18.55, 0.025, 3.1, 1.17, 1.11, PATH)
        glDisable(GL_TEXTURE_2D)

    def _contact_shadows(self) -> None:
        footprints = (
            (0, -0.63, 1.95, 1.78), (0, 8.95, 2.80, 1.67),
            (-2.33, 13.04, 0.76, 0.72), (2.33, 13.04, 0.76, 0.72),
            (-7.1, 5.5, 2.78, 2.78), (7.0, -7.0, 2.6, 1.4),
            (-4.1, 1.6, 1.24, 0.84), (3.8, -3.3, 1.20, 0.92),
            (3.3, 7.0, 1.30, 0.90), (8.8, -3.4, 1.22, 0.97),
            (*OVERLOOK, 2.5, 1.8), (16.9, 11.4, 1.20, 1.10),
            *((x, z, 1.9, 1.55) for x, z, _, _ in KIOSKS),
        )
        glDisable(GL_LIGHTING)
        glDepthMask(False)
        for x, z, rx, rz in footprints:
            glBegin(GL_TRIANGLE_FAN)
            alpha = 0.29 if self.day_mode else 0.37
            glColor4f(0.09, 0.12, 0.08, alpha)
            glVertex3f(x + 0.12, 0.030, z - 0.10)
            glColor4f(0.09, 0.12, 0.08, 0.0)
            for step in range(25):
                theta = -step * 2 * pi / 24
                glVertex3f(x + 0.23 + rx * cos(theta), 0.030, z - 0.19 + rz * sin(theta))
            glEnd()
        glDepthMask(True)
        glEnable(GL_LIGHTING)

    def _sphere(self, x, y, z, sx, sy, sz, color, detail=9) -> None:
        glColor3f(*color)
        glPushMatrix()
        glTranslatef(x, y, z)
        glScalef(sx, sy, sz)
        gluSphere(self.quadric, 1, detail, detail - 2)
        glPopMatrix()

    def _orchard_tree(self, x: float, z: float, scale: float, seed: int) -> None:
        y = self._terrain_height(x, z)
        self.cylinder(x, y, z, 0.092 * scale, 1.47 * scale, (0.36, 0.25, 0.16), 7)
        rng = Random(seed)
        palette = ((0.20, 0.34, 0.15), (0.26, 0.40, 0.17), (0.32, 0.45, 0.20), (0.40, 0.49, 0.24))
        if seed % 6 == 2:
            palette = ((0.44, 0.23, 0.18), (0.52, 0.28, 0.20), (0.59, 0.37, 0.21), (0.67, 0.44, 0.27))
        for index in range(8):
            theta = index * (2 * pi / 7) + rng.random() * 0.45
            spread = 0.40 if index < 7 else 0.0
            cx, cz = x + scale * spread * cos(theta), z + scale * spread * sin(theta)
            cy = y + scale * (1.58 + rng.random() * 0.48 if index < 7 else 2.35)
            radius = scale * (0.44 + rng.random() * 0.14)
            if index in (0, 2, 4):
                self.tube((x, y + 0.86 * scale, z), (cx, cy - 0.23 * scale, cz), 0.039 * scale, WOOD, 6)
            self._sphere(cx, cy, cz, radius, radius * 1.08, radius, palette[index % 4])

    def _planting(self) -> None:
        trees = (
            (-10.75, -7.42, 1.42), (-15.7, -4.0, 1.36), (-15.65, 3.7, 1.10), (-14.2, 6.3, 1.13),
            (-11, 10.4, 1.42), (-8.0, 12.1, 1.09), (-5.3, 12.64, 0.96),
            (5.0, 13.05, 0.90), (9.8, 10.8, 1.0), (16.9, 11.4, 1.08), (19.15, 6.2, 0.98),
            (12.8, -6.5, 1.35), (12.5, -9.8, 1.42), (9.1, -10.9, 1.28), (3.5, -10.6, 0.95),
            (-1.8, -12.20, 1.18), (-6.1, -12.43, 1.34), (-9.3, -11.2, 1.32),
            (-4.1, 1.6, 0.74), (3.8, -3.3, 0.78), (3.3, 7.0, 0.84), (8.8, -3.4, 0.83),
            (-16.7, -8.1, 1.30), (-16.2, -11.8, 1.15), (-13.4, -15.9, 1.44), (-7.4, -17.5, 1.10),
            (2.0, -17.0, 1.26), (7.4, -16.9, 0.96), (11.1, -17.35, 1.22),
            (15.25, -16.65, 1.27), (18.45, -13.6, 0.97), (19.25, -7.7, 0.97),
            (18.7, -2.4, 1.27), (18.1, 0.52, 0.92), (11.3, 0.9, 0.83),
        )
        for index, (x, z, scale) in enumerate(trees):
            self._orchard_tree(x, z, scale, index + 20)
        rng = Random(190)
        for index in range(47):
            angle = index * 2 * pi / 47
            radius = rng.uniform(24, 42)
            x, z = radius * cos(angle), radius * sin(angle)
            if x > -8 and z > 13:
                continue
            self._orchard_tree(x, z, rng.uniform(0.9, 1.7), index + 120)
        for index, (x, z, size) in enumerate((
            (-4, 11.95, 1.5), (4, 12.05, 1.5), (-3.5, 5.0, 1.3), (2.7, 4.3, 1.4),
            (9, 7.7, 1.25), (8.7, 6.3, 1.0), (-4, -3.0, 1.1), (2.0, -8.5, 1.3),
            (-9, -5.5, 1.6), (5.7, -10.6, 1.7), (10.0, 3.0, 1.0),
            (-4.0, -10.3, 1.26), (-3.8, -12.25, 1.45), (17.8, 8.8, 1.31),
            (17.0, 10.0, 1.15), (19.35, 3.6, 1.14), (17.55, 0.4, 1.4),
        )):
            self._disk(x, 0.031, z, size * 0.63, size * 0.31, (0.42, 0.34, 0.25), 18)
            self._disk(x, 0.039, z, size * 0.56, size * 0.25, (0.23, 0.19, 0.12), 18)
            for side in (-1, 1):
                self._sphere(x + side * size * 0.24, 0.15, z, 0.34, 0.29, 0.27, (0.25, 0.39, 0.18), 8)
            for bloom in range(11):
                bx, bz = x + rng.uniform(-0.46, 0.46) * size, z + rng.uniform(-0.18, 0.18) * size
                petal = ((0.94, 0.69, 0.32), (0.88, 0.44, 0.37), (0.72, 0.64, 0.85))[(index + bloom) % 3]
                self._sphere(bx, rng.uniform(0.10, 0.25), bz, 0.067, 0.066, 0.067, petal, 7)

    def _lagoon(self, x: float, z: float, rx: float, rz: float) -> None:
        """Piedra, grava y agua en anillos de un contorno irregular compartido."""
        count = 48
        shore = []
        for index in range(count):
            theta = -2 * pi * index / count
            irregular = 1 + 0.061 * sin(3 * theta + 0.8) + 0.073 * cos(5 * theta - 0.7)
            shore.append((irregular * rx * cos(theta), irregular * rz * sin(theta)))

        def ring_vertex(point, scale, height):
            px, pz = point
            glTexCoord2f(px * 0.7, pz * 0.7)
            glVertex3f(x + px * scale, height, z + pz * scale)

        self._ground_material("stone", (0.78, 0.72, 0.60))
        glBegin(GL_TRIANGLE_FAN)
        glNormal3f(0, 1, 0)
        ring_vertex((0, 0), 1, 0.004)
        for point in (*shore, shore[0]):
            ring_vertex(point, 1.09, 0.004)
        glEnd()
        glDisable(GL_TEXTURE_2D)

        glBegin(GL_TRIANGLE_FAN)
        glNormal3f(0, 1, 0)
        glColor3f(0.19, 0.37, 0.40)
        ring_vertex((0, 0), 1, 0.020)
        for index, point in enumerate((*shore, shore[0])):
            light = 0.5 + 0.5 * cos(2 * pi * index / count)
            glColor3f(0.30 + 0.11 * light, 0.47 + 0.10 * light, 0.47 + 0.075 * light)
            ring_vertex(point, 1, 0.020)
        glEnd()

        rng = Random(327)
        for index, (dx, dz) in enumerate(shore):
            if index not in range(8, 14) and rng.random() < 0.60:
                scale = rng.uniform(0.10, 0.29)
                gray = rng.uniform(0.32, 0.50)
                self._sphere(x + dx, scale * 0.22, z + dz, scale * 1.65, scale * 0.62,
                             scale, (gray, gray * 1.03, gray * 0.92), 7)
            if index % 7 in (0, 1) and index not in range(8, 14):
                for blade in range(5):
                    px, pz = x + dx + rng.uniform(-0.20, 0.20), z + dz + rng.uniform(-0.16, 0.16)
                    height = rng.uniform(0.22, 0.43)
                    self.tube((px, 0.025, pz), (px + 0.065, height, pz - 0.03), 0.018,
                              (0.40 + blade * 0.023, 0.47, 0.23), 5)

    def draw_water(self, phase: float) -> None:
        """Gotas de la fuente y reflejos que se desplazan en la laguna."""
        glBegin(GL_TRIANGLES)
        glNormal3f(0, 1, 0)
        for direction in range(10):
            angle = direction * 2 * pi / 10
            ax, az = cos(angle), sin(angle)
            for step in range(11):
                t = (phase + step / 11 + direction * 0.121) % 1
                radius = 0.14 + t * 1.05
                y = 1.12 + t * (1.35 - 2.13 * t)
                x, z = radius * ax, -0.63 + radius * az
                glColor3f(0.76, 0.87, 0.86)
                glVertex3f(x + az * 0.014, y, z - ax * 0.014)
                glVertex3f(x - az * 0.014, y, z + ax * 0.014)
                glVertex3f(x + 0.045 * ax, y + 0.065 * (1 - 2 * t), z + 0.045 * az)
        glEnd()

        x, z, rx, rz = LAGOON
        glDisable(GL_LIGHTING)
        glBegin(GL_QUADS)
        for index in range(25):
            angle = index * 2.4
            radius = 0.74 * ((index + 1) / 25) ** 0.5
            px, pz = x + rx * radius * cos(angle), z + rz * radius * sin(angle)
            swell = 0.5 + 0.5 * sin(phase * 2 * pi + index * 0.83)
            span = 0.10 + 0.20 * swell
            opacity = (0.11 if self.day_mode else 0.048) * swell
            glColor4f(0.74, 0.87, 0.86, opacity)
            glVertex3f(px - span, 0.027, pz - 0.013)
            glVertex3f(px - span * 0.83, 0.027, pz + 0.026)
            glVertex3f(px + span, 0.027, pz + 0.015)
            glVertex3f(px + span * 0.94, 0.027, pz - 0.004)
        glEnd()
        glEnable(GL_LIGHTING)
