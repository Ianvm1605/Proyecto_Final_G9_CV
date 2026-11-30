"""Editor del carrusel: perfil Bézier del techo, De Casteljau, revolución y color HSV."""

from __future__ import annotations

from math import cos, pi
from typing import TYPE_CHECKING

from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_QUAD_STRIP, glBegin, glClear, glColor4f, glEnd, glVertex2f

from park3d.geometry.color_models import hsv_to_rgb
from park3d.geometry.curves import de_casteljau
from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE, BORDER, CORAL, NAVY, ON_DARK, ORANGE, ORANGE_DARK, OVERLAY, SURFACE_ALT, TEXT, TEXT_FAINT,
    TEXT_MUTED,
)
from park3d.rides.carousel import PROFILE_STEPS, SECTOR_STEPS, canopy_height_at, canopy_samples
from park3d.rides.common import CANOPY
from park3d.rides.seats import CANOPY_VALANCE, CAROUSEL_CENTER, CAROUSEL_RING

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

VIEW_X, VIEW_Y = (-3.0, 3.0), (-0.15, 4.55)    # el alzado muestra x ∈ [−3, 3] m e y ∈ [−0.15, 4.55] m
LEVEL_COLORS = ((0.55, 0.63, 0.74, 0.7), BLUE, ORANGE_DARK)


def _rgb255(color) -> str:
    return ", ".join(str(round(channel * 255)) for channel in hsv_to_rgb(color))


class CarouselEditorMixin(EditorPageMixin):
    """Página del editor del carrusel."""

    carousel_selected: int | None = None
    carousel_t = 0.5

    def carousel_frames(self):
        return self.editor_frames(0.28, 0.40)

    def in_carousel_preview(self, position) -> bool:
        return self.inside(self.carousel_frames()[1], position)

    # ------------------------------------------------------------------ alzado
    def _carousel_view(self):
        (x, y, w, h), *_ = self.carousel_frames()
        left, top = x + 20, y + 62
        width, height = w - 40, h - 62 - 74
        scale = min(width / (VIEW_X[1] - VIEW_X[0]), height / (VIEW_Y[1] - VIEW_Y[0]))
        origin_x = left + (width - scale * (VIEW_X[1] - VIEW_X[0])) / 2 - VIEW_X[0] * scale
        origin_y = top + (height + scale * (VIEW_Y[1] - VIEW_Y[0])) / 2 + VIEW_Y[0] * scale
        return origin_x, origin_y, scale

    def carousel_to_screen(self, point):
        origin_x, origin_y, scale = self._carousel_view()
        return origin_x + point[0] * scale, origin_y - point[1] * scale

    def carousel_to_world(self, position):
        origin_x, origin_y, scale = self._carousel_view()
        return (position[0] - origin_x) / scale, (origin_y - position[1]) / scale

    def carousel_point_at(self, park: ParkModel, position) -> int | None:
        best, best_distance = None, 12 ** 2
        for index, point in enumerate(park.canopy_profile):
            sx, sy = self.carousel_to_screen(point)
            distance = (position[0] - sx) ** 2 + (position[1] - sy) ** 2
            if distance < best_distance:
                best, best_distance = index, distance
        return best

    def in_carousel_board(self, position) -> bool:
        return self.inside(self.carousel_frames()[0], position)

    def _carousel_buttons(self):
        (x, y, w, _), *_ = self.carousel_frames()
        yield "car_test", "Probar caballo", "C", (x + w - 12 - 156, y + 9, 156, 28)
        yield "car_reset", "Restaurar", "R", (x + w - 12 - 156 - 8 - 118, y + 9, 118, 28)

    def _box(self, x0, y0, x1, y1, color) -> None:
        (sx0, sy0), (sx1, sy1) = self.carousel_to_screen((x0, y1)), self.carousel_to_screen((x1, y0))
        self.rect(sx0, sy0, sx1 - sx0, sy1 - sy0, color)

    def _carousel_structure(self, park: ParkModel) -> None:
        profile = park.canopy_profile
        apex = profile[0][1]
        self._box(VIEW_X[0], VIEW_Y[0], VIEW_X[1], 0, (0.86, 0.92, 0.84, 1))
        self._box(-2.29, 0, 2.29, 0.17, (0.51, 0.45, 0.36, 1))
        self._box(-2.07, 0.17, 2.07, 0.37, (*CANOPY, 1))
        self._box(-0.16, 0.37, 0.16, apex - 0.06, (0.85, 0.66, 0.32, 1))
        pole_top = canopy_height_at(profile, CAROUSEL_RING)
        for side in (-1, 1):
            x = side * CAROUSEL_RING
            self._box(x - 0.03, 0.37, x + 0.03, pole_top, (0.85, 0.66, 0.32, 1))
            cx, cy = self.carousel_to_screen((x, 1.19))
            _, _, scale = self._carousel_view()
            self._disc((cx, cy), 0.17 * scale, (0.76, 0.54, 0.38, 1))
            self._disc((cx + side * 0.22 * scale, cy - 0.12 * scale), 0.09 * scale, (0.76, 0.54, 0.38, 1))

    def _carousel_canopy_side(self, park: ParkModel) -> None:
        """Silueta del techo vista de lado: cada franja es un gajo de la revolución."""
        samples = [point for point, _ in canopy_samples(park.canopy_profile, 40)]
        rim_r, rim_y = samples[-1]
        bottom = rim_y - CANOPY_VALANCE

        def top_at(x):
            r = abs(x)
            for (r0, y0), (r1, y1) in zip(samples, samples[1:]):
                if min(r0, r1) <= r <= max(r0, r1) and abs(r1 - r0) > 1e-9:
                    return y0 + (r - r0) / (r1 - r0) * (y1 - y0)
            return rim_y

        sectors = park.carousel_sectors
        paints = [hsv_to_rgb(color) for color in park.canopy_colors]
        # Las aristas de los gajos, vistas de frente, caen en x = R·cos(ángulo).
        edges = sorted({rim_r * cos(k * 2 * pi / sectors) for k in range(sectors + 1)
                        if 0 <= k * 2 * pi / sectors <= pi + 1e-9})
        for band, (x0, x1) in enumerate(zip(edges, edges[1:])):
            color = paints[band % 2]
            glColor4f(*color, 1.0)
            glBegin(GL_QUAD_STRIP)
            for i in range(9):
                x = x0 + (x1 - x0) * i / 8
                sx, top = self.carousel_to_screen((x, top_at(x)))
                _, low = self.carousel_to_screen((x, bottom))
                glVertex2f(sx, top)
                glVertex2f(sx, low)
            glEnd()
        outline = [self.carousel_to_screen((-r, y)) for r, y in reversed(samples)] + \
                  [self.carousel_to_screen(point) for point in samples]
        self.line2(outline, NAVY, 1.4)

    def _carousel_construction(self, park: ParkModel) -> None:
        profile = park.canopy_profile
        axis_x, _ = self.carousel_to_screen((0, 0))
        _, axis_top = self.carousel_to_screen((0, VIEW_Y[1]))
        _, axis_bottom = self.carousel_to_screen((0, 0))
        for y in range(int(axis_top), int(axis_bottom), 10):
            self.rect(axis_x - 0.5, y, 1, 5, (*NAVY[:3], 0.45))
        self.text("eje de revolución", axis_x + 6, axis_top + 2, 11, TEXT_FAINT)

        levels = de_casteljau(profile, self.carousel_t)
        for depth, level in enumerate(levels[:-1]):
            screen = [self.carousel_to_screen(point) for point in level]
            self.line2(screen, LEVEL_COLORS[min(depth, 2)], 1.4 if depth else 1.2)
            if depth:
                for point in screen:
                    self._disc(point, 3.5, LEVEL_COLORS[min(depth, 2)])
        curve = [self.carousel_to_screen(point) for point, _ in canopy_samples(profile, 40)]
        self.line2(curve, CORAL, 2.6)
        final = self.carousel_to_screen(levels[-1][0])
        self._disc(final, 7, SURFACE_ALT)
        self._disc(final, 5, CORAL)
        label = f"C({self.carousel_t:.2f})"
        width = self._font(12).size(label)[0] + 16
        self.rounded_rect(final[0] - 10 - width, final[1] + 6, width, 22, 11, OVERLAY)
        self.text(label, final[0] - 2 - width, final[1] + 8, 12, ON_DARK)

        for index, point in enumerate(profile):
            sx, sy = self.carousel_to_screen(point)
            selected = index == self.carousel_selected
            size = 13 if selected else 10
            self.rounded_rect(sx - size / 2 - 2, sy - size / 2 - 2, size + 4, size + 4, 3, NAVY)
            self.rounded_rect(sx - size / 2, sy - size / 2, size, size, 2, ORANGE if selected else SURFACE_ALT)
            self.text(f"P{index}", sx + 10, sy - 24, 12, ORANGE_DARK if selected else NAVY, role="strong")

    def _carousel_board(self, park: ParkModel) -> None:
        board, *_ = self.carousel_frames()
        x, y, w, h = board
        self._panel(board, "Alzado y perfil del techo")
        for action, label, key, bounds in self._carousel_buttons():
            self.button(bounds, label, key, style="primary" if action == "car_test" else "secondary")
        legend_x = x + 16
        for color, label in ((CORAL, "Perfil Bézier C(v)"), (NAVY, "Puntos de control"),
                             (LEVEL_COLORS[1], "De Casteljau: 1.er nivel"), (LEVEL_COLORS[2], "2.º nivel")):
            self.rounded_rect(legend_x, y + 48, 9, 9, 2, color)
            self.text(label, legend_x + 14, y + 43, 11, TEXT_MUTED)
            legend_x += self._font(11).size(label)[0] + 30
        self._carousel_structure(park)
        self._carousel_canopy_side(park)
        self._carousel_construction(park)
        hint = ("Arrastra P0 – P3 para dar forma al techo   ·   rueda del mouse o [ ] mueve t   ·   "
                "la vista 3D gira el perfil 360°")
        self.text_wrapped(hint, x + 18, y + h - 44, w - 36, 12, TEXT_MUTED, 16, 2)

    # ------------------------------------------------------------------ parámetros
    def _carousel_layout(self):
        _, _, (x, y, w, h), _ = self.carousel_frames()
        row_h = min(30, (h - 40) / 4)
        half = (w - 44) / 2
        return x, y, w, h, row_h, half, x + 28 + half

    def _carousel_controls(self):
        x, y, _, _, row_h, half, right = self._carousel_layout()
        for row, name in enumerate(("horses", "speed", "sectors", "t")):
            ry = y + 36 + row * row_h
            yield f"car_{name}-", (x + 140, ry, 24, row_h - 6), "−"
            yield f"car_{name}+", (x + 166, ry, 24, row_h - 6), "+"
        for row, name in enumerate(("hueA", "hueB")):
            ry = y + 36 + row * row_h
            yield f"car_{name}-", (right + half - 50, ry, 24, row_h - 6), "−"
            yield f"car_{name}+", (right + half - 24, ry, 24, row_h - 6), "+"

    def carousel_action_at(self, position) -> str | None:
        for action, _, _, bounds in self._carousel_buttons():
            if self.inside(bounds, position):
                return action
        for action, bounds, _ in self._carousel_controls():
            if self.inside(bounds, position):
                return action
        return None

    def _carousel_parameters(self, park: ParkModel) -> None:
        _, _, rect, _ = self.carousel_frames()
        self._panel(rect, "Parámetros")
        x, y, _, h, row_h, half, right = self._carousel_layout()
        values = (
            ("Caballos", f"{park.carousel_horses}"),
            ("Velocidad", f"{park.carousel_speed:.0f} °/s"),
            ("Gajos", f"{park.carousel_sectors}"),
            ("Parámetro t", f"{self.carousel_t:.2f}"),
        )
        for row, (label, value) in enumerate(values):
            ry = y + 36 + row * row_h + (row_h - 6 - 17) / 2
            self.text(label, x + 18, ry, 12, TEXT_MUTED)
            self.text(value, x + 94, ry, 12, TEXT, role="strong")
        for row, (label, color) in enumerate(zip(("Lona A", "Lona B"), park.canopy_colors)):
            ry = y + 36 + row * row_h
            self.text(label, right, ry + (row_h - 6 - 17) / 2, 12, TEXT_MUTED)
            self.rect(right + 54, ry + 2, 22, row_h - 10, (*hsv_to_rgb(color), 1))
            self.rounded_outline(right + 54, ry + 2, 22, row_h - 10, 4, BORDER)
            self.text(f"H {color[0]:.0f}°", right + 84, ry + (row_h - 6 - 17) / 2, 12, TEXT, role="strong")
        ry = y + 36 + 2 * row_h
        self.text_wrapped("El tono (H) cambia; la saturación y el valor se conservan.",
                          right, ry + 2, half - 6, 11, TEXT_FAINT, 14, 2)
        self.rect(x + 22 + half, y + 36, 1, h - 48, BORDER)
        for _, bounds, label in self._carousel_controls():
            self.button(bounds, label, size=15)

    # ------------------------------------------------------------------ teoría
    def _carousel_theory(self, park: ParkModel) -> None:
        a, b = park.canopy_colors
        items = (
            ("Curva", "El perfil es una Bézier cúbica. De Casteljau interpola linealmente entre puntos "
                      "consecutivos con t y repite (4 → 3 → 2 → 1) hasta obtener C(t)."),
            ("Superficie", f"Revolución: S(u, v) = Ry(360°·u) · C(v). {park.carousel_sectors} gajos × "
                           f"{SECTOR_STEPS} pasos en u × {PROFILE_STEPS} muestras en v; las normales salen de C'(v)."),
            ("Color", f"HSV → RGB.  A: HSV({a[0]:.0f}°, {a[1]:.2f}, {a[2]:.2f}) = RGB({_rgb255(a)}).  "
                      f"B: HSV({b[0]:.0f}°, {b[1]:.2f}, {b[2]:.2f}) = RGB({_rgb255(b)})."),
        )
        self._theory_panel(self.carousel_frames()[3], items)

    # ------------------------------------------------------------------ página
    def render_carousel_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("carousel", "Carrusel",
                          "Dibuja el perfil del techo: la curva se gira 360° para formar la lona en 3D.")
        self._carousel_board(park)
        self._carousel_parameters(park)
        self._carousel_theory(park)
        self._overlay_end()

        def rides():
            self.draw_coaster(park)
            self.draw_wheel(park)
            self.draw_carousel(park)

        x, _, z = CAROUSEL_CENTER
        self._preview_scene(park, (x, 1.7, z), self.carousel_preview_camera, rides, self.carousel_frames())
        self._overlay_begin()
        apex = park.canopy_profile[0][1]
        self._preview_frame(f"{park.carousel_horses} caballos   ·   {park.carousel_sectors} gajos   ·   "
                            f"punta del techo a {apex:.2f} m", self.carousel_frames())
        self._overlay_end()
