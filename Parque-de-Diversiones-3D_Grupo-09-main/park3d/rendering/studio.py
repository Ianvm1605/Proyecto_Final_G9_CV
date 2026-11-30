"""Laboratorio visual 2D con herramientas para explorar el mismo plano del parque."""

from __future__ import annotations

from functools import lru_cache
from math import ceil, cos, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_TRIANGLE_FAN
from OpenGL.GL import glBegin, glClear, glColor4f, glEnd, glVertex2f

from park3d.geometry.algorithms import (
    basic_line, bresenham_circle, bresenham_line, cohen_sutherland, coverage_line, dda_line,
    koch_curve, midpoint_circle, sample_bezier,
)
from park3d.geometry import brep
from park3d.geometry.clipping import polygon_area, sutherland_hodgman
from park3d.geometry.raster import scanline_fill
from park3d.geometry.transforms import identity3, rotate2, scale2, shear2, transform2, translate2
from park3d.geometry.color_models import hsv_to_rgb, rgb_to_hsv
from park3d.geometry.csg import Box, Circle, polygonize
from park3d.geometry.surfaces import bezier_patch_point
from park3d.geometry.transforms3d import multiply4, rotation_y, scale3, transform_point, translation3

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel


INK = (0.063, 0.094, 0.086, 1.0)
CARD = (0.111, 0.153, 0.138, 1.0)
WELL = (0.079, 0.122, 0.108, 1.0)
BORDER = (0.217, 0.283, 0.253, 1.0)
CREAM = (0.955, 0.931, 0.857, 1.0)
SAGE = (0.645, 0.731, 0.677, 1.0)
JADE = (0.49, 0.82, 0.67, 1.0)
CORAL = (0.98, 0.54, 0.43, 1.0)
SAND = (0.95, 0.8, 0.52, 1.0)
LILAC = (0.76, 0.67, 0.91, 1.0)

LAYERS = ("Plano", "Rasterización", "Curvas", "Matrices 2D", "Matrices 3D", "Color RGB / HSV",
          "Superficie Bézier", "Sólidos CSG", "Zonas: recorte y relleno", "B-rep")
TRANSFORMS = (
    ("Identidad", identity3()),
    ("Traslación", translate2(3, 2)),
    ("Rotación · 35°", rotate2(35)),
    ("Escala · 1.4 × 0.7", scale2(1.4, 0.7)),
    ("Reflexión · eje Z", scale2(-1, 1)),
    ("Cizallamiento", shear2(0.7, 0)),
)
TRANSFORMS_3D = (
    ("Traslación 3D", translation3(1.5, 0.5, 0.7)),
    ("Rotación Y · 35°", rotation_y(35)),
    ("Escala 3D", scale3(1.35, 0.75, 0.9)),
    ("Composición T·R·S", multiply4(translation3(0.8, 0.4, 0),
                                    multiply4(rotation_y(28), scale3(1.2, 0.8, 1.0)))),
)
# Alturas de los 16 controles de un parche bicúbico; x y z forman una rejilla regular.
PATCH_PRESETS = (
    ("Colina", ((0, 1, 1, 0), (1, 3.4, 3.4, 1), (1, 3.4, 3.4, 1), (0, 1, 1, 0))),
    ("Silla de montar", ((3, 1, 1, -1), (1, 0.5, 0.5, 1), (1, 0.5, 0.5, 1), (-1, 1, 1, 3))),
    ("Lona", ((2.6, 2.6, 2.6, 2.6), (2.2, 1.6, 1.6, 2.2), (1.4, 0.6, 0.6, 1.4), (0.8, 0.8, 0.8, 0.8))),
)
# Regiones del plano combinadas con CSG: plaza (A), glorieta (B) y fuente (C).
CSG_A = Box(-1.5, 0.5, 4.5, 3.0)
CSG_B = Circle(3.0, 1.5, 3.4)
CSG_C = Circle(-1.8, 0.2, 1.9)
CSG_OPERATIONS = (
    ("A unión B", CSG_A | CSG_B),
    ("A intersección B", CSG_A & CSG_B),
    ("A menos B", CSG_A - CSG_B),
    ("(A unión B) menos C", (CSG_A | CSG_B) - CSG_C),
)
CSG_CELL = 0.5
# Zonas del plano que sobresalen del parque; se recortan y luego se rellenan.
ZONES = (
    ("Plaza norte", ((-7.0, 6.0), (7.0, 6.0), (9.0, 17.0), (-9.0, 17.0))),
    ("Laguna", tuple((13.0 + 7.5 * cos(tau * i / 6), 3.0 + 6.0 * sin(tau * i / 6)) for i in range(6))),
    ("Parcela", ((-23.0, -21.0), (-4.0, -13.0), (-15.0, -1.0))),
)
ZONE_WINDOWS = ("Envolvente del parque", "Ventana rectangular")
RECT_WINDOW = ((-12.0, -12.0), (12.0, -12.0), (12.0, 12.0), (-12.0, 12.0))


def _open_box():
    solid = brep.box(3.0, 2.0, 2.4)
    return brep.BRep(solid.vertices, solid.faces[:-1])


BREP_MODELS = (
    ("Caseta", brep.kiosk()),
    ("Bloque con túnel", brep.frame()),
    ("Caja sin una cara", _open_box()),
)


@lru_cache(maxsize=32)
def zone_layer(window: tuple) -> list[tuple[list, list, list]]:
    """Para cada zona: polígono original, polígono recortado y píxeles del relleno."""
    result = []
    for _, polygon in ZONES:
        clipped = sutherland_hodgman(list(polygon), list(window)) if len(window) >= 3 else []
        result.append((list(polygon), clipped, scanline_fill(clipped)))
    return result


def patch_net(preset: int):
    _, heights = PATCH_PRESETS[preset]
    return [[(-4.5 + 3 * i, heights[i][j], -4.5 + 3 * j) for j in range(4)] for i in range(4)]


@lru_cache(maxsize=None)
def csg_layer(operation: int):
    """Celdas interiores (por el centro) y frontera extraída de una operación CSG."""
    _, shape = CSG_OPERATIONS[operation]
    count = round(20 / CSG_CELL)
    centers = [(-10 + CSG_CELL * (i + 0.5), -10 + CSG_CELL * (j + 0.5)) for i in range(count) for j in range(count)]
    inside = [point for point in centers if shape.contains(point)]
    segments, _ = polygonize(shape, (-10, -10, 10, 10), 0.25)
    return inside, segments, len(centers)


BEZIER_PATH = sample_bezier([(-8, -6), (-2, -2), (3, -9), (8, -4)])
KOCH_PATH = koch_curve((-7, 1), (7, 1), 3)


class EditorMixin:
    """Panel de demostración, edición del trazado y transformaciones homogéneas."""

    editor_layer = 0
    editor_transform = 0
    editor_transform3d = 0
    editor_patch = 0
    editor_csg = 3
    editor_zone_window = 0
    editor_brep = 0
    editor_selected_control: int | None = None

    @property
    def editor_extent(self) -> int:
        return 21 if self.editor_layer in (0, 2, 8) else 10

    def _studio_frames(self):
        margin = 26
        top = 158 if self.height >= 590 else 139
        bottom = self.height - 26
        panel_width = min(330, max(232, int(self.width * 0.29)))
        panel_left = self.width - margin - panel_width
        return margin, top, panel_left - 16, bottom, panel_left, panel_width

    def editor_layout(self) -> tuple[float, float, float, float]:
        left, top, right, bottom, _, _ = self._studio_frames()
        board_top = top + 39
        available_height = bottom - board_top - 42
        side = max(24, min(right - left - 55, available_height))
        x = (left + right - side) / 2
        y = board_top + (available_height - side) / 2
        return x, y, x + side, y + side

    def _editor_buttons(self):
        _, top, _, _, x, width = self._studio_frames()
        row = 39 if self.height >= 610 else 34
        for index, action in enumerate(("layer", "transform", "clip", "aa", "reset")):
            yield action, (x + 14, top + 47 + index * (row + 6), width - 28, row)

    def editor_action_at(self, position: tuple[float, float]) -> str | None:
        mx, my = position
        for action, (x, y, width, height) in self._editor_buttons():
            if x <= mx < x + width and y <= my < y + height:
                return action
        return None

    def cycle_editor_layer(self) -> None:
        self.editor_layer = (self.editor_layer + 1) % len(LAYERS)

    def cycle_editor_transform(self) -> None:
        if self.editor_layer == 3:
            self.editor_transform = (self.editor_transform + 1) % len(TRANSFORMS)
        elif self.editor_layer == 4:
            self.editor_transform3d = (self.editor_transform3d + 1) % len(TRANSFORMS_3D)
        elif self.editor_layer == 6:
            self.editor_patch = (self.editor_patch + 1) % len(PATCH_PRESETS)
        elif self.editor_layer == 7:
            self.editor_csg = (self.editor_csg + 1) % len(CSG_OPERATIONS)
        elif self.editor_layer == 8:
            self.editor_zone_window = (self.editor_zone_window + 1) % len(ZONE_WINDOWS)
        elif self.editor_layer == 9:
            self.editor_brep = (self.editor_brep + 1) % len(BREP_MODELS)
        else:
            self.editor_layer = 3

    def reset_editor_demos(self) -> None:
        self.editor_layer = self.editor_transform = self.editor_transform3d = self.editor_patch = 0
        self.editor_csg = 3
        self.editor_zone_window = self.editor_brep = 0
        self.editor_selected_control = None

    def adjust_editor_height(self, park: ParkModel, change: float) -> None:
        selected = self.editor_selected_control
        if self.editor_layer in (0, 2) and selected is not None:
            park.move_control_height(selected, park.track_heights[selected] + change)

    @staticmethod
    def _studio_fill(points, color) -> None:
        glColor4f(*color)
        glBegin(GL_TRIANGLE_FAN)
        for point in points:
            glVertex2f(*point)
        glEnd()

    def _map_line(self, points, color, width=1, closed=False) -> None:
        self.line2([self.world_to_editor(point) for point in points], color, width, closed)

    def _map_mark(self, point, color, size=7) -> None:
        x, y = self.world_to_editor(point)
        self.rect(x - size / 2, y - size / 2, size, size, color)

    def _studio_grid(self) -> None:
        left, top, right, bottom = self.editor_bounds
        self.rect(left, top, right - left, bottom - top, WELL)
        extent = self.editor_extent
        interval = 2 if extent > 10 else 1
        edge = extent - extent % interval
        for value in range(-edge, edge + 1, interval):
            x, _ = self.world_to_editor((value, 0))
            _, y = self.world_to_editor((0, value))
            major = value % (5 * interval) == 0
            color = BORDER if major else (0.144, 0.201, 0.168, 1.0)
            if not value:
                color = (0.35, 0.49, 0.41, 1.0)
            self.line2([(x, top), (x, bottom)], color)
            self.line2([(left, y), (right, y)], color)
            if major:
                label = str(value)
                label_width = self._font(11).size(label)[0]
                self.text(label, x - label_width / 2, bottom + 3, 11, SAGE)
                self.text(label, left - label_width - 6, y - 8, 11, SAGE)
        self.text("X", right + 16, bottom - 10, 12, JADE)
        self.text("Z", left - 34, top + 8, 12, JADE)

    def _studio_park(self, park: ParkModel) -> None:
        hull = [self.world_to_editor(point) for point in park.hull]
        if len(hull) > 2:
            self._studio_fill(hull, (0.27, 0.52, 0.39, 0.17))
        self.line2(hull, (0.45, 0.76, 0.62, 0.66), 1.6, True)
        for point in park.user_points:
            self._map_mark(point, JADE, 5)

        landmarks = (
            ((7, -7), 1.5, "Rueda"),
            ((-7.1, 5.5), 1.8, "Carrusel"),
        )
        for (cx, cz), radius, name in landmarks:
            circle = [(cx + radius * cos(tau * i / 40), cz + radius * sin(tau * i / 40)) for i in range(40)]
            self._map_line(circle, (0.75, 0.72, 0.52, 0.65), 1.4, True)
            self._map_mark((cx, cz), SAND, 4)
            x, y = self.world_to_editor((cx, cz - radius))
            self.text(name, x - 18, y + 3, 11, SAND)

        self._map_line(BEZIER_PATH, (0.74, 0.69, 0.85, 0.56), 1.5)
        self._studio_track(park)

    def _studio_track(self, park: ParkModel) -> None:
        self._map_line(park.control_points, (0.94, 0.67, 0.45, 0.44), 1, True)
        self._map_line(park.track_2d, (0.43, 0.18, 0.13, 1), 5)
        self._map_line(park.track_2d, CORAL, 2.4)
        for index, point in enumerate(park.control_points):
            selected = index == self.editor_selected_control
            self._map_mark(point, INK, 15 if selected else 9)
            self._map_mark(point, JADE if selected else SAND, 10 if selected else 5)
            if selected:
                x, y = self.world_to_editor(point)
                self.text(f"P{index + 1:02}", x + 9, y - 15, 12, JADE)
        station_x, _, station_z = park.track_position(park.station_progress)
        sx, sy = self.world_to_editor((station_x, station_z))
        self.rect(sx - 4, sy - 4, 8, 8, JADE)
        self.text("Estación", sx + 7, sy + 6, 11, JADE)
        x, _, z = park.track_position(park.ride_progress)
        self._map_mark((x, z), INK, 11)
        self._map_mark((x, z), CREAM, 7)

    def _studio_raster(self) -> None:
        # Títulos por encima de las muestras, con espacio propio entre algoritmos.
        samples = (
            (basic_line((-8, 7), (-2, 5)), SAND, "Ecuación directa", (-8.5, 9)),
            (dda_line((-8, 2), (-2, 0)), JADE, "DDA", (-8.5, 4)),
            (bresenham_line((-8, -3), (-2, -5)), CORAL, "Bresenham · recta", (-8.5, -1)),
            (bresenham_circle((5, 6), 2), LILAC, "Bresenham · círculo", (1.5, 9)),
            (midpoint_circle((5, -1), 2), SAND, "Punto medio", (1.5, 2)),
        )
        for pixels, color, label, anchor in samples:
            for point in pixels:
                self._map_mark(point, color, 11)
            x, y = self.world_to_editor(anchor)
            self.text(label, x, y, 12, color)
        start, end = (-8, -8), (8, -7)
        if self.antialias:
            for x, y, coverage in coverage_line(start, end):
                self._map_mark((x, y), (*CREAM[:3], coverage), 11)
        else:
            for point in bresenham_line(start, end):
                self._map_mark(point, CREAM, 11)
        x, y = self.world_to_editor((-8.5, -6))
        self.text("Cobertura activada" if self.antialias else "Cobertura desactivada", x, y, 12, CREAM)

    def _studio_curves(self, park: ParkModel) -> None:
        self._studio_track(park)
        self._map_line([(1.25 * x, z - 7) for x, z in BEZIER_PATH], LILAC, 2.5)
        self._map_line([(1.25 * x, z + 13) for x, z in KOCH_PATH], JADE, 2.1)

    def _studio_matrices(self) -> None:
        _, matrix = TRANSFORMS[self.editor_transform]
        footprint = [(-5, -3), (4, -3), (4, 1), (1, 1), (1, 4), (-5, 4)]
        transformed = [transform2(point, matrix) for point in footprint]
        self._map_line(footprint, SAGE, 2, True)
        self._map_line(transformed, JADE, 3, True)
        for source, result in zip(footprint, transformed):
            self._map_line([source, result], (0.81, 0.60, 0.42, 0.7), 1)
            self._map_mark(source, SAGE, 5)
            self._map_mark(result, SAND, 7)

    def _studio_matrices3d(self) -> None:
        _, matrix = TRANSFORMS_3D[self.editor_transform3d]
        vertices = ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                    (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))
        edges = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
                 (0, 4), (1, 5), (2, 6), (3, 7))

        def project(point):
            x, y, z = point
            return (x - z * 0.58) * 2.2, (y + z * 0.38) * 2.2

        original = [project(point) for point in vertices]
        moved = [project(transform_point(point, matrix)) for point in vertices]
        for a, b in edges:
            self._map_line((original[a], original[b]), SAGE, 1.5)
            self._map_line((moved[a], moved[b]), JADE, 2.5)
        for point in moved:
            self._map_mark(point, SAND, 5)

    def _studio_color(self) -> None:
        hues = (0, 35, 70, 145, 205, 275)
        for index, hue in enumerate(hues):
            rgb = hsv_to_rgb((hue, 0.72, 0.92))
            x, y = -8.2 + index * 2.65, 4.3
            self._map_line(((x, y), (x + 1.8, y)), (*rgb, 1.0), 12)
            converted = rgb_to_hsv(rgb)
            self._map_mark((x + 0.9, y), CREAM, 4)
            label_x, label_y = self.world_to_editor((x, y - 1.25))
            self.text(f"{round(converted[0])}°", label_x, label_y, 11, CREAM)
        self.text("Mismo color: RGB ↔ HSV", *self.world_to_editor((-8.4, -1.2)), 14, CREAM)

    @staticmethod
    def _oblique(point, scale=1.0, lift=-1.5):
        """Proyección oblicua: x' = x − 0,58 z, y' = y + 0,38 z (las caras paralelas a XY no se deforman)."""
        x, y, z = point
        return (x - z * 0.58) * scale, (y + z * 0.38) * scale + lift

    def _studio_surface(self) -> None:
        net = patch_net(self.editor_patch)
        for row in net:
            self._map_line([self._oblique(point) for point in row], SAGE, 1.2)
        for j in range(4):
            self._map_line([self._oblique(net[i][j]) for i in range(4)], SAGE, 1.2)
        steps = 16
        for k in range(9):
            t = k / 8
            self._map_line([self._oblique(bezier_patch_point(net, t, s / steps)) for s in range(steps + 1)], JADE, 2)
            self._map_line([self._oblique(bezier_patch_point(net, s / steps, t)) for s in range(steps + 1)], JADE, 2)
        for row in net:
            for point in row:
                self._map_mark(self._oblique(point), SAND, 6)

    def _studio_csg(self) -> None:
        inside, segments, _ = csg_layer(self.editor_csg)
        left, _, right, _ = self.editor_bounds
        size = max(2.0, CSG_CELL * (right - left) / (2 * self.editor_extent) - 2)
        for point in inside:
            self._map_mark(point, (*JADE[:3], 0.55), size)
        for shape in (CSG_A, CSG_B, CSG_C):
            if isinstance(shape, Circle):
                outline = [(shape.cx + shape.radius * cos(tau * i / 48), shape.cy + shape.radius * sin(tau * i / 48))
                           for i in range(48)]
            else:
                x0, x1 = shape.cx - shape.half_width, shape.cx + shape.half_width
                y0, y1 = shape.cy - shape.half_height, shape.cy + shape.half_height
                outline = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            self._map_line(outline, SAGE, 1.2, True)
        for start, end in segments:
            self._map_line([start, end], CORAL, 2.4)
        for name, (x, y) in (("A", (-5.6, 2.4)), ("B", (5.6, 4.6)), ("C", (-1.95, -0.25))):
            px, py = self.world_to_editor((x, y))
            self.text(name, px, py, 14, CREAM)

    def zone_window(self, park: ParkModel) -> tuple:
        if self.editor_zone_window == 0 and len(park.hull) >= 3:
            return tuple(park.hull)
        return RECT_WINDOW

    def _studio_zones(self, park: ParkModel) -> None:
        window = self.zone_window(park)
        left, _, right, _ = self.editor_bounds
        size = max(2.0, (right - left) / (2 * self.editor_extent) - 2)
        for _, clipped, pixels in zone_layer(window):
            for pixel in pixels:
                self._map_mark(pixel, (*JADE[:3], 0.6), size)
        for original, clipped, _ in zone_layer(window):
            self._map_line(original, SAGE, 1.2, True)
            if clipped:
                self._map_line(clipped, CORAL, 2.4, True)
        self._map_line(list(window), SAND, 1.6, True)
        for point in park.user_points:
            self._map_mark(point, SAND, 5)

    def _brep_points(self):
        solid = BREP_MODELS[self.editor_brep][1]
        xs, ys, zs = zip(*solid.vertices)
        cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
        return solid, [self._oblique((x - cx, y - cy, z - cz), 2.3, 0.0) for x, y, z in solid.vertices]

    def _studio_brep(self) -> None:
        solid, points = self._brep_points()
        for a, b in sorted(solid.edges):
            open_edge = solid.twin((a, b)) is None or solid.twin((b, a)) is None
            self._map_line([points[a], points[b]], CORAL if open_edge else JADE, 3 if open_edge else 2)
        for point in points:
            self._map_mark(point, SAND, 6)

    def _studio_clip(self) -> None:
        scale = self.editor_extent / 10
        bounds = tuple(value * scale for value in (-4, -9, 4, -4))
        start, end = (-9 * scale, -8 * scale), (8 * scale, -3 * scale)
        x0, z0, x1, z1 = bounds
        self._map_line([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], CREAM, 1.4, True)
        self._map_line([start, end], (0.69, 0.76, 0.70, 0.55), 2)
        clipped = cohen_sutherland(start, end, bounds)
        if clipped:
            self._map_line(clipped, SAND, 3.4)

    def _studio_legend(self, x: float, y: float) -> None:
        legends = (
            ((CORAL, "Trazado"), (SAND, "Puntos de control"), (JADE, "Envolvente de Graham"), (LILAC, "Sendero")),
            ((SAND, "Cada cuadrado representa un píxel calculado"),),
            ((CORAL, "B-spline cúbica"), (LILAC, "Bézier"), (JADE, "Fractal de Koch")),
            ((SAGE, "Antes"), (JADE, "Transformado")),
            ((SAGE, "Cubo original"), (JADE, "Transformado · proyección oblicua")),
            ((CORAL, "RGB generado desde HSV"), (CREAM, "Tono en grados")),
            ((SAGE, "Red de control"), (JADE, "Curvas isoparamétricas"), (SAND, "Controles")),
            ((JADE, "Celdas interiores"), (CORAL, "Frontera extraída"), (SAGE, "Primitivas A, B y C")),
            ((SAGE, "Zona original"), (CORAL, "Zona recortada"), (JADE, "Relleno scan-line"), (SAND, "Ventana")),
            ((JADE, "Aristas con dos caras"), (CORAL, "Aristas abiertas"), (SAND, "Vértices")),
        )
        for color, label in legends[self.editor_layer]:
            self.rect(x, y + 6, 7, 7, color)
            self.text(label, x + 13, y, 11, CREAM)
            x += self._font(11).size(label)[0] + 27

    def _studio_profile(self, park: ParkModel, x: float, y: float, width: float, bottom: float) -> None:
        elevations = [point[1] for point in park.track_3d]
        peak = max(elevations)
        self.rect(x, y, width, bottom - y, WELL)
        self.text("PERFIL DEL RECORRIDO", x + 11, y + 8, 11, SAGE)
        fields = (
            (str(len(park.control_points)), "Puntos"),
            (f"{park.track_length:.0f} m", "Longitud"),
            (f"{peak:.1f} m", "Altura máx."),
        )
        for column, (value, label) in enumerate(fields):
            column_x = x + 11 + column * (width - 18) / 3
            self.text(value, column_x, y + 23, 17, CREAM)
            self.text(label, column_x, y + 43, 11, SAGE)

        chart_left, chart_right = x + 11, x + width - 11
        chart_top, chart_bottom = y + 62, bottom - 24
        if chart_bottom > chart_top + 8:
            maximum = max(1, ceil(peak))
            plot_width, plot_height = chart_right - chart_left, chart_bottom - chart_top

            def profile_point(progress: float, elevation: float) -> tuple[float, float]:
                return chart_left + progress * plot_width, chart_bottom - elevation / maximum * plot_height

            self.line2([(chart_left, chart_top), (chart_right, chart_top)], BORDER)
            self.line2([(chart_left, chart_bottom), (chart_right, chart_bottom)], BORDER)
            step = max(1, len(park.track_3d) // 96)
            length = max(1e-6, park.track_length)
            profile = [profile_point(park.track_distances[i] / length, elevations[i])
                       for i in range(0, len(elevations) - 1, step)]
            profile.append(profile_point(1.0, elevations[-1]))
            self.line2(profile, CORAL, 1.7)
            station_x, _ = profile_point(park.station_progress, 0)
            self.line2([(station_x, chart_top), (station_x, chart_bottom)], (0.49, 0.82, 0.67, 0.5))
            _, current_height, _ = park.track_position(park.ride_progress)
            train_x, train_y = profile_point(park.ride_progress, current_height)
            self.line2([(train_x, train_y), (train_x, chart_bottom)], (0.92, 0.87, 0.74, 0.40))
            self.rect(train_x - 2.5, train_y - 2.5, 5, 5, CREAM)

        selected = self.editor_selected_control
        hint = ("Arrastra un punto para editar."
                if selected is None else f"P{selected + 1:02} · {park.track_heights[selected]:.2f} m  [ ] Altura")
        self.text(hint, x + 11, bottom - 17, 11, JADE)

    def _studio_panel(self, park: ParkModel, clip_demo: bool) -> None:
        _, top, _, bottom, left, panel_width = self._studio_frames()
        self.rect(left, top, panel_width, bottom - top, CARD)
        self.text("HERRAMIENTAS", left + 17, top + 16, 13, SAGE)
        name, matrix = TRANSFORMS[self.editor_transform]
        if self.editor_layer == 4:
            name, _ = TRANSFORMS_3D[self.editor_transform3d]
        elif self.editor_layer == 6:
            name = "Forma · " + PATCH_PRESETS[self.editor_patch][0]
        elif self.editor_layer == 7:
            name = "Operación · " + CSG_OPERATIONS[self.editor_csg][0]
        elif self.editor_layer == 8:
            name = "Ventana · " + ZONE_WINDOWS[self.editor_zone_window]
        elif self.editor_layer == 9:
            name = "Sólido · " + BREP_MODELS[self.editor_brep][0]
        buttons = {
            "layer": ("B", LAYERS[self.editor_layer]),
            "transform": ("X", name if self.editor_layer in (3, 4, 6, 7, 8, 9) else "Transformaciones 2D / 3D"),
            "clip": ("V", "Recorte activo" if clip_demo else "Recorte de líneas"),
            "aa": ("F", "Suavizado activado" if self.antialias else "Suavizado desactivado"),
            "reset": ("R", "Restaurar plano"),
        }
        for action, (x, y, width, height) in self._editor_buttons():
            key, label = buttons[action]
            selected = action == "layer" or (action == "clip" and clip_demo)
            self.rect(x, y, width, height, BORDER if selected else WELL)
            self.rect(x + 8, y + 7, 25, height - 14, JADE if selected else CARD)
            self.text(key, x + 16, y + (height - 15) / 2, 12, INK if selected else JADE)
            self.text(label, x + 45, y + (height - 18) / 2, 14, CREAM)
            if action in {"layer", "transform"}:
                self.text("›", x + width - 20, y + (height - 18) / 2, 14, JADE)
        matrix_y = bottom - 123
        if self.editor_layer in (3, 4):
            self.rect(left + 14, matrix_y - 8, panel_width - 28, 106, WELL)
            matrix = matrix if self.editor_layer == 3 else TRANSFORMS_3D[self.editor_transform3d][1]
            self.text("Matriz homogénea 3 × 3" if self.editor_layer == 3 else "Matriz homogénea 4 × 4",
                      left + 27, matrix_y + 2, 13, SAGE)
            for row, values in enumerate(matrix):
                for column, value in enumerate(values):
                    self.text(f"{0 if abs(value) < .005 else value:.2f}", left + 24 + column * 48,
                              matrix_y + 25 + row * 15, 11, CREAM)
        elif self.editor_layer == 6:
            self.text("Parche bicúbico de 4 × 4 controles", left + 17, matrix_y + 14, 15, CREAM)
            self.text("S(u, v) = Σ Σ B(u) B(v) P", left + 17, matrix_y + 46, 13, SAGE)
            self.text("X cambia la forma de la red.", left + 17, matrix_y + 66, 13, SAGE)
        elif self.editor_layer == 7:
            inside, _, total = csg_layer(self.editor_csg)
            self.text(CSG_OPERATIONS[self.editor_csg][0], left + 17, matrix_y + 14, 15, CREAM)
            self.text(f"Celdas interiores: {len(inside)} de {total}", left + 17, matrix_y + 46, 13, SAGE)
            self.text("X cambia la operación.", left + 17, matrix_y + 66, 13, SAGE)
        elif self.editor_layer == 8:
            zones = zone_layer(self.zone_window(park))
            kept = sum(polygon_area(clipped) for _, clipped, _ in zones)
            total = sum(polygon_area(original) for original, _, _ in zones)
            self.text("Sutherland–Hodgman y scan-line", left + 17, matrix_y + 14, 15, CREAM)
            self.text(f"Área conservada: {kept:.0f} de {total:.0f}", left + 17, matrix_y + 46, 13, SAGE)
            self.text(f"Píxeles rellenos: {sum(len(p) for _, _, p in zones)}", left + 17, matrix_y + 66, 13, SAGE)
        elif self.editor_layer == 9:
            report = BREP_MODELS[self.editor_brep][1].report()
            self.text(f"V − E + F = {report['V']} − {report['E']} + {report['F']} = {report['chi']}",
                      left + 17, matrix_y + 14, 15, CREAM)
            if report['valid']:
                status = f"Cerrado y orientado · género {report['genus']}"
            else:
                status = f"No válido · {report['open_edges']} aristas abiertas"
            self.text(status, left + 17, matrix_y + 46, 13, SAGE)
            self.text("X cambia el sólido.", left + 17, matrix_y + 66, 13, SAGE)
        elif self.editor_layer == 5:
            self.text("HSV define tono, saturación y valor.", left + 17, matrix_y + 15, 13, CREAM)
            self.text("Las muestras muestran su conversión a RGB.", left + 17, matrix_y + 38, 12, SAGE)
        elif self.editor_layer == 1:
            self.text("Algoritmos de dibujo", left + 17, matrix_y + 14, 15, CREAM)
            self.text("Compara las rectas y los círculos", left + 17, matrix_y + 46, 13, SAGE)
            self.text("generados sobre la misma cuadrícula.", left + 17, matrix_y + 66, 13, SAGE)
        else:
            profile_y = max(y + height + 12, bottom - 258)
            self._studio_profile(park, left + 14, profile_y, panel_width - 28, bottom - 12)

    def render_editor(self, park: ParkModel, clip_demo: bool = False) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self.rect(0, 0, self.width, self.height, INK)
        self._navigation("lab")
        left, top, right, bottom, _, _ = self._studio_frames()
        self.text("Laboratorio de algoritmos", left, 91, 28, CREAM)
        if self.height >= 590:
            guides = (
                "Arrastra los puntos del circuito o haz clic en el plano para ampliar su contorno.",
                "Compara los píxeles generados por cada algoritmo en la cuadrícula.",
                "Compara curvas paramétricas y fractales. Los puntos arena editan la B-spline.",
                "Cambia de operación para comparar la figura original con la transformada.",
                "Recorre matrices 4 × 4 y observa el cambio de forma en el cubo.",
                "Compara muestras HSV con sus canales RGB equivalentes.",
                "Observa cómo los 16 controles moldean una superficie bicúbica.",
                "Combina regiones con unión, intersección y diferencia.",
                "Recorta zonas contra la ventana y rellénalas por líneas de barrido. Clic para ampliar el contorno.",
                "Comprueba la topología de un sólido con la fórmula de Euler.",
            )
            self.text(guides[self.editor_layer], left, 127, 14, SAGE)
        self.rect(left, top, right - left, bottom - top, CARD)
        self.text("PLANO CARTESIANO", left + 15, top + 13, 12, SAGE)
        self.text("X / Z", right - 46, top + 13, 12, JADE)
        self._studio_grid()
        if self.editor_layer == 0:
            self._studio_park(park)
        elif self.editor_layer == 1:
            self._studio_raster()
        elif self.editor_layer == 2:
            self._studio_curves(park)
        elif self.editor_layer == 3:
            self._studio_matrices()
        elif self.editor_layer == 4:
            self._studio_matrices3d()
        elif self.editor_layer == 5:
            self._studio_color()
        elif self.editor_layer == 6:
            self._studio_surface()
        elif self.editor_layer == 7:
            self._studio_csg()
        elif self.editor_layer == 8:
            self._studio_zones(park)
        else:
            self._studio_brep()
        if clip_demo:
            self._studio_clip()
        self._studio_legend(left + 15, bottom - 20)
        self._studio_panel(park, clip_demo)
        self._overlay_end()
