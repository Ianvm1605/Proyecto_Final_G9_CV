"""Piezas comunes de las páginas de edición: distribución, paneles y vista previa 3D."""

from __future__ import annotations

from math import cos, sin, tau

from OpenGL.GL import (
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, GL_FILL, GL_FRONT_AND_BACK, GL_LINE_SMOOTH,
    GL_LINE_STRIP, GL_MODELVIEW, GL_PROJECTION, GL_SCISSOR_TEST, GL_SMOOTH, GL_STENCIL_BUFFER_BIT,
    GL_TRIANGLE_FAN, glBegin, glCallList, glClear, glColor4f, glDisable, glEnable, glEnd, glLineWidth,
    glLoadIdentity, glMatrixMode, glPolygonMode, glScissor, glShadeModel, glVertex2f, glViewport,
)
from OpenGL.GLU import gluLookAt, gluPerspective

from park3d.rendering.interface import DEEP, DIM, INK, MUTED, PANEL, PAPER

RED = (0.93, 0.36, 0.33, 1)


class EditorPageMixin:
    """Todas las páginas de edición comparten la misma distribución:

    izquierda la vista técnica 2D; a la derecha, arriba la vista previa 3D,
    al medio un panel de datos o parámetros y abajo el panel de teoría.
    """

    def editor_frames(self, middle_share: float = 0.29, preview_share: float = 0.47):
        margin, top, bottom = 24, 146, self.height - 24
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
        self.rect(x, y, w, h, PANEL)
        self._outline(x, y, w, h)
        self.text(title, x + 16, y + 13, 12, MUTED)

    def _page_header(self, page, title, subtitle) -> None:
        self.rect(0, 0, self.width, self.height, INK)
        self._navigation(page)
        self.text(title, 24, 88, 28, PAPER)
        self.text(subtitle, 25, 124, 14, MUTED)

    def _theory_panel(self, rect, items) -> None:
        x, y, w, h = rect
        self._panel(rect, "TEORÍA EN ACCIÓN")
        line_y = y + 36
        label_w = max(self._font(13).size(title)[0] for title, _ in items) + 18
        for title, body in items:
            if line_y > y + h - 18:
                break
            self.text(title, x + 16, line_y, 13, (0.947, 0.767, 0.461, 1))
            line_y = self.text_wrapped(body, x + 16 + label_w, line_y, w - 32 - label_w, 13, PAPER, 17, 3) + 6

    # ------------------------------------------------------------------ vista previa 3D
    def _preview_scene(self, park, target, camera, draw_rides, frames=None) -> tuple:
        """Dibuja el parque en el recuadro de vista previa con una cámara orbital propia."""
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
        self._light_scene()
        key = (self.day_mode, self.show_texture)
        if key not in self._landscape_lists:
            self._landscape_lists[key] = self._compile(self.draw_landscape)
        glCallList(self._landscape_lists[key])
        self.draw_plan_features(park)
        draw_rides()
        glViewport(0, 0, *self.physical_size)
        return eye

    def _preview_frame(self, caption: str | None = None, frames=None) -> None:
        _, (x, y, w, h), *_ = frames or self.editor_frames()
        self._outline(x, y, w, h)
        self.rect(x + 1, y + 1, w - 2, 28, (*DEEP[:3], 0.82))
        self.text("VISTA PREVIA 3D", x + 14, y + 7, 12, MUTED)
        hint = "Arrastra para girar · rueda para acercar"
        self.text(hint, x + w - 14 - self._font(11).size(hint)[0], y + 8, 11, DIM)
        if caption:
            self.rect(x + 10, y + h - 36, self._font(13).size(caption)[0] + 20, 26, (*DEEP[:3], 0.86))
            self.text(caption, x + 20, y + h - 32, 13, PAPER)
