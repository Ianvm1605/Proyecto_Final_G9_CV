"""Editor de la montaña rusa: planta editable, perfil de energía y vista previa 3D."""

from __future__ import annotations

from math import ceil, cos, hypot, pi, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, GL_FILL, GL_FRONT_AND_BACK, GL_LINE_SMOOTH,
    GL_LINE_STRIP, GL_MODELVIEW, GL_PROJECTION, GL_SCISSOR_TEST, GL_SMOOTH, GL_STENCIL_BUFFER_BIT,
    GL_TRIANGLE_FAN, glBegin, glCallList, glClear, glColor4f, glDisable, glEnable, glEnd, glLineWidth,
    glLoadIdentity, glMatrixMode, glPolygonMode, glScissor, glShadeModel, glVertex2f, glViewport,
)
from OpenGL.GLU import gluLookAt, gluPerspective

from park3d.geometry.color_models import hsv_to_rgb
from park3d.rendering.interface import CORAL, DEEP, DIM, GOLD, INK, LINE, MINT, MUTED, PANEL, PAPER, TILE
from park3d.rides.seats import CAROUSEL_CENTER, WHEEL_CENTER
from park3d.scene.park import MAX_CONTROL_HEIGHT, MIN_CONTROL_HEIGHT

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

BOARD_EXTENT = 20.0          # la planta muestra X y Z en [−20, 20] m
RED = (0.93, 0.36, 0.33, 1)
GRID_MINOR = (0.105, 0.155, 0.140, 1)
GRID_MAJOR = (0.165, 0.235, 0.210, 1)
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
    return hsv_to_rgb((220.0 * (1.0 - t), 0.68, 0.97))


class CoasterEditorMixin:
    """Página del editor de la montaña rusa."""

    coaster_selected: int | None = None
    coaster_draft = False
    coaster_preview_camera = {"yaw": 0.65, "pitch": 0.52, "distance": 44.0}

    # ------------------------------------------------------------------ distribución
    def coaster_frames(self):
        margin, top, bottom = 24, 146, self.height - 24
        split = round(self.width * 0.56)
        board = (margin, top, split - margin, bottom - top)
        column_x = split + 14
        column_w = self.width - margin - column_x
        total = bottom - top
        preview_h = round(total * 0.47)
        profile_h = round(total * 0.29)
        preview = (column_x, top, column_w, preview_h)
        profile = (column_x, top + preview_h + 10, column_w, profile_h)
        info_y = profile[1] + profile_h + 10
        info = (column_x, info_y, column_w, bottom - info_y)
        return board, preview, profile, info

    def coaster_square(self):
        (x, y, w, h), *_ = self.coaster_frames()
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
        _, (x, y, w, h), *_ = self.coaster_frames()
        return x <= position[0] < x + w and y <= position[1] < y + h

    def _coaster_buttons(self):
        (x, y, w, _), *_ = self.coaster_frames()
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

    # ------------------------------------------------------------------ primitivas 2D
    def _disc(self, center, radius, color, segments=20) -> None:
        cx, cy = center
        glColor4f(*color)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(segments + 1):
            glVertex2f(cx + radius * cos(tau * i / segments), cy + radius * sin(tau * i / segments))
        glEnd()

    def _color_strip(self, points, colors, width) -> None:
        if self.antialias:
            glEnable(GL_LINE_SMOOTH)
        glLineWidth(width)
        glBegin(GL_LINE_STRIP)
        for point, color in zip(points, colors):
            glColor4f(*color, 1.0)
            glVertex2f(*point)
        glEnd()
        glDisable(GL_LINE_SMOOTH)

    # ------------------------------------------------------------------ planta
    def _coaster_grid(self) -> None:
        left, top, side = self.coaster_square()
        self.rect(left, top, side, side, (0.071, 0.109, 0.100, 1))
        for value in range(-20, 21, 2):
            major = value % 10 == 0
            color = GRID_MAJOR if major else GRID_MINOR
            x, _ = self.coaster_to_screen((value, 0))
            _, y = self.coaster_to_screen((0, value))
            self.line2([(x, top), (x, top + side)], color)
            self.line2([(left, y), (left + side, y)], color)
            if major:
                label = f"{value}"
                self.text(label, x - self._font(11).size(label)[0] / 2, top + side + 4, 11, DIM)
                self.text(label, left - self._font(11).size(label)[0] - 6, y - 8, 11, DIM)
        self.text("X (m)", left + side - 34, top + side + 18, 11, MUTED)
        self.text("Z (m)", left - 40, top - 20, 11, MUTED)

    def _coaster_landmarks(self) -> None:
        scale = 1 / self.coaster_meters_per_pixel()
        for name, center, radius in LANDMARKS:
            x, y = self.coaster_to_screen(center)
            ring = [(x + radius * scale * cos(tau * i / 36), y + radius * scale * sin(tau * i / 36)) for i in range(36)]
            self.line2(ring, (0.40, 0.47, 0.44, 0.7), 1.2, closed=True)
            self.text(name, x - self._font(11).size(name)[0] / 2, y - 7, 11, DIM)

    def _coaster_plan(self, park: ParkModel) -> None:
        self._coaster_landmarks()
        screen = [self.coaster_to_screen(point) for point in park.control_points]
        self.line2(screen, (0.80, 0.67, 0.46, 0.35), 1, closed=True)

        points = [self.coaster_to_screen((x, z)) for x, _, z in park.track_3d]
        colors = [height_color(y) for _, y, _ in park.track_3d]
        self._color_strip(points, [(0.03, 0.05, 0.05)] * len(points), 7)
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
                self.line2([(x0 - nx, y0 - ny), (x0 + nx, y0 + ny)], GOLD, 1.6)
            index = (index + 1) % samples

        sx, sy = points[park.station_index]
        self.rect(sx - 6, sy - 6, 12, 12, INK)
        self.rect(sx - 4, sy - 4, 8, 8, MINT)
        self.text("Andén", sx + 9, sy - 2, 12, MINT)

        for index in park.stall_indices:
            x, y = points[index]
            self._disc((x, y), 9, RED)
            self.text("!", x - 2, y - 9, 14, PAPER)

        for index, (x, y) in enumerate(screen):
            selected = index == self.coaster_selected
            size = 13 if selected else 9
            self.rect(x - size / 2 - 1.5, y - size / 2 - 1.5, size + 3, size + 3, INK)
            self.rect(x - size / 2, y - size / 2, size, size, PAPER if selected else (*height_color(park.track_heights[index]), 1))
            if selected:
                label = f"P{index + 1:02} · {park.track_heights[index]:.2f} m"
                self.rect(x + 10, y - 26, self._font(12).size(label)[0] + 12, 20, DEEP)
                self.text(label, x + 16, y - 24, 12, PAPER)

        tx, _, tz = park.track_position(park.ride_progress)
        self._disc(self.coaster_to_screen((tx, tz)), 6, INK)
        self._disc(self.coaster_to_screen((tx, tz)), 4, PAPER)

    def _coaster_height_legend(self) -> None:
        left, top, side = self.coaster_square()
        x, bar_top, bar_h = left + side + 18, top + 22, side - 44
        self.text("Altura", x - 6, top, 11, MUTED)
        steps = 24
        for i in range(steps):
            height = MAX_CONTROL_HEIGHT - (MAX_CONTROL_HEIGHT - MIN_CONTROL_HEIGHT) * i / steps
            self.rect(x, bar_top + bar_h * i / steps, 10, bar_h / steps + 1, (*height_color(height), 1))
        self.text(f"{MAX_CONTROL_HEIGHT:.0f} m", x + 14, bar_top - 6, 11, MUTED)
        self.text(f"{MIN_CONTROL_HEIGHT:.1f} m", x + 14, bar_top + bar_h - 8, 11, MUTED)

    def _coaster_board(self, park: ParkModel) -> None:
        board, *_ = self.coaster_frames()
        x, y, w, h = board
        self.rect(x, y, w, h, PANEL)
        self._outline(x, y, w, h)
        self.text("PLANTA DEL CIRCUITO", x + 16, y + 15, 12, MUTED)
        for action, label, key, bounds in self._coaster_buttons():
            self.button(bounds, label, key, active=action == "test", accent=MINT if action == "test" else GOLD)
        self._coaster_grid()
        self._coaster_plan(park)
        self._coaster_height_legend()
        if park.stall_indices:
            left, top, _ = self.coaster_square()
            message = "Sin energía para una subida: ruedas impulsoras en los puntos rojos"
            self.rect(left + 8, top + 8, self._font(12).size(message)[0] + 20, 24, (0.30, 0.10, 0.09, 0.94))
            self.text(message, left + 18, top + 11, 12, PAPER)
        if self.coaster_selected is None:
            hint = "Arrastra un punto   ·   clic sobre el riel agrega uno   ·   clic derecho o Supr lo quita"
        else:
            hint = "Rueda del mouse o [ ] cambia la altura del punto elegido   ·   Supr lo quita"
        self.text(hint, x + 16, y + h - 24, 12, MINT)

    # ------------------------------------------------------------------ perfil de energía
    def _coaster_profile(self, park: ParkModel) -> None:
        _, _, (x, y, w, h), _ = self.coaster_frames()
        self.rect(x, y, w, h, PANEL)
        self._outline(x, y, w, h)
        self.text("PERFIL DEL RECORRIDO", x + 16, y + 13, 12, MUTED)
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
            self.text(value, x + 16 + index * column, y + 33, 17, PAPER)
            self.text(label, x + 16 + index * column, y + 55, 11, MUTED)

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
            self.rect(horizontal(a), top, horizontal(b) - horizontal(a), bottom - top, (*GOLD[:3], 0.13))
        self.line2([(left, bottom), (right, bottom)], LINE)
        self.line2([(left, top), (right, top)], LINE)

        step = max(1, samples // 160)
        indices = list(range(0, samples, step)) + [samples]
        fractions = [park.track_distances[i] / park.track_length for i in indices]
        height_line = [(horizontal(f), bottom - heights[i] / MAX_CONTROL_HEIGHT * (bottom - top))
                       for f, i in zip(fractions, indices)]
        speed_line = [(horizontal(f), bottom - park.track_speeds[i] / speed_axis * (bottom - top))
                      for f, i in zip(fractions, indices)]
        self.line2(height_line, CORAL, 1.8)
        self.line2(speed_line, MINT, 1.8)
        for index in park.stall_indices:
            self._disc((horizontal(park.track_distances[index] / park.track_length), bottom - 4), 4, RED)
        train = horizontal(park.ride_progress)
        self.line2([(train, top), (train, bottom)], (0.95, 0.94, 0.88, 0.45))

        legend_x = left
        for color, label in ((CORAL, f"Altura (0–{MAX_CONTROL_HEIGHT:.0f} m)"),
                             (MINT, f"Velocidad (0–{speed_axis:.0f} m/s)"), (GOLD, "Cadena de subida")):
            self.rect(legend_x, bottom + 12, 8, 8, color)
            self.text(label, legend_x + 13, bottom + 7, 11, MUTED)
            legend_x += self._font(11).size(label)[0] + 30

    # ------------------------------------------------------------------ teoría
    def _coaster_theory(self) -> None:
        *_, (x, y, w, h) = self.coaster_frames()
        self.rect(x, y, w, h, PANEL)
        self._outline(x, y, w, h)
        self.text("TEORÍA EN ACCIÓN", x + 16, y + 13, 12, MUTED)
        line_y = y + 36
        for title, body in THEORY:
            if line_y > y + h - 18:
                break
            self.text(title, x + 16, line_y, 13, GOLD)
            line_y = self.text_wrapped(body, x + 84, line_y, w - 100, 13, PAPER, 17, 3) + 6

    # ------------------------------------------------------------------ vista previa 3D
    def _coaster_preview_scene(self, park: ParkModel) -> None:
        _, (x, y, w, h), *_ = self.coaster_frames()
        sx = self.physical_size[0] / self.width
        sy = self.physical_size[1] / self.height
        viewport = (round(x * sx), round((self.height - y - h) * sy), round(w * sx), round(h * sy))
        glEnable(GL_SCISSOR_TEST)
        glScissor(*viewport)
        glViewport(*viewport)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT)
        glDisable(GL_SCISSOR_TEST)

        xs = [point[0] for point in park.track_3d]
        zs = [point[2] for point in park.track_3d]
        target = ((min(xs) + max(xs)) / 2, 2.5, (min(zs) + max(zs)) / 2)
        camera = self.coaster_preview_camera
        yaw, pitch, distance = camera["yaw"], camera["pitch"], camera["distance"]
        eye = (target[0] + distance * cos(pitch) * sin(yaw), target[1] + distance * sin(pitch),
               target[2] + distance * cos(pitch) * cos(yaw))
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(42, w / max(1, h), 0.1, 170)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        gluLookAt(*eye, *target, 0, 1, 0)
        glPolygonMode(GL_FRONT_AND_BACK, GL_FILL)
        glShadeModel(GL_SMOOTH)
        self._sky(eye)
        glEnable(GL_DEPTH_TEST)
        self._light_scene()
        key = (self.day_mode, self.show_texture)
        if key not in self._landscape_lists:
            self._landscape_lists[key] = self._compile(self.draw_landscape)
        glCallList(self._landscape_lists[key])
        self.draw_coaster(park, draft=self.coaster_draft)
        self.draw_wheel(park)
        self.draw_carousel(park)
        glViewport(0, 0, *self.physical_size)

    def _coaster_preview_overlay(self, park: ParkModel) -> None:
        _, (x, y, w, h), *_ = self.coaster_frames()
        self._outline(x, y, w, h)
        self.rect(x + 1, y + 1, w - 2, 28, (*DEEP[:3], 0.82))
        self.text("VISTA PREVIA 3D", x + 14, y + 7, 12, MUTED)
        hint = "Arrastra para girar · rueda para acercar"
        self.text(hint, x + w - 14 - self._font(11).size(hint)[0], y + 8, 11, DIM)
        _, height, _ = park.track_position(park.ride_progress)
        speed = park.current_speed
        caption = f"Tren   v = {speed:.1f} m/s ({speed * 3.6:.0f} km/h)   ·   h = {height:.1f} m"
        self.rect(x + 10, y + h - 36, self._font(13).size(caption)[0] + 20, 26, (*DEEP[:3], 0.86))
        self.text(caption, x + 20, y + h - 32, 13, PAPER)

    # ------------------------------------------------------------------ página
    def render_coaster_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self.rect(0, 0, self.width, self.height, INK)
        self._navigation("coaster")
        self.text("Montaña rusa", 24, 88, 28, PAPER)
        self.text("Diseña el circuito en la planta: el perfil, la física y la vista 3D se actualizan al instante.",
                  25, 124, 14, MUTED)
        self._coaster_board(park)
        self._coaster_profile(park)
        self._coaster_theory()
        self._overlay_end()
        self._coaster_preview_scene(park)
        self._overlay_begin()
        self._coaster_preview_overlay(park)
        self._overlay_end()
