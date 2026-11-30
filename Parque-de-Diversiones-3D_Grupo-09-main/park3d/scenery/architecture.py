"""Arquitectura del parque: cercas, mobiliario, quioscos, portada y bóveda."""

from __future__ import annotations

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin

from OpenGL.GL import (
    GL_AMBIENT_AND_DIFFUSE, GL_COLOR_MATERIAL, GL_EMISSION, GL_FRONT_AND_BACK, GL_QUADS, GL_TEXTURE_2D,
    GL_TRIANGLES, glBegin, glColor3f, glDisable, glEnable, glEnd, glMaterialfv, glNormal3f, glPopMatrix,
    glPushMatrix, glRotatef, glTexCoord2f, glTranslatef, glVertex3f,
)

from park3d.geometry.brep import face_normal, gable
from park3d.geometry.csg import Circle, HalfPlane, gradient, polygonize
from park3d.geometry.surfaces import bezier_patch_normal, bezier_patch_point
from park3d.scenery.materials import COPPER, IRON, IVORY, LETTERING, WOOD
from park3d.scene.plan import GATE_GAP

OVERLOOK = (14.6, 8.9)
KIOSKS = (
    (-9.8, -2.0, (0.61, 0.33, 0.27), "BOCADOS"),
    (10.4, 7.7, (0.36, 0.51, 0.45), "RECUERDOS"),
    (-8.7, -8.4, (0.49, 0.56, 0.60), "CAFÉ DEL PARQUE"),
)
# Bóveda peatonal: (círculo exterior ∩ semiplano superior) − círculo interior, extruida en z.
VAULT_BASE, VAULT_OUTER, VAULT_INNER, VAULT_DEPTH = 0.46, 2.08, 1.72, (8.1, 9.75)
VAULT_PROFILE = (Circle(0.0, VAULT_BASE, VAULT_OUTER) & HalfPlane(VAULT_BASE)) - Circle(0.0, VAULT_BASE, VAULT_INNER)
VAULT_STEP = 0.03
KIOSK_ROOF = gable()       # B-rep del techo a dos aguas, compartido por las tres casetas


@lru_cache(maxsize=1)
def vault_mesh():
    """Frontera (segmentos) e interior (triángulos) del perfil CSG de la bóveda."""
    bounds = (-VAULT_OUTER - 0.12, VAULT_BASE - 0.08, VAULT_OUTER + 0.12, VAULT_BASE + VAULT_OUTER + 0.12)
    return polygonize(VAULT_PROFILE, bounds, VAULT_STEP)


def awning_net(left, right, z):
    """Red de control 4 × 4 de una franja del toldo: perfil Bézier en v y caída del borde en u."""
    profile = ((1.029, 1.75), (1.26, 1.73), (1.48, 1.61), (1.63, 1.57))
    sag = (0.0, 0.043, 0.043, 0.0)
    return [[(left + (right - left) * i / 3, y - sag[i] * (j == 3) - 0.5 * sag[i] * (j == 2), z + depth)
             for j, (depth, y) in enumerate(profile)] for i in range(4)]


class ArchitectureMixin:
    """Arquitectura del parque: cercas, mobiliario, quioscos, portada y bóveda."""

    def _fences(self, hull) -> None:
        """Cerco sobre la envolvente convexa de los postes, abierto frente a la portada."""
        def at_gate(x, z):
            return abs(x) < GATE_GAP and z > 11.0

        for (x, z), (tx, tz) in zip(hull, hull[1:] + hull[:1]):
            count = max(1, round(hypot(tx - x, tz - z) / 1.45))
            points = [(x + (tx - x) * i / count, z + (tz - z) * i / count) for i in range(count + 1)]
            for (ax, az), (bx, bz) in zip(points, points[1:]):
                if at_gate((ax + bx) / 2, (az + bz) / 2):
                    continue
                for y in (0.40, 0.69):
                    self.tube((ax, y, az), (bx, y, bz), 0.022, IRON, 5)
                for i in range(1, 5):
                    self.cylinder(ax + (bx - ax) * i / 5, 0.36, az + (bz - az) * i / 5, 0.014, 0.36, IRON, 5)
            for px, pz in points:
                if at_gate(px, pz):
                    continue
                self.box(px, 0.4, pz, 0.065, 0.39, 0.065, IRON)
                self.box(px, 0.81, pz, 0.085, 0.032, 0.085, COPPER)

    def _brep_solid(self, solid, offset, color) -> None:
        """Dibuja un sólido B-rep cara por cara con la normal de Newell de cada cara."""
        ox, oy, oz = offset
        glColor3f(*color)
        for face in solid.faces:
            glBegin(GL_TRIANGLES if len(face) == 3 else GL_QUADS)
            glNormal3f(*face_normal(solid, face))
            for index in face:
                x, y, z = solid.vertices[index]
                glVertex3f(ox + x, oy + y, oz + z)
            glEnd()

    def _bench(self, x: float, z: float, angle: float) -> None:
        glPushMatrix()
        glTranslatef(x, 0, z)
        glRotatef(angle, 0, 1, 0)
        for leg in (-0.44, 0.44):
            for depth in (-0.20, 0.18):
                self.box(leg, 0.17, depth, 0.033, 0.17, 0.031, IRON)
            self.box(leg, 0.53, -0.20, 0.027, 0.22, 0.027, IRON)
            self.box(leg, 0.47, 0.0, 0.032, 0.026, 0.24, IRON)
        for depth in (-0.17, -0.07, 0.03, 0.13):
            self.box(0, 0.35, depth, 0.60, 0.026, 0.044, WOOD)
        for height in (0.56, 0.66):
            self.box(0, height, -0.20, 0.60, 0.042, 0.022, WOOD)
        glPopMatrix()

    def _lamppost(self, x: float, z: float) -> None:
        self.cylinder(x, 0.025, z, 0.16, 0.13, IVORY, 9)
        self.cylinder(x, 0.11, z, 0.070, 1.95, IRON, 8)
        self.cylinder(x, 0.11, z, 0.115, 0.31, IRON, 8)
        self._sphere(x, 2.09, z, 0.15, 0.045, 0.15, COPPER, 9)
        if not self.day_mode:
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.48, 0.29, 0.09, 1))
        self._sphere(x, 2.22, z, 0.115, 0.16, 0.115, (0.93, 0.72, 0.40), 9)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0, 0, 0, 1))
        self._sphere(x, 2.36, z, 0.14, 0.067, 0.14, IRON, 9)

    def _overlook(self, x: float, z: float) -> None:
        """Mirador de madera con bancos y un tejado de cuatro aguas."""
        glPushMatrix()
        glTranslatef(x, 0, z)
        self.box(0, 0.12, 0, 1.92, 0.12, 1.39, (0.40, 0.29, 0.22))
        for index in range(16):
            shade = 0.55 + 0.019 * (index * 3 % 5)
            self.box(0, 0.248, -1.29 + index * 0.171, 1.90, 0.022, 0.080,
                     (shade, 0.66 * shade, 0.42 * shade))
        self.box(0, 0.114, 1.51, 0.82, 0.086, 0.17, WOOD)
        for dx in (-1.52, 1.52):
            glPushMatrix()
            glTranslatef(0, 0.27, 0)
            self._bench(dx * 0.55, -0.80, 0)
            glPopMatrix()
            for dz in (-1.06, 1.06):
                self.box(dx, 1.27, dz, 0.073, 1.03, 0.076, WOOD)
                self.box(dx, 0.295, dz, 0.105, 0.095, 0.108, IRON)
                self.tube((dx, 1.89, dz), (dx * 0.71, 2.22, dz), 0.045, WOOD, 5)
            for height in (0.66, 0.98):
                self.box(dx, height, 0, 0.034, 0.034, 1.06, IRON)
        for height in (0.66, 0.98):
            self.box(0, height, -1.06, 1.52, 0.034, 0.034, IRON)
        self.box(0, 2.29, 0, 1.69, 0.095, 1.23, IRON)
        roof = ((-1.99, 2.38, 1.39), (1.99, 2.38, 1.39),
                (1.99, 2.38, -1.39), (-1.99, 2.38, -1.39))
        glBegin(GL_TRIANGLES)
        for index, point in enumerate(roof):
            nx, nz = ((0, 0.39), (0.3, 0), (0, -0.39), (-0.3, 0))[index]
            factor = 0.96 - 0.08 * (index % 2)
            glColor3f(0.30 * factor, 0.38 * factor, 0.34 * factor)
            glNormal3f(nx, 0.91, nz)
            glVertex3f(*point)
            glVertex3f(*roof[(index + 1) % 4])
            glVertex3f(0, 2.99, 0)
        glEnd()
        for point in roof:
            self.tube(point, (0, 3.00, 0), 0.026, (0.45, 0.47, 0.37), 5)
        self._sphere(0, 3.05, 0, 0.059, 0.11, 0.059, COPPER, 8)
        self.box(0, 2.21, 1.26, 0.91, 0.12, 0.030, IRON)
        self.world_label("MIRADOR", 0, 2.205, 1.298, 1.26, LETTERING)
        glPopMatrix()

    def _fountain(self) -> None:
        x, z = 0.0, -0.63
        self.cylinder(x, 0.02, z, 1.42, 0.18, (0.45, 0.43, 0.39), 36)
        self.cylinder(x, 0.19, z, 1.50, 0.10, IVORY, 36)
        self._disk(x, 0.295, z, 1.46, 1.46, IVORY)
        self._disk(x, 0.30, z, 1.33, 1.33, (0.31, 0.53, 0.52))
        self.cylinder(x, 0.27, z, 0.26, 0.68, (0.64, 0.58, 0.44), 18)
        self._sphere(x, 0.5, z, 0.29, 0.16, 0.29, IVORY)
        self._sphere(x, 0.97, z, 0.55, 0.12, 0.55, IVORY, 16)
        self._disk(x, 1.049, z, 0.44, 0.44, (0.43, 0.64, 0.64), 26)
        self.cylinder(x, 1.04, z, 0.065, 0.22, COPPER, 10)

    def _kiosk(self, x: float, z: float, color: tuple[float, float, float], label: str) -> None:
        self.box(x, 0.11, z, 1.31, 0.11, 0.98, IVORY)
        self.box(x, 0.94, z - 0.35, 1.15, 0.82, 0.59, color)
        self.box(x, 0.52, z + 0.48, 1.16, 0.43, 0.23, color)
        self.box(x, 0.99, z + 0.57, 1.26, 0.064, 0.24, WOOD)
        self.box(x, 1.29, z + 0.28, 1.02, 0.24, 0.028, (0.25, 0.32, 0.31))
        self.box(x, 1.46, z + 0.35, 1.18, 0.039, 0.044, IVORY)
        for dx in (-1.1, 0, 1.1):
            self.box(x + dx, 1.42, z + 0.54, 0.048, 0.44, 0.047, IVORY)
        for dx in (-0.79, -0.52, 0.58, 0.81):
            self._sphere(x + dx, 1.08, z + 0.47, 0.065, 0.15, 0.067, COPPER, 8)
        self.box(x, 1.89, z, 1.26, 0.09, 1.00, IVORY)
        self.box(x, 1.87, z + 1.006, 1.03, 0.12, 0.022, IRON)
        self.world_label(label, x, 1.87, z + 1.032, 1.53, LETTERING)
        self._awning(x, z, color)
        self._brep_solid(KIOSK_ROOF, (x - 1.31, 1.98, z - 0.99), color)
        for side in (-1, 1):
            glPushMatrix()
            glTranslatef(x + 0.66 * side, 2.29, z)
            glRotatef(-26 * side, 0, 0, 1)
            self.box(0, 0, 0, 0.80, 0.06, 1.11, IRON)
            for depth in (-1.00, -0.67, -0.34, 0, 0.34, 0.67, 1.00):
                self.box(0, 0.06, depth, 0.79, 0.015, 0.012, (0.27, 0.36, 0.34))
            glPopMatrix()

    def _awning(self, x, z, color):
        # Cada franja es un parche de Bézier bicúbico; su normal sale de las derivadas parciales.
        glDisable(GL_COLOR_MATERIAL)
        for stripe in range(8):
            left, right = x - 1.18 + 0.295 * stripe, x - 1.18 + 0.295 * (stripe + 1)
            cloth = color if stripe % 2 else (0.87, 0.76, 0.58)
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE, (*cloth, 1))
            net = awning_net(left, right, z)

            def vertex(u, v):
                nx, ny, nz = bezier_patch_normal(net, u, v)
                if ny < 0:
                    nx, ny, nz = -nx, -ny, -nz
                glNormal3f(nx, ny, nz)
                glVertex3f(*bezier_patch_point(net, u, v))

            glBegin(GL_QUADS)
            for col in range(3):
                u0, u1 = col / 3, (col + 1) / 3
                for row in range(4):
                    v0, v1 = row / 4, (row + 1) / 4
                    for u, v in ((u0, v0), (u0, v1), (u1, v1), (u1, v0)):
                        vertex(u, v)
                glNormal3f(0, 0, 1)
                for u, offset in ((u0, -0.09), (u1, -0.09), (u1, 0), (u0, 0)):
                    px, py, pz = bezier_patch_point(net, u, 1)
                    glVertex3f(px, py + offset, pz)
            glEnd()
        glEnable(GL_COLOR_MATERIAL)

    def _gate(self) -> None:
        z = 13.04
        for x in (-2.33, 2.33):
            self.box(x, 0.13, z, 0.42, 0.13, 0.44, IVORY)
            self.box(x, 1.06, z, 0.28, 0.93, 0.30, (0.62, 0.49, 0.36))
            for y in (0.36, 0.71, 1.06, 1.41, 1.76):
                self.box(x, y, z, 0.295, 0.027, 0.312, IVORY)
            self.box(x, 2.02, z, 0.38, 0.10, 0.39, IVORY)
            self._sphere(x, 2.17, z, 0.17, 0.16, 0.17, COPPER)
        arch = [(2.33 * cos(i * pi / 14), 1.97 + 0.90 * sin(i * pi / 14), z) for i in range(15)]
        for start, end in zip(arch, arch[1:]):
            self.tube(start, end, 0.085, IRON, 8)
        self.box(0, 2.63, z, 1.24, 0.28, 0.093, (0.29, 0.44, 0.39))
        self.box(0, 2.89, z, 1.28, 0.044, 0.102, COPPER)
        self.box(0, 2.36, z, 1.28, 0.044, 0.102, COPPER)
        self.world_label("PARQUE VISUAL", 0, 2.61, z + 0.101, 2.18, LETTERING)

    def _pedestrian_arch(self) -> None:
        """Bóveda generada desde su árbol CSG: frontera extruida y tapas trianguladas."""
        (z0, z1), outer, inner, base = VAULT_DEPTH, VAULT_OUTER, VAULT_INNER, VAULT_BASE
        self._ground_material("brick", (0.79, 0.72, 0.59))
        segments, triangles = vault_mesh()
        glBegin(GL_QUADS)
        for a, b in segments:
            nx, ny = gradient(VAULT_PROFILE, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            quad = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
            # Orden antihorario visto desde fuera, para que el descarte de caras lo conserve.
            ex, ey = b[0] - a[0], b[1] - a[1]
            if ey * (z1 - z0) * nx - ex * (z1 - z0) * ny < 0:
                quad.reverse()
            glNormal3f(nx, ny, 0)
            for px, py, pz in quad:
                glTexCoord2f(pz * 0.8, atan2(py - base, px) * hypot(px, py - base) * 0.65)
                glVertex3f(px, py, pz)
        glEnd()
        glBegin(GL_TRIANGLES)
        for z, side in ((z0, -1), (z1, 1)):
            glNormal3f(0, 0, side)
            for triangle in triangles:
                (ax, ay), (bx, by), (cx, cy) = triangle
                counterclockwise = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0
                for px, py in (triangle if counterclockwise == (side == 1) else triangle[::-1]):
                    glTexCoord2f(px * 0.76, py * 0.76)
                    glVertex3f(px, py, z)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        for z in (z0 - 0.06, z1 + 0.06):
            for index in range(13):
                a0, a1 = (index * pi / 13 + 0.012, (index + 1) * pi / 13 - 0.012)
                glColor3f(*(IVORY if index % 2 else (0.69, 0.60, 0.46)))
                glBegin(GL_QUADS)
                glNormal3f(0, 0, -1 if z < z0 else 1)
                profile = ((outer + 0.055, a0), (outer + 0.055, a1), (inner - 0.030, a1), (inner - 0.030, a0))
                for radius, a in (profile if z > z1 else reversed(profile)):
                    glVertex3f(radius * cos(a), base + radius * sin(a), z)
                glEnd()
        for side in (-1, 1):
            x = side * (outer + inner) / 2
            self.box(x, 0.23, (z0 + z1) / 2, 0.20, 0.23, (z1 - z0) / 2, (0.65, 0.52, 0.40))
            self.box(x, 0.055, (z0 + z1) / 2, 0.25, 0.055, (z1 - z0) / 2 + 0.12, IVORY)
