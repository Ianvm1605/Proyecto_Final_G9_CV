"""Escenario estático del parque: compone materiales, terreno y arquitectura.

Las coordenadas usan Y como altura. El parque está en Y = 0, de modo que el editor y las
atracciones comparten el mismo plano; el terreno se ondula fuera de la cerca.
"""

from __future__ import annotations

from math import atan2, degrees, hypot, sin
from pathlib import Path

from OpenGL.GL import (
    GL_AMBIENT_AND_DIFFUSE, GL_COLOR_MATERIAL, GL_FRONT_AND_BACK, GL_LIGHTING_BIT, GL_QUADS, GL_SHININESS,
    GL_SPECULAR, glBegin, glCallList, glColor3f, glColorMaterial, glDeleteLists, glEnable, glEnd, glMaterialf,
    glMaterialfv, glNormal3f, glPopAttrib, glPopMatrix, glPushAttrib, glPushMatrix, glRotatef, glScalef,
    glTranslatef, glVertex3f,
)

from park3d.assets import load_texture
from park3d.geometry.color_models import hsv_to_rgb
from park3d.scene.plan import TILE, clip_zone, fill_tiles
from park3d.scenery.architecture import KIOSKS, OVERLOOK
from park3d.scenery.materials import LETTERING
from park3d.scenery.terrain import LAGOON
from park3d.scenery.materials import MaterialsMixin
from park3d.scenery.terrain import TerrainMixin
from park3d.scenery.architecture import ArchitectureMixin
from park3d.scenery.materials import COPPER, GRASS, IRON, IVORY, PATH, WOOD  # noqa: F401

WALKERS = (
    ((-0.68, 4.5), (-0.68, 11.7), (0.63, 0.34, 0.20), (0.62, 0.39, 0.26)),
    ((0.56, 12.9), (0.56, 3.0), (0.31, 0.43, 0.63), (0.76, 0.53, 0.38)),
    ((-3.14, 0.4), (-2.54, 2.89), (0.72, 0.57, 0.28), (0.86, 0.67, 0.49)),
    ((2.86, -2.80), (5.53, -6.15), (0.45, 0.30, 0.43), (0.53, 0.32, 0.21)),
    ((-3.94, 4.03), (-5.44, 5.52), (0.40, 0.60, 0.53), (0.81, 0.57, 0.39)),
    ((5.62, 5.51), (8.84, 8.12), (0.76, 0.72, 0.59), (0.72, 0.51, 0.36)),
    ((11.12, 9.12), (15.54, 10.72), (0.49, 0.53, 0.35), (0.79, 0.52, 0.35)),
    ((-8.36, 2.87), (-10.31, 2.37), (0.49, 0.26, 0.29), (0.72, 0.49, 0.38)),
)

__all__ = [
    'LandscapeMixin', 'MaterialsMixin', 'TerrainMixin', 'ArchitectureMixin', 'COPPER', 'GRASS',
    'IRON', 'IVORY', 'KIOSKS', 'LAGOON', 'LETTERING', 'OVERLOOK', 'PATH', 'WALKERS', 'WOOD',
]


class LandscapeMixin(MaterialsMixin, TerrainMixin, ArchitectureMixin):
    """Escenario estático del parque: compone materiales, terreno y arquitectura."""

    def prepare_landscape(self) -> None:
        """Upload tiled material bitmaps before compiling a display list."""
        self.landscape_materials = {
            name: self._land_texture(name)
            for name in ("grass", "stone", "brick")
        }
        brick_image = Path(__file__).resolve().parents[2] / "assets" / "textures" / "brick_sample.png"
        # Si la imagen falta o está dañada se conserva el ladrillo generado por código.
        brick = load_texture(brick_image) if brick_image.is_file() else None
        if brick is not None:
            self.landscape_materials["brick"] = brick
        for label in ("PARQUE VISUAL", "MIRADOR", *(kiosk[3] for kiosk in KIOSKS)):
            self._text_texture(label, 30, LETTERING)

    def draw_visitors(self, seconds: float) -> None:
        """Figuras pequeñas con pasos alternos que recorren los senderos."""
        pants = (0.24, 0.28, 0.29)
        for index, ((ax, az), (bx, bz), coat, skin) in enumerate(WALKERS):
            distance = hypot(bx - ax, bz - az)
            phase = (seconds * 0.61 / distance + index * 0.251 + 0.15) % 2
            t = 1 - abs(1 - phase)
            heading = degrees(atan2(bx - ax, bz - az)) + (180 if phase > 1 else 0)
            glPushMatrix()
            glTranslatef(ax + (bx - ax) * t, 0.03, az + (bz - az) * t)
            glRotatef(heading, 0, 1, 0)
            scale = 0.85 + 0.1 * sin(index + 1)
            glScalef(scale, scale, scale)
            self._sphere(0, 0.92, 0, 0.158, 0.27, 0.103, coat, 8)
            self._sphere(0, 1.23, 0.014, 0.102, 0.12, 0.095, skin, 9)
            self._sphere(0, 1.30, -0.023, 0.104, 0.063, 0.102, (0.20, 0.15, 0.12), 8)
            stride = 0.145 * sin(seconds * 9.0 + index * 2.1)
            for side in (-1, 1):
                foot = side * stride
                lift = max(0.0, foot) * 0.33
                self.tube((side * 0.071, 0.76, 0), (side * 0.080, 0.39, foot * 0.66), 0.056, pants, 6)
                self.tube((side * 0.080, 0.41, foot * 0.66), (side * 0.081, 0.09 + lift, foot), 0.046, pants, 6)
                self.box(side * 0.081, 0.064 + lift, foot + 0.028, 0.046, 0.036, 0.088, pants)
                self.tube((side * 0.125, 1.06, 0), (side * 0.201, 0.75, -foot), 0.036, coat, 6)
                self._sphere(side * 0.201, 0.725, -foot, 0.033, 0.047, 0.032, skin, 6)
            glPopMatrix()

    def _keyed_list(self, kind: str, key, draw) -> None:
        """Lista de visualización que se recompila cuando cambia su clave."""
        lists = self.__dict__.setdefault("_keyed_lists", {})
        old = lists.get(kind)
        if old and old[0] != key:
            glDeleteLists(old[1], 1)
            old = None
        if not old:
            lists[kind] = (key, self._compile(draw))
        glCallList(lists[kind][1])

    def _zone_tiles(self, park) -> None:
        """Cada celda del relleno scan-line es una baldosa con una mata de flores."""
        hull = park.hull
        half = TILE * 0.46
        for zone in park.zones:
            for index, (x, z) in enumerate(fill_tiles(clip_zone(zone, hull))):
                hue = (zone.hue + 18 * sin(index * 1.3)) % 360
                value = 0.72 + 0.12 * sin(x * 3.1 + z * 1.7)
                glColor3f(*hsv_to_rgb((hue, 0.50, value)))
                glBegin(GL_QUADS)
                glNormal3f(0, 1, 0)
                for dx, dz in ((-half, -half), (-half, half), (half, half), (half, -half)):
                    glVertex3f(x + dx, 0.042, z + dz)
                glEnd()
                if index % 2 == 0:
                    self._sphere(x, 0.11, z, 0.15, 0.10, 0.15, (0.22, 0.38, 0.17), 7)
                    self._sphere(x + 0.04, 0.19, z - 0.03, 0.08, 0.07, 0.08, hsv_to_rgb((hue, 0.70, 0.95)), 6)

    def draw_plan_features(self, park) -> None:
        """Cerco (envolvente de Graham) y parterres (recorte + scan-line) del plano editable."""
        glPushAttrib(GL_LIGHTING_BIT)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.10, 0.10, 0.08, 1))
        hull = tuple(park.hull)
        self._keyed_list("fence", hull, lambda: self._fences(list(hull)))
        self._keyed_list("zones", park.plan_key(), lambda: self._zone_tiles(park))
        glPopAttrib()

    def draw_landscape(self) -> None:
        glPushAttrib(GL_LIGHTING_BIT)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.10, 0.10, 0.08, 1))
        glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 18)
        self._terrain()
        self._paths()
        self._lagoon(*LAGOON)
        self._contact_shadows()
        self._planting()
        self._fountain()
        self._pedestrian_arch()
        self._gate()
        self._overlook(*OVERLOOK)
        for x, z, color, label in KIOSKS:
            self._kiosk(x, z, color, label)
        for x, z, angle in ((-2.75, 2.25, 125), (2.65, -1.95, -55), (-2.70, -2.06, 42),
                            (3.95, 6.34, -30), (-8.76, -0.71, 0), (6.51, -5.12, 150),
                            (-4.56, -11.3, -60), (-2.61, -11.27, 60), (18.99, 2.62, -31),
                            (17.54, 7.05, -58)):
            self._bench(x, z, angle)
        for x, z in ((-2.12, 12.35), (2.12, 12.35), (-1.97, 6.48), (1.94, 5.21),
                     (-5.1, 3.58), (-3.54, -2.82), (2.84, -4.34), (7.91, -4.93),
                     (8.92, 7.08), (-8.9, -1.05), (-7.4, -7.93), (-8.2, 3.78),
                     (11.5, 9.05), (16.2, 11.1), (18.15, 5.8), (-5.65, -10.87)):
            self._lamppost(x, z)
        glPopAttrib()
