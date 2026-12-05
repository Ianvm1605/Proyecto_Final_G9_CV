"""Terreno, vegetación y primitivas del suelo."""

from __future__ import annotations

from math import cos, pi, sin
from random import Random

from OpenGL.GL import (
    GL_EMISSION, GL_FRONT_AND_BACK, GL_QUADS, GL_TEXTURE_2D, GL_TRIANGLE_FAN, glBegin, glColor3f, glDisable,
    glEnd, glMaterialfv, glNormal3f, glPopMatrix, glPushMatrix, glScalef, glTexCoord2f, glTranslatef, glVertex3f,
)
from OpenGL.GLU import gluSphere

from park3d.scenery.materials import GRASS, WOOD


class TerrainMixin:
    """Terreno, vegetación y primitivas del suelo."""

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

    def _forest(self) -> None:
        """Bosque alrededor del parque, fuera de la zona edificable y lejos del acceso."""
        rng = Random(190)
        for index in range(47):
            angle = index * 2 * pi / 47
            radius = rng.uniform(26, 42)
            x, z = radius * cos(angle), radius * sin(angle)
            if abs(x) < 6 and z > 14:
                continue
            self._orchard_tree(x, z, rng.uniform(0.9, 1.7), index + 120)
