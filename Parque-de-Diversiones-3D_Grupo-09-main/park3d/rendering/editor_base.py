"""Piezas comunes de las páginas de edición: distribución, paneles y vista previa 3D."""

from __future__ import annotations

from math import cos, radians, sin, tau

from OpenGL.GL import (
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, GL_FILL, GL_FRONT_AND_BACK, GL_LINE_SMOOTH,
    GL_LINE_STRIP, GL_MODELVIEW, GL_PROJECTION, GL_SCISSOR_TEST, GL_SMOOTH, GL_STENCIL_BUFFER_BIT,
    GL_TRIANGLE_FAN, glBegin, glClear, glColor4f, glDisable, glEnable, glEnd, glLineWidth,
    glLoadIdentity, glMatrixMode, glPolygonMode, glScissor, glShadeModel, glVertex2f, glViewport,
)
from OpenGL.GLU import gluLookAt, gluPerspective

from park3d.rendering.theme import BG, BLUE_DARK, BORDER, ON_DARK, OVERLAY, RADIUS, RED, TEXT, TEXT_MUTED

__all__ = ["EditorPageMixin", "RED"]


class EditorPageMixin:
    """Todas las páginas de edición comparten la misma distribución:

    izquierda la vista técnica 2D; a la derecha, arriba la vista previa 3D,
    al medio un panel de datos o parámetros y abajo el panel de teoría.
    """

    def editor_frames(self, middle_share: float = 0.29, preview_share: float = 0.44):
        margin, top, bottom = 24, 138, self.height - 22
        split = round(self.width * 0.56)
        board = (margin, top, split - margin, bottom - top)
        column_x = split + 14
        column_w = self.width - margin - column_x
        total = bottom - top
        preview_h = round(total * preview_share)
        middle_h = round(total * middle_share)
        preview = (column_x, top, column_w, preview_h)
        middle = (column_x, top + preview_h + 10, column_w, middle_h)
        info_y = middle[1] + middle_h + 10
        info = (column_x, info_y, column_w, bottom - info_y)
        return board, preview, middle, info

    @staticmethod
    def inside(rect, position) -> bool:
        x, y, w, h = rect
        return x <= position[0] < x + w and y <= position[1] < y + h

    def in_editor_preview(self, position) -> bool:
        return self.inside(self.editor_frames()[1], position)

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

    def _panel(self, rect, title) -> None:
        x, y, w, h = rect
        self.card(x, y, w, h)
        self.section_label(title, x + 18, y + 14)

    def _page_header(self, page, title, subtitle) -> None:
        self.rect(0, 0, self.width, self.height, BG)
        self._navigation(page)
        self.text(title, 24, 76, 26, TEXT)
        self.text(subtitle, 25, 109, 13, TEXT_MUTED)

    def _theory_panel(self, rect, items) -> None:
        x, y, w, h = rect
        self._panel(rect, "Teoría en acción")
        line_y = y + 38
        label_w = max(self._font(13, "strong").size(title)[0] for title, _ in items) + 18
        for title, body in items:
            if line_y > y + h - 18:
                break
            self.text(title, x + 18, line_y, 13, BLUE_DARK, role="strong")
            line_y = self.text_wrapped(body, x + 18 + label_w, line_y, w - 36 - label_w, 13, TEXT, 18, 3) + 7

    # ------------------------------------------------------------------ vista previa 3D
    def _preview_scene(self, park, target, camera, draw_rides, frames=None, layout=True) -> tuple:
        """Dibuja el parque en el recuadro de vista previa con una cámara orbital propia.

        Con layout=False solo se dibuja el terreno: sirve para mostrar una atracción que
        todavía no está colocada en el parque.
        """
        _, (x, y, w, h), *_ = frames or self.editor_frames()
        sx = self.physical_size[0] / self.width
        sy = self.physical_size[1] / self.height
        viewport = (round(x * sx), round((self.height - y - h) * sy), round(w * sx), round(h * sy))
        glEnable(GL_SCISSOR_TEST)
        glScissor(*viewport)
        glViewport(*viewport)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT)
        glDisable(GL_SCISSOR_TEST)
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
        self._light_scene(park)
        self.draw_scenery(park, layout)
        draw_rides()
        glViewport(0, 0, *self.physical_size)
        return eye

    def _ride_preview(self, park, index, local_target, camera, frames, extra=None, draft=False) -> None:
        """Vista previa de una atracción: la cámara sigue su posición y giro en el parque.

        Si la atracción no está colocada se muestra sola, en el origen, sobre el terreno vacío.
        """
        _, _, angle = park.ride_frame(index)
        view = dict(camera)
        view["yaw"] -= radians(angle)

        placed = park.ride_placed(index)

        def rides():
            self.draw_rides(park, unplaced=index, draft=draft, only=not placed)
            if extra:
                extra()

        self._preview_scene(park, park.ride_to_world(index, local_target), view, rides, frames, layout=placed)

    def _round_corners(self, rect, radius=RADIUS) -> None:
        """Recorta las esquinas de la vista 3D pintando el fondo de la página encima."""
        x, y, w, h = rect
        for cx, cy, start in ((x + radius, y + radius, 180), (x + w - radius, y + radius, 270),
                              (x + w - radius, y + h - radius, 0), (x + radius, y + h - radius, 90)):
            corner = (cx + radius * cos(tau * (start + 45) / 360) * 1.42,
                      cy + radius * sin(tau * (start + 45) / 360) * 1.42)
            glColor4f(*BG)
            glBegin(GL_TRIANGLE_FAN)
            glVertex2f(*corner)
            for i in range(9):
                angle = tau * (start + 90 * i / 8) / 360
                glVertex2f(cx + radius * cos(angle), cy + radius * sin(angle))
            glEnd()
        self.rounded_outline(x, y, w, h, radius, BORDER)

    def _preview_frame(self, caption: str | None = None, frames=None) -> None:
        _, rect, *_ = frames or self.editor_frames()
        x, y, w, h = rect
        self._round_corners(rect)
        self.overlay_pill("Vista previa 3D", x + 12, y + 12, 12)
        hint = "Arrastra para girar · rueda para acercar"
        width = self._font(11).size(hint)[0] + 20
        self.rounded_rect(x + w - 12 - width, y + 15, width, 24, 12, OVERLAY)
        self.text(hint, x + w - 2 - width, y + 18, 11, ON_DARK)
        if caption:
            self.overlay_pill(caption, x + 12, y + h - 42, 13)
