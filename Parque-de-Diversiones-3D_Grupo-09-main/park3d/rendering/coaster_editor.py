"""Editor de la montaña rusa: planta editable, perfil de energía y vista previa 3D."""

from __future__ import annotations

from math import ceil, cos, hypot, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, glClear

from park3d.geometry.color_models import hsv_to_rgb
from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE, BLUE_DARK, BORDER, CORAL, NAVY, ON_DARK, ORANGE, ORANGE_DARK, ORANGE_SOFT, OVERLAY, RED, SURFACE,
    SURFACE_ALT, TEXT, TEXT_FAINT, TEXT_MUTED,
)
from park3d.rides.seats import CAROUSEL_CENTER, WHEEL_CENTER
from park3d.scene.park import MAX_CONTROL_HEIGHT, MIN_CONTROL_HEIGHT

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

BOARD_EXTENT = 20.0          # la planta muestra X y Z en [−20, 20] m
GRID_MINOR = (0.905, 0.930, 0.957, 1)
GRID_MAJOR = (0.812, 0.851, 0.898, 1)
# Hitos del parque que sirven de referencia al trazar el circuito.
LANDMARKS = (
    ("Rueda", (WHEEL_CENTER[0], WHEEL_CENTER[2]), 2.8),
    ("Carrusel", (CAROUSEL_CENTER[0], CAROUSEL_CENTER[2]), 1.9),
    ("Entrada", (0.0, 13.0), 0.8),
)
THEORY = (
    ("Curva", "B-spline cúbica cerrada: cada tramo depende solo de 4 puntos de control "
              "(control local) y la curvatura no salta (continuidad C²)."),
    ("Energía", "La cadena sube el tren a la cima. Después, v² = v0² + 2g(h0 − h) − 2μg·s: "
                "lo que pierde en altura lo gana en velocidad, menos el rozamiento."),
    ("Color", "El riel se pinta con un tono HSV según su altura: 220° (azul) abajo, 0° (rojo) arriba."),
)


def height_color(height: float) -> tuple[float, float, float]:
    """Modelo HSV: el tono codifica la altura y se convierte a RGB para OpenGL."""
    t = max(0.0, min(1.0, (height - MIN_CONTROL_HEIGHT) / (MAX_CONTROL_HEIGHT - MIN_CONTROL_HEIGHT)))
    return hsv_to_rgb((220.0 * (1.0 - t), 0.78, 0.90))


class CoasterEditorMixin(EditorPageMixin):
    """Página del editor de la montaña rusa."""

    coaster_selected: int | None = None
    coaster_draft = False
    coaster_preview_camera = {"yaw": 0.65, "pitch": 0.52, "distance": 44.0}

    # ------------------------------------------------------------------ distribución
    def coaster_square(self):
        (x, y, w, h), *_ = self.editor_frames()
        available_w, available_h = w - 92, h - 62 - 58
        side = max(40, min(available_w, available_h))
        return x + 46 + (available_w - side) / 2, y + 62 + (available_h - side) / 2, side

    def coaster_to_screen(self, point):
        left, top, side = self.coaster_square()
        x, z = point
        return (left + (x + BOARD_EXTENT) / (2 * BOARD_EXTENT) * side,
                top + side - (z + BOARD_EXTENT) / (2 * BOARD_EXTENT) * side)

    def coaster_to_world(self, position):
        left, top, side = self.coaster_square()
        x, y = position
        return ((x - left) / side * 2 * BOARD_EXTENT - BOARD_EXTENT,
                (top + side - y) / side * 2 * BOARD_EXTENT - BOARD_EXTENT)

    def coaster_meters_per_pixel(self) -> float:
        return 2 * BOARD_EXTENT / self.coaster_square()[2]

    def in_coaster_board(self, position) -> bool:
        left, top, side = self.coaster_square()
        return left <= position[0] <= left + side and top <= position[1] <= top + side

    def in_coaster_preview(self, position) -> bool:
        return self.in_editor_preview(position)

    def _coaster_buttons(self):
        (x, y, w, _), *_ = self.editor_frames()
        yield "test", "Probar recorrido", "C", (x + w - 12 - 172, y + 9, 172, 28)
        yield "reset_track", "Restaurar", "R", (x + w - 12 - 172 - 8 - 118, y + 9, 118, 28)

    def coaster_action_at(self, position) -> str | None:
        px, py = position
        for action, _, _, (x, y, w, h) in self._coaster_buttons():
            if x <= px < x + w and y <= py < y + h:
                return action
        return None

    def coaster_point_at(self, park: ParkModel, position) -> int | None:
        best, best_distance = None, 11 ** 2
        for index, point in enumerate(park.control_points):
            x, y = self.coaster_to_screen(point)
            distance = (position[0] - x) ** 2 + (position[1] - y) ** 2
            if distance < best_distance:
                best, best_distance = index, distance
        return best

    def coaster_near_track(self, park: ParkModel, position) -> bool:
        """El clic cae sobre el riel (o sobre el polígono de control)."""
        world = self.coaster_to_world(position)
        tolerance = 10 * self.coaster_meters_per_pixel()
        if min(hypot(world[0] - x, world[1] - z) for x, z in park.track_2d) <= tolerance:
            return True
        return park.nearest_control_edge(world)[1] <= tolerance * 0.6

    # ------------------------------------------------------------------ planta
    def _coaster_grid(self) -> None:
        left, top, side = self.coaster_square()
        self.rect(left, top, side, side, SURFACE_ALT)
        for value in range(-20, 21, 2):
            major = value % 10 == 0
            color = GRID_MAJOR if major else GRID_MINOR
            x, _ = self.coaster_to_screen((value, 0))
            _, y = self.coaster_to_screen((0, value))
            self.line2([(x, top), (x, top + side)], color)
            self.line2([(left, y), (left + side, y)], color)
            if major:
                label = f"{value}"
                self.text(label, x - self._font(11).size(label)[0] / 2, top + side + 4, 11, TEXT_FAINT)
                self.text(label, left - self._font(11).size(label)[0] - 6, y - 8, 11, TEXT_FAINT)
        self.text("X (m)", left + side - 34, top + side + 18, 11, TEXT_MUTED)
        self.text("Z (m)", left - 40, top - 20, 11, TEXT_MUTED)

    def _coaster_landmarks(self, park: ParkModel) -> None:
        scale = 1 / self.coaster_meters_per_pixel()
        landmarks = (("Rueda", park.wheel_base, 2.8), ("Carrusel", park.layout.carousel, 1.9), LANDMARKS[2])
        for name, center, radius in landmarks:
            x, y = self.coaster_to_screen(center)
            ring = [(x + radius * scale * cos(tau * i / 36), y + radius * scale * sin(tau * i / 36)) for i in range(36)]
            self.line2(ring, (0.55, 0.63, 0.72, 0.8), 1.2, closed=True)
            self.text(name, x - self._font(11).size(name)[0] / 2, y - 7, 11, TEXT_FAINT)

    def _coaster_plan(self, park: ParkModel) -> None:
        self._coaster_landmarks(park)
        screen = [self.coaster_to_screen(point) for point in park.control_points]
        self.line2(screen, (0.55, 0.63, 0.74, 0.55), 1, closed=True)

        points = [self.coaster_to_screen((x, z)) for x, _, z in park.track_3d]
        colors = [height_color(y) for _, y, _ in park.track_3d]
        self._color_strip(points, [(1.0, 1.0, 1.0)] * len(points), 8)
        self._color_strip(points, colors, 3.6)

        # Cadena de subida: travesaños dorados perpendiculares al riel.
        samples = len(park.track_3d) - 1
        start, end = park.lift_range
        index = start
        while index != end:
            if (index - start) % samples % 5 == 0:
                (x0, y0), (x1, y1) = points[index], points[index + 1]
                length = hypot(x1 - x0, y1 - y0) or 1
                nx, ny = -(y1 - y0) / length * 6, (x1 - x0) / length * 6
                self.line2([(x0 - nx, y0 - ny), (x0 + nx, y0 + ny)], ORANGE_DARK, 1.8)
            index = (index + 1) % samples

        sx, sy = points[park.station_index]
        self.rounded_rect(sx - 7, sy - 7, 14, 14, 3, NAVY)
        self.rounded_rect(sx - 5, sy - 5, 10, 10, 2, BLUE)
        self.text("Andén", sx + 10, sy - 9, 12, BLUE_DARK, role="strong")

        for index in park.stall_indices:
            x, y = points[index]
            self._disc((x, y), 9, RED)
            self.text("!", x - 2, y - 10, 14, ON_DARK, role="strong")

        for index, (x, y) in enumerate(screen):
            selected = index == self.coaster_selected
            size = 13 if selected else 9
            self.rounded_rect(x - size / 2 - 2, y - size / 2 - 2, size + 4, size + 4, 3, NAVY)
            fill = ORANGE if selected else (*height_color(park.track_heights[index]), 1)
            self.rounded_rect(x - size / 2, y - size / 2, size, size, 2, fill)
            if selected:
                label = f"P{index + 1:02} · {park.track_heights[index]:.2f} m"
                width = self._font(12).size(label)[0] + 16
                self.rounded_rect(x + 10, y - 30, width, 22, 11, OVERLAY)
                self.text(label, x + 18, y - 28, 12, ON_DARK)

        tx, _, tz = park.track_position(park.ride_progress)
        self._disc(self.coaster_to_screen((tx, tz)), 7, NAVY)
        self._disc(self.coaster_to_screen((tx, tz)), 4, SURFACE)

    def _coaster_height_legend(self) -> None:
        left, top, side = self.coaster_square()
        x, bar_top, bar_h = left + side + 18, top + 22, side - 44
        self.text("Altura", x - 6, top, 11, TEXT_MUTED)
        steps = 24
        for i in range(steps):
            height = MAX_CONTROL_HEIGHT - (MAX_CONTROL_HEIGHT - MIN_CONTROL_HEIGHT) * i / steps
            self.rect(x, bar_top + bar_h * i / steps, 10, bar_h / steps + 1, (*height_color(height), 1))
        self.text(f"{MAX_CONTROL_HEIGHT:.0f} m", x + 14, bar_top - 6, 11, TEXT_MUTED)
        self.text(f"{MIN_CONTROL_HEIGHT:.1f} m", x + 14, bar_top + bar_h - 8, 11, TEXT_MUTED)

    def _coaster_board(self, park: ParkModel) -> None:
        board, *_ = self.editor_frames()
        x, y, w, h = board
        self._panel(board, "Planta del circuito")
        for action, label, key, bounds in self._coaster_buttons():
            self.button(bounds, label, key, style="primary" if action == "test" else "secondary")
        self._coaster_grid()
        self._coaster_plan(park)
        self._coaster_height_legend()
        if park.stall_indices:
            left, top, _ = self.coaster_square()
            message = "Sin energía para una subida: ruedas impulsoras en los puntos rojos"
            self.rounded_rect(left + 8, top + 8, self._font(12, "strong").size(message)[0] + 24, 26, 13,
                              (0.992, 0.925, 0.925, 0.97))
            self.rounded_outline(left + 8, top + 8, self._font(12, "strong").size(message)[0] + 24, 26, 13, RED)
            self.text(message, left + 20, top + 12, 12, RED, role="strong")
        if self.coaster_selected is None:
            hint = "Arrastra un punto   ·   clic sobre el riel agrega uno   ·   clic derecho o Supr lo quita"
        else:
            hint = "Rueda del mouse o [ ] cambia la altura del punto elegido   ·   Supr lo quita"
        self.text(hint, x + 18, y + h - 26, 12, TEXT_MUTED)

    # ------------------------------------------------------------------ perfil de energía
    def _coaster_profile(self, park: ParkModel) -> None:
        _, _, rect, _ = self.editor_frames()
        x, y, w, h = rect
        self._panel(rect, "Perfil del recorrido")
        samples = len(park.track_3d) - 1
        heights = [point[1] for point in park.track_3d]
        lap = sum((park.track_distances[i + 1] - park.track_distances[i])
                  / max(0.1, (park.track_speeds[i] + park.track_speeds[i + 1]) / 2) for i in range(samples))
        stats = (
            (f"{park.track_length:.0f} m", "Longitud"),
            (f"{max(heights):.1f} m", "Altura máx."),
            (f"{park.max_speed * 3.6:.0f} km/h", "Vel. máx."),
            (f"{lap:.0f} s", "Por vuelta"),
        )
        column = (w - 32) / len(stats)
        for index, (value, label) in enumerate(stats):
            self.text(value, x + 18 + index * column, y + 34, 20, TEXT)
            self.text(label, x + 18 + index * column, y + 58, 11, TEXT_MUTED)

        left, right = x + 16, x + w - 16
        top, bottom = y + 80, y + h - 30
        if bottom - top < 20:
            return
        speed_axis = max(12.0, ceil(park.max_speed))

        def horizontal(progress):
            return left + progress * (right - left)

        lift_start, lift_end = park.lift_progress
        spans = [(lift_start, lift_end)] if lift_start <= lift_end else [(lift_start, 1.0), (0.0, lift_end)]
        for a, b in spans:
            self.rect(horizontal(a), top, horizontal(b) - horizontal(a), bottom - top, ORANGE_SOFT)
        self.line2([(left, bottom), (right, bottom)], BORDER)
        self.line2([(left, top), (right, top)], BORDER)

        step = max(1, samples // 160)
        indices = list(range(0, samples, step)) + [samples]
        fractions = [park.track_distances[i] / park.track_length for i in indices]
        height_line = [(horizontal(f), bottom - heights[i] / MAX_CONTROL_HEIGHT * (bottom - top))
                       for f, i in zip(fractions, indices)]
        speed_line = [(horizontal(f), bottom - park.track_speeds[i] / speed_axis * (bottom - top))
                      for f, i in zip(fractions, indices)]
        self.line2(height_line, CORAL, 2.0)
        self.line2(speed_line, BLUE, 2.0)
        for index in park.stall_indices:
            self._disc((horizontal(park.track_distances[index] / park.track_length), bottom - 4), 4, RED)
        train = horizontal(park.ride_progress)
        self.line2([(train, top), (train, bottom)], (*NAVY[:3], 0.35))

        legend_x = left
        for color, label in ((CORAL, f"Altura (0–{MAX_CONTROL_HEIGHT:.0f} m)"),
                             (BLUE, f"Velocidad (0–{speed_axis:.0f} m/s)"), (ORANGE, "Cadena de subida")):
            self.rounded_rect(legend_x, bottom + 12, 9, 9, 2, color)
            self.text(label, legend_x + 14, bottom + 7, 11, TEXT_MUTED)
            legend_x += self._font(11).size(label)[0] + 30

    # ------------------------------------------------------------------ página
    def render_coaster_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("coaster", "Montaña rusa",
                          "Diseña el circuito en la planta: el perfil, la física y la vista 3D se actualizan al instante.")
        self._coaster_board(park)
        self._coaster_profile(park)
        self._theory_panel(self.editor_frames()[3], THEORY)
        self._overlay_end()
        xs = [point[0] for point in park.track_3d]
        zs = [point[2] for point in park.track_3d]
        target = ((min(xs) + max(xs)) / 2, 2.5, (min(zs) + max(zs)) / 2)

        def rides():
            self.draw_coaster(park, draft=self.coaster_draft)
            self.draw_wheel(park)
            self.draw_carousel(park)

        self._preview_scene(park, target, self.coaster_preview_camera, rides)
        self._overlay_begin()
        _, height, _ = park.track_position(park.ride_progress)
        speed = park.current_speed
        self._preview_frame(f"Tren   v = {speed:.1f} m/s ({speed * 3.6:.0f} km/h)   ·   h = {height:.1f} m")
        self._overlay_end()
