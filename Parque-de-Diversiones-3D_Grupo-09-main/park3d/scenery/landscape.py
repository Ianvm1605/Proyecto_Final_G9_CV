"""Escenario del parque: el entorno fijo (terreno, bosque, portada) y los objetos del Constructor.

Las coordenadas usan Y como altura. El parque está en Y = 0 y el terreno se ondula fuera de
la zona edificable. Cada objeto colocado se dibuja en sus coordenadas locales después de
aplicar su matriz T(centro) · R(θ).
"""

from __future__ import annotations

from math import cos, pi, sin, tau
from pathlib import Path

from OpenGL.GL import (
    GL_AMBIENT_AND_DIFFUSE, GL_COLOR_MATERIAL, GL_FRONT_AND_BACK, GL_LIGHTING_BIT, GL_QUADS,
    GL_SHININESS, GL_SPECULAR, GL_TEXTURE_2D, GL_TRIANGLES, glBegin, glCallList, glColor3f,
    glColorMaterial, glDeleteLists, glDisable, glEnable, glEnd, glMaterialf, glMaterialfv, glNormal3f,
    glPopAttrib, glPopMatrix, glPushAttrib, glPushMatrix, glRotatef, glTexCoord2f, glTranslatef, glVertex3f,
)

from park3d.assets import load_texture
from park3d.geometry.color_models import hsv_to_rgb
from park3d.scene.layout import CELL
from park3d.scene.plan import TILE, fill_tiles
from park3d.scenery.architecture import ArchitectureMixin, KIOSK_STYLES
from park3d.scenery.materials import COPPER, GRASS, IRON, IVORY, LETTERING, PATH, WOOD, MaterialsMixin
from park3d.scenery.terrain import TerrainMixin

__all__ = [
    'LandscapeMixin', 'MaterialsMixin', 'TerrainMixin', 'ArchitectureMixin', 'COPPER', 'GRASS',
    'IRON', 'IVORY', 'LETTERING', 'PATH', 'WOOD',
]

FOUNTAIN_SPRAY = (0.0, 0.0)          # centro local del surtidor
GARDEN_RADIUS = 1.32                 # octágono del cantero dentro de sus 3 × 3 celdas
ENTRANCE_PLAZA = (-3.0, 8.0, 3.0, 12.0)   # x0, z0, x1, z1 de la entrada (celdas fijas)


class LandscapeMixin(MaterialsMixin, TerrainMixin, ArchitectureMixin):
    """Entorno fijo más los objetos que el usuario coloca en el Constructor."""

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
        for label in ("PARQUE VISUAL", *(label for _, label in KIOSK_STYLES)):
            self._text_texture(label, 30, LETTERING)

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

    # ------------------------------------------------------------------ entorno fijo
    def draw_landscape(self) -> None:
        """Terreno, bosque exterior, portada y plaza de la entrada (no dependen del diseño)."""
        glPushAttrib(GL_LIGHTING_BIT)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.10, 0.10, 0.08, 1))
        glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 18)
        self._terrain()
        self._forest()
        self._entrance_plaza()
        self._pedestrian_arch()
        self._gate()
        glPopAttrib()

    def _paving(self, x0: float, z0: float, x1: float, z1: float, y: float) -> None:
        glNormal3f(0, 1, 0)
        for x, z in ((x0, z0), (x0, z1), (x1, z1), (x1, z0)):
            glTexCoord2f(x * 0.63, z * 0.63)
            glVertex3f(x, y, z)

    def _entrance_plaza(self) -> None:
        """Plaza de la entrada y el acceso que sale del parque por la portada."""
        x0, z0, x1, z1 = ENTRANCE_PLAZA
        glColor3f(0.43, 0.37, 0.29)
        glBegin(GL_QUADS)
        self._paving(x0 - 0.12, z0 - 0.12, x1 + 0.12, z1 + 0.12, 0.012)
        self._paving(-1.72, z1, 1.72, 18.0, 0.012)
        glEnd()
        self._ground_material("stone", PATH)
        glBegin(GL_QUADS)
        self._paving(x0, z0, x1, z1, 0.024)
        self._paving(-1.6, z1, 1.6, 18.0, 0.024)
        glEnd()
        glDisable(GL_TEXTURE_2D)

    def draw_scenery(self, park, layout: bool = True) -> None:
        """Entorno fijo y, si `layout`, los objetos y el cerco del diseño del usuario."""
        key = (self.day_mode, self.show_texture)
        if key not in self._landscape_lists:
            self._landscape_lists[key] = self._compile(self.draw_landscape)
        glCallList(self._landscape_lists[key])
        if not layout:
            return
        glPushAttrib(GL_LIGHTING_BIT)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.10, 0.10, 0.08, 1))
        hull = tuple(park.hull)
        self._keyed_list("fence", hull, lambda: self._fences(list(hull)))
        # Caminos y objetos van en listas separadas: pintar un camino no recompila los árboles.
        layout = park.layout
        paths = [item for item in layout.items if item.kind == "path"]
        objects = [item for item in layout.items if item.kind not in ("path", "entrance", "coaster", "wheel", "carousel")]
        self._keyed_list("paths", (tuple(item.cell for item in paths), self.show_texture),
                         lambda: self._path_tiles(paths))
        self._keyed_list("objects", (tuple(item.key() for item in objects), self.day_mode, self.show_texture),
                         lambda: self._draw_objects(objects))
        self._draw_visitors(park)
        glPopAttrib()

    def _draw_visitors(self, park) -> None:
        """Anima el mismo modelo de peatón del plano anterior sobre los caminos de la cuadrícula."""
        looks = (
            ((0.22, 0.41, 0.69), (0.82, 0.55, 0.38)),
            ((0.72, 0.29, 0.21), (0.64, 0.42, 0.30)),
            ((0.24, 0.55, 0.32), (0.92, 0.71, 0.55)),
            ((0.56, 0.32, 0.66), (0.49, 0.31, 0.23)),
        )
        pants = (0.24, 0.28, 0.29)
        for index, cell in enumerate(park.layout.visitors):
            (x, z), heading, walking = park.layout.visitor_pose(cell, park.elapsed)
            coat, skin = looks[index % len(looks)]
            glPushMatrix()
            glTranslatef(x, 0.03, z)
            glRotatef(heading, 0, 1, 0)
            self._sphere(0, 0.92, 0, 0.158, 0.27, 0.103, coat, 8)
            self._sphere(0, 1.23, 0.014, 0.102, 0.12, 0.095, skin, 9)
            self._sphere(0, 1.30, -0.023, 0.104, 0.063, 0.102, (0.20, 0.15, 0.12), 8)
            stride = 0.145 * sin(park.elapsed * 9.0 + index * 2.1) if walking else 0.0
            for side in (-1, 1):
                foot = side * stride
                lift = max(0.0, foot) * 0.33
                self.tube((side * 0.071, 0.76, 0), (side * 0.080, 0.39, foot * 0.66), 0.056, pants, 6)
                self.tube((side * 0.080, 0.41, foot * 0.66), (side * 0.081, 0.09 + lift, foot), 0.046, pants, 6)
                self.box(side * 0.081, 0.064 + lift, foot + 0.028, 0.046, 0.036, 0.088, pants)
                self.tube((side * 0.125, 1.06, 0), (side * 0.201, 0.75, -foot), 0.036, coat, 6)
                self._sphere(side * 0.201, 0.725, -foot, 0.033, 0.047, 0.032, skin, 6)
            glPopMatrix()

    # ------------------------------------------------------------------ objetos del Constructor
    def _draw_objects(self, objects) -> None:
        """Decoración colocada; las atracciones se dibujan aparte porque se animan."""
        # El estilo depende del orden o de la celda, no del identificador: así una caseta o un
        # árbol se ve igual después de guardar y cargar el parque.
        kiosks = gardens = 0
        for item in objects:
            x, z = item.center()
            if item.kind == "garden":
                self._garden(item, gardens)
                gardens += 1
                continue
            glPushMatrix()
            glTranslatef(x, 0, z)
            glRotatef(-item.angle, 0, 1, 0)       # misma rotación que R(θ) en el plano (x, z)
            if item.kind == "kiosk":
                color, label = KIOSK_STYLES[kiosks % len(KIOSK_STYLES)]
                self._kiosk(0.0, 0.0, color, label)
                kiosks += 1
            elif item.kind == "fountain":
                self._fountain(*FOUNTAIN_SPRAY)
            elif item.kind == "tree":
                self._orchard_tree(0.0, 0.0, 0.82, item.column * 31 + item.row * 7)
            elif item.kind == "bench":
                self._bench(0.0, 0.0, 0.0)
            elif item.kind == "lamp":
                self._lamppost(0.0, 0.0)
            glPopMatrix()

    def _path_tiles(self, paths) -> None:
        """Baldosas de piedra con un borde oscuro; caminos vecinos se funden en una franja."""
        if not paths:
            return
        half = CELL / 2
        glColor3f(0.43, 0.37, 0.29)
        glBegin(GL_QUADS)
        for item in paths:
            x, z = item.center()
            self._paving(x - half - 0.06, z - half - 0.06, x + half + 0.06, z + half + 0.06, 0.012)
        glEnd()
        self._ground_material("stone", PATH)
        glBegin(GL_QUADS)
        for item in paths:
            x, z = item.center()
            self._paving(x - half, z - half, x + half, z + half, 0.022)
        glEnd()
        glDisable(GL_TEXTURE_2D)

    def _garden(self, item, order: int) -> None:
        """Cantero: el octágono local pasa por la matriz del objeto y el relleno scan-line
        lo convierte en baldosas de TILE metros, cada una con una mata de flores."""
        octagon = [item.to_world((GARDEN_RADIUS * cos(tau * (i + 0.5) / 8), GARDEN_RADIUS * sin(tau * (i + 0.5) / 8)))
                   for i in range(8)]
        for (ax, az), (bx, bz) in zip(octagon, octagon[1:] + octagon[:1]):
            self.tube((ax, 0.06, az), (bx, 0.06, bz), 0.07, IVORY, 6)
        half = TILE * 0.46
        hue_base = (330 + order * 67) % 360
        for index, (x, z) in enumerate(fill_tiles(octagon)):
            hue = (hue_base + 18 * sin(index * 1.3)) % 360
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

    def draw_water(self, park) -> None:
        """Gotas de cada fuente colocada, animadas con la fase del parque."""
        fountains = [item for item in park.layout.items if item.kind == "fountain"]
        if not fountains:
            return
        phase = park.fountain_phase
        glBegin(GL_TRIANGLES)
        glNormal3f(0, 1, 0)
        glColor3f(0.76, 0.87, 0.86)
        for item in fountains:
            cx, cz = item.center()
            for direction in range(10):
                angle = direction * 2 * pi / 10
                ax, az = cos(angle), sin(angle)
                for step in range(11):
                    t = (phase + step / 11 + direction * 0.121) % 1
                    radius = 0.14 + t * 1.05
                    y = 1.12 + t * (1.35 - 2.13 * t)
                    x, z = cx + radius * ax, cz + radius * az
                    glVertex3f(x + az * 0.014, y, z - ax * 0.014)
                    glVertex3f(x - az * 0.014, y, z + ax * 0.014)
                    glVertex3f(x + 0.045 * ax, y + 0.065 * (1 - 2 * t), z + 0.045 * az)
        glEnd()
