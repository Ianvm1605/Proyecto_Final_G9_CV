"""Editor de la rueda panorámica: alzado rasterizado, parámetros y matrices jerárquicas."""

from __future__ import annotations

from math import cos, radians, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_LIGHTING, glClear, glDisable, glEnable

from park3d.geometry.raster import (
    bresenham_circle, bresenham_line, coverage_line, dda_line, midpoint_circle, scanline_fill,
)
from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE, BLUE_DARK, BORDER, NAVY, ON_DARK, ORANGE, ORANGE_DARK, OVERLAY, SURFACE_ALT, TEXT, TEXT_MUTED,
)
from park3d.rides.common import GONDOLA_COLORS
from park3d.rides.seats import (
    WHEEL_HUB_CLEARANCE, gondola_matrix, spoke_matrix, wheel_center, wheel_gondola_anchor, wheel_theta,
)

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

PIXEL_EXTENT = 4.8                 # el alzado muestra ±4.8 m alrededor del eje
RESOLUTIONS = (16, 24, 32, 48, 64)
CIRCLE_ALGORITHMS = (("Punto medio", midpoint_circle), ("Bresenham", bresenham_circle))
LINE_ALGORITHMS = (("Bresenham", bresenham_line), ("DDA", dda_line))
LEG_SPREAD = 1.82                  # pies de la estructura respecto del eje (m)
CIRCLE_THEORY = {
    "Punto medio": "Punto medio: en cada paso evalúa x² + y² − r² en el punto medio entre los dos "
                   "píxeles candidatos y se queda con el más cercano; refleja el resultado en 8 octantes.",
    "Bresenham": "Bresenham: el mismo criterio con aritmética solo entera (d += 4x + 6, o 4(x − y) + 10) "
                 "y la simetría de 8 octantes.",
}
LINE_THEORY = {
    "Bresenham": "Rayos con Bresenham: acumula un error entero y avanza un píxel por paso, sin multiplicar.",
    "DDA": "Rayos con DDA: suma incrementos reales Δx/n y Δy/n y redondea cada punto.",
}
AA_THEORY = "Antialiasing: cada píxel del rayo recibe una intensidad proporcional a cuánto lo cubre la recta."


def rasterize_wheel(radius, count, angle, size, circle_index, line_index, antialias):
    """Discretiza el alzado de la rueda en una cuadrícula de size × size píxeles.

    Coordenadas de píxel: x a la derecha, y hacia arriba, eje de la rueda en (c, c).
    """
    pixel = 2 * PIXEL_EXTENT / size
    c = size // 2
    hub = radius + WHEEL_HUB_CLEARANCE
    radius_px = radius / pixel
    _, circle = CIRCLE_ALGORITHMS[circle_index]
    _, line = LINE_ALGORITHMS[line_index]
    rim = circle((c, c), round(radius_px))

    spokes, anchors, gondolas = [], [], []
    for index in range(count):
        theta = radians(wheel_theta(angle, index, count))
        end = (c + round(radius_px * cos(theta)), c + round(radius_px * sin(theta)))
        if antialias:
            spokes.extend(coverage_line((c, c), end))
        else:
            spokes.extend((x, y, 1.0) for x, y in line((c, c), end))
        ax, ay = c + radius_px * cos(theta), c + radius_px * sin(theta)
        anchors.append((ax, ay))
        half, top, bottom = 0.27 / pixel, 0.12 / pixel, 0.66 / pixel
        cabin = [(ax - half, ay - top), (ax + half, ay - top), (ax + half, ay - bottom), (ax - half, ay - bottom)]
        gondolas.append(scanline_fill(cabin))

    ground = c - hub / pixel
    legs = []
    for side in (-1, 1):
        foot = (c + round(side * LEG_SPREAD / pixel), round(ground + 0.34 / pixel))
        legs.extend(line((c, c), foot))

    def visible(points):
        return [p for p in points if 0 <= p[0] < size and 0 <= p[1] < size]

    return {
        "rim": visible(rim), "spokes": visible(spokes), "legs": visible(legs),
        "gondolas": [visible(cells) for cells in gondolas], "anchors": anchors,
        "ground": ground, "center": c, "radius_px": radius_px, "pixel": pixel,
    }


def _format(value: float) -> str:
    return "0" if abs(value) < 0.005 else f"{value:.2f}"


class WheelEditorMixin(EditorPageMixin):
    """Página del editor de la rueda panorámica."""

    wheel_selected = 2
    wheel_circle = 0
    wheel_line = 0
    wheel_antialias = False
    wheel_resolution = 3

    def wheel_frames(self):
        return self.editor_frames(0.28, 0.38)

    def in_wheel_preview(self, position) -> bool:
        return self.inside(self.wheel_frames()[1], position)

    # ------------------------------------------------------------------ distribución
    def wheel_square(self):
        (x, y, w, h), *_ = self.wheel_frames()
        available_w, available_h = w - 32, h - 70 - 100
        side = max(40, min(available_w, available_h))
        return x + 16 + (available_w - side) / 2, y + 70 + (available_h - side) / 2, side

    def _wheel_raster(self, park: ParkModel):
        return rasterize_wheel(park.wheel_radius, park.wheel_gondolas, park.wheel_angle,
                               RESOLUTIONS[self.wheel_resolution], self.wheel_circle, self.wheel_line,
                               self.wheel_antialias)

    def _pixel_to_screen(self, point, size):
        left, top, side = self.wheel_square()
        cell = side / size
        return left + (point[0] + 0.5) * cell, top + (size - 1 - point[1] + 0.5) * cell

    def _wheel_layout(self):
        """Geometría compartida del panel de parámetros: filas y columnas."""
        _, _, (x, y, w, h), _ = self.wheel_frames()
        row_h = min(30, (h - 40) / 4)
        half = (w - 44) / 2
        return x, y, w, h, row_h, half, x + 28 + half

    def _wheel_controls(self, park: ParkModel):
        """(acción, rectángulo, etiqueta del botón) de cada control del panel de parámetros."""
        x, y, _, _, row_h, half, right = self._wheel_layout()
        for row, name in enumerate(("radius", "count", "speed", "res")):
            ry = y + 36 + row * row_h
            yield f"wheel_{name}-", (x + 140, ry, 24, row_h - 6), "−"
            yield f"wheel_{name}+", (x + 166, ry, 24, row_h - 6), "+"
        options = (
            ("wheel_circle", CIRCLE_ALGORITHMS[self.wheel_circle][0]),
            ("wheel_line", LINE_ALGORITHMS[self.wheel_line][0]),
            ("wheel_aa", "Activado" if self.wheel_antialias else "Desactivado"),
        )
        for row, (action, label) in enumerate(options):
            yield action, (right + half - 100, y + 36 + row * row_h, 100, row_h - 6), label
        ry = y + 36 + 3 * row_h
        yield "wheel_prev", (right + half - 52, ry, 24, row_h - 6), "‹"
        yield "wheel_next", (right + half - 26, ry, 24, row_h - 6), "›"

    def _wheel_buttons(self):
        (x, y, w, _), *_ = self.wheel_frames()
        yield "wheel_test", "Probar cabina", "C", (x + w - 12 - 156, y + 9, 156, 28)
        yield "wheel_reset", "Restaurar", "R", (x + w - 12 - 156 - 8 - 118, y + 9, 118, 28)

    def wheel_action_at(self, park: ParkModel, position) -> str | None:
        for action, _, _, bounds in self._wheel_buttons():
            if self.inside(bounds, position):
                return action
        for action, bounds, _ in self._wheel_controls(park):
            if self.inside(bounds, position):
                return action
        return None

    def wheel_gondola_at(self, park: ParkModel, position) -> int | None:
        raster = self._wheel_raster(park)
        size = RESOLUTIONS[self.wheel_resolution]
        _, _, side = self.wheel_square()
        reach = (0.5 / raster["pixel"]) * side / size + 8
        best, best_distance = None, reach ** 2
        for index, (ax, ay) in enumerate(raster["anchors"]):
            sx, sy = self._pixel_to_screen((ax, ay - 0.35 / raster["pixel"]), size)
            distance = (position[0] - sx) ** 2 + (position[1] - sy) ** 2
            if distance < best_distance:
                best, best_distance = index, distance
        return best

    # ------------------------------------------------------------------ alzado en píxeles
    def _wheel_board(self, park: ParkModel) -> None:
        board, *_ = self.wheel_frames()
        x, y, w, h = board
        self._panel(board, "Alzado en píxeles")
        for action, label, key, bounds in self._wheel_buttons():
            self.button(bounds, label, key, style="primary" if action == "wheel_test" else "secondary")
        size = RESOLUTIONS[self.wheel_resolution]
        raster = self._wheel_raster(park)
        left, top, side = self.wheel_square()
        cell = side / size
        circle_name = CIRCLE_ALGORITHMS[self.wheel_circle][0]
        line_name = LINE_ALGORITHMS[self.wheel_line][0] + (" + antialiasing" if self.wheel_antialias else "")
        gondola_pixels = sum(len(cells) for cells in raster["gondolas"])
        summary = (f"Aro: {circle_name} · {len(raster['rim'])} px     Rayos: {line_name} · {len(raster['spokes'])} px"
                   f"     Cabinas: scan-line · {gondola_pixels} px")
        self.text(summary, x + 18, y + 44, 12, TEXT_MUTED)

        self.rect(left, top, side, side, SURFACE_ALT)
        ground_row = raster["ground"]
        if ground_row > 0:
            ground_top = top + (size - ground_row) * cell
            self.rect(left, min(top + side, ground_top), side, max(0, top + side - ground_top), (0.88, 0.93, 0.86, 1))
        if cell >= 7:
            for i in range(size + 1):
                self.rect(left + i * cell, top, 1, side, (0.88, 0.91, 0.95, 1))
                self.rect(left, top + i * cell, side, 1, (0.88, 0.91, 0.95, 1))

        def paint(px, py, color):
            self.rect(left + px * cell + 0.5, top + (size - 1 - py) * cell + 0.5, cell - 1, cell - 1, color)

        for px, py in raster["legs"]:
            paint(px, py, (0.62, 0.68, 0.75, 1))
        for px, py, coverage in raster["spokes"]:
            paint(px, py, (0.36, 0.45, 0.57, coverage))
        for px, py in raster["rim"]:
            paint(px, py, BLUE)
        for index, cells in enumerate(raster["gondolas"]):
            color = GONDOLA_COLORS[index % len(GONDOLA_COLORS)]
            light = tuple(min(1.0, 0.12 + channel * 1.15) for channel in color)
            for px, py in cells:
                paint(px, py, (*light, 1))

        # Geometría ideal encima de los píxeles: lo que el algoritmo intenta aproximar.
        center = self._pixel_to_screen((raster["center"], raster["center"]), size)
        radius = raster["radius_px"] * cell
        ring = [(center[0] + radius * cos(tau * i / 90), center[1] - radius * sin(tau * i / 90)) for i in range(90)]
        self.line2(ring, (*ORANGE[:3], 0.9), 1.4, closed=True)
        for ax, ay in raster["anchors"]:
            self.line2([center, self._pixel_to_screen((ax, ay), size)], (*ORANGE[:3], 0.75), 1.1)

        selected = self.wheel_selected % park.wheel_gondolas
        ax, ay = raster["anchors"][selected]
        sx, sy = self._pixel_to_screen((ax, ay - 0.39 / raster["pixel"]), size)
        half = 0.42 / raster["pixel"] * cell
        self.rounded_outline(sx - half, sy - half, 2 * half, 2 * half, 3, ORANGE_DARK, 2.0)
        label = f"Cabina {selected + 1:02}"
        self.rounded_rect(sx + half + 6, sy - 11, self._font(12).size(label)[0] + 16, 22, 11, OVERLAY)
        self.text(label, sx + half + 14, sy - 9, 12, ON_DARK)

        theory = [CIRCLE_THEORY[circle_name], LINE_THEORY[LINE_ALGORITHMS[self.wheel_line][0]]]
        if self.wheel_antialias:
            theory[1] = AA_THEORY
        line_y = top + side + 10
        for sentence in theory:
            line_y = self.text_wrapped(sentence, x + 18, line_y, w - 36, 12, TEXT, 16, 2) + 2
        self.text("Clic en una cabina (o Tab) para ver su matriz   ·   línea naranja: la geometría ideal",
                  x + 18, y + h - 24, 12, TEXT_MUTED)

    # ------------------------------------------------------------------ parámetros
    def _wheel_parameters(self, park: ParkModel) -> None:
        _, _, rect, _ = self.wheel_frames()
        self._panel(rect, "Parámetros")
        x, y, _, h, row_h, half, right = self._wheel_layout()
        size = RESOLUTIONS[self.wheel_resolution]
        values = (
            ("Radio", f"{park.wheel_radius:.2f} m"),
            ("Cabinas", f"{park.wheel_gondolas}"),
            ("Velocidad", f"{park.wheel_speed:.0f} °/s"),
            ("Píxeles", f"{size} × {size}"),
        )
        selected = self.wheel_selected % park.wheel_gondolas
        for row, (label, value) in enumerate(values):
            ry = y + 36 + row * row_h + (row_h - 6 - 17) / 2
            self.text(label, x + 18, ry, 12, TEXT_MUTED)
            self.text(value, x + 86, ry, 12, TEXT, role="strong")
        for row, label in enumerate(("Aro", "Rayos", "Antialiasing", "Cabina")):
            ry = y + 36 + row * row_h + (row_h - 6 - 17) / 2
            self.text(label, right, ry, 12, TEXT_MUTED)
        ry = y + 36 + 3 * row_h + (row_h - 6 - 17) / 2
        self.text(f"{selected + 1:02} / {park.wheel_gondolas}", right + 62, ry, 12, TEXT, role="strong")
        self.rect(x + 22 + half, y + 36, 1, h - 48, BORDER)
        for _, bounds, label in self._wheel_controls(park):
            self.button(bounds, label, size=12 if len(label) > 2 else 15)

    # ------------------------------------------------------------------ matrices
    def _matrix(self, matrix, x, y, title, caption, width) -> None:
        self.text(title, x, y, 13, BLUE_DARK, role="strong")
        self.text(caption, x, y + 18, 11, TEXT_MUTED)
        column = (width - 16) / 4
        self.rect(x, y + 38, 1.5, 4 * 15 + 4, NAVY)
        self.rect(x + width - 6, y + 38, 1.5, 4 * 15 + 4, NAVY)
        for row, values in enumerate(matrix):
            for col, value in enumerate(values):
                label = _format(value)
                cx = x + 8 + col * column + column - 8 - self._font(12).size(label)[0]
                highlight = col == 3 and row < 3
                self.text(label, cx, y + 40 + row * 15, 12, ORANGE_DARK if highlight else TEXT,
                          role="strong" if highlight else None)

    def _wheel_matrices(self, park: ParkModel) -> None:
        *_, rect = self.wheel_frames()
        x, y, w, h = rect
        selected = self.wheel_selected % park.wheel_gondolas
        theta = wheel_theta(park.wheel_angle, selected, park.wheel_gondolas) % 360
        self._panel(rect, f"Matrices de la cabina {selected + 1:02}   ·   θ = {theta:.0f}°")
        width = min(200, (w - 48) / 2)
        spoke = spoke_matrix(park.wheel_angle, selected, park.wheel_radius, park.wheel_gondolas, park.wheel_base)
        cabin = gondola_matrix(park.wheel_angle, selected, park.wheel_radius, park.wheel_gondolas, park.wheel_base)
        self._matrix(spoke, x + 18, y + 36, "Rayo: gira", "T(c) · Rz(θ)", width)
        self._matrix(cabin, x + 34 + width, y + 36, "Cabina: no gira", "T(c) · Rz(θ) · T(r, 0, d) · Rz(−θ)", width)
        explanation = ("La cabina hereda la posición del extremo del rayo, pero Rz(−θ) anula el giro: su bloque "
                       "3 × 3 es la identidad y por eso cuelga vertical. En naranja, la posición del ancla.")
        lines = int((y + h - 8 - (y + 148)) // 16)
        if lines >= 1:
            self.text_wrapped(explanation, x + 18, y + 148, w - 36, 12, TEXT_MUTED, 16, lines)

    # ------------------------------------------------------------------ página
    def render_wheel_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("wheel", "Rueda panorámica",
                          "Cambia el tamaño y las cabinas: el alzado se rasteriza píxel a píxel y la vista 3D lo sigue.")
        self._wheel_board(park)
        self._wheel_parameters(park)
        self._wheel_matrices(park)
        self._overlay_end()
        selected = self.wheel_selected % park.wheel_gondolas
        anchor = wheel_gondola_anchor(park.wheel_angle, selected, park.wheel_radius, park.wheel_gondolas, park.wheel_base)

        def rides():
            self.draw_coaster(park)
            self.draw_wheel(park)
            self.draw_carousel(park)
            glDisable(GL_LIGHTING)
            self._ride_sphere(anchor[0], anchor[1] + 0.22, anchor[2] + 0.1, (0.13, 0.13, 0.13), ORANGE[:3])
            glEnable(GL_LIGHTING)

        cx, cy, cz = wheel_center(park.wheel_radius, park.wheel_base)
        self._preview_scene(park, (cx, cy * 0.8, cz), self.wheel_preview_camera, rides, self.wheel_frames())
        self._overlay_begin()
        self._preview_frame(f"Cabina {selected + 1:02}   ·   ancla = ({anchor[0]:.2f}, {anchor[1]:.2f}, {anchor[2]:.2f}) m",
                            self.wheel_frames())
        self._overlay_end()

