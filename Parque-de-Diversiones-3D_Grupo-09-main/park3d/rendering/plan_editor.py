"""Editor del plano: cerco por envolvente convexa, parterres transformados, recortados y rellenados."""

from __future__ import annotations

from math import cos, hypot, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_QUAD_STRIP, GL_TRIANGLE_FAN, glBegin, glClear, glColor4f, glEnd,
    glVertex2f,
)

from park3d.geometry.algorithms import sample_bezier
from park3d.geometry.color_models import hsv_to_rgb
from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE_DARK, CORAL, NAVY, ON_DARK, ORANGE, ORANGE_DARK, OVERLAY, SURFACE, TEXT, TEXT_MUTED,
)
from park3d.rides.seats import CAROUSEL_CENTER, WHEEL_BASE
from park3d.scene.plan import GATE_GAP, TILE, point_in_polygon, zone_report
from park3d.scenery.architecture import KIOSK_ROOF, KIOSKS
from park3d.scenery.terrain import LAGOON, PATH_BRANCHES, PLAZAS

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

PLAN_CENTER, PLAN_EXTENT = (0.0, -2.5), 22.0
KIOSK_HALF = (1.31, 0.99)


def _matrix_text(value: float) -> str:
    return "0" if abs(value) < 0.005 else f"{value:.2f}"


class PlanEditorMixin(EditorPageMixin):
    """Página del editor del plano del parque."""

    plan_selection: tuple[str, int] | None = None     # ("zone" | "kiosk" | "post", índice)

    def plan_frames(self):
        return self.editor_frames(0.30, 0.40)

    def in_plan_preview(self, position) -> bool:
        return self.inside(self.plan_frames()[1], position)

    # ------------------------------------------------------------------ coordenadas
    def plan_square(self):
        (x, y, w, h), *_ = self.plan_frames()
        available_w, available_h = w - 40, h - 62 - 50
        side = max(40, min(available_w, available_h))
        return x + 20 + (available_w - side) / 2, y + 62 + (available_h - side) / 2, side

    def plan_to_screen(self, point):
        left, top, side = self.plan_square()
        x, z = point
        cx, cz = PLAN_CENTER
        return (left + (x - cx + PLAN_EXTENT) / (2 * PLAN_EXTENT) * side,
                top + side - (z - cz + PLAN_EXTENT) / (2 * PLAN_EXTENT) * side)

    def plan_to_world(self, position):
        left, top, side = self.plan_square()
        cx, cz = PLAN_CENTER
        return ((position[0] - left) / side * 2 * PLAN_EXTENT - PLAN_EXTENT + cx,
                (top + side - position[1]) / side * 2 * PLAN_EXTENT - PLAN_EXTENT + cz)

    def plan_scale(self) -> float:
        return self.plan_square()[2] / (2 * PLAN_EXTENT)

    def in_plan_board(self, position) -> bool:
        left, top, side = self.plan_square()
        return left <= position[0] <= left + side and top <= position[1] <= top + side

    def plan_pick(self, park: ParkModel, position):
        """Qué hay bajo el cursor: un poste, una caseta o un parterre."""
        for index, post in enumerate(park.fence_posts):
            sx, sy = self.plan_to_screen(post)
            if hypot(position[0] - sx, position[1] - sy) < 10:
                return "post", index
        world = self.plan_to_world(position)
        for index, (x, z, _, _) in enumerate(KIOSKS):
            if abs(world[0] - x) <= KIOSK_HALF[0] and abs(world[1] - z) <= KIOSK_HALF[1]:
                return "kiosk", index
        for index, zone in enumerate(park.zones):
            if point_in_polygon(world, zone.polygon()):
                return "zone", index
        return None

    # ------------------------------------------------------------------ dibujo de la planta
    def _plan_ribbon(self, points, width, color) -> None:
        scale = self.plan_scale()
        screen = [self.plan_to_screen(point) for point in points]
        glColor4f(*color)
        glBegin(GL_QUAD_STRIP)
        for i, (x, y) in enumerate(screen):
            (ax, ay), (bx, by) = screen[max(0, i - 1)], screen[min(len(screen) - 1, i + 1)]
            length = hypot(bx - ax, by - ay) or 1
            nx, ny = -(by - ay) / length * width * scale / 2, (bx - ax) / length * width * scale / 2
            glVertex2f(x + nx, y + ny)
            glVertex2f(x - nx, y - ny)
        glEnd()

    def _plan_ellipse(self, center, rx, rz, color, filled=True) -> None:
        points = [self.plan_to_screen((center[0] + rx * cos(tau * i / 40), center[1] + rz * sin(tau * i / 40)))
                  for i in range(40)]
        if filled:
            cx, cy = self.plan_to_screen(center)
            glColor4f(*color)
            glBegin(GL_TRIANGLE_FAN)
            glVertex2f(cx, cy)
            for point in points + points[:1]:
                glVertex2f(*point)
            glEnd()
        else:
            self.line2(points, color, 1.3, closed=True)

    def _plan_context(self, park: ParkModel) -> None:
        left, top, side = self.plan_square()
        self.rect(left, top, side, side, (0.86, 0.92, 0.84, 1))
        for width, points in PATH_BRANCHES:
            self._plan_ribbon(sample_bezier(list(points), 20), width, (0.96, 0.93, 0.87, 1))
        for x, z, rx, rz in PLAZAS:
            self._plan_ellipse((x, z), rx, rz, (0.96, 0.93, 0.87, 1))
        lx, lz, lrx, lrz = LAGOON
        self._plan_ellipse((lx, lz), lrx, lrz, (0.64, 0.82, 0.90, 1))
        track = [self.plan_to_screen((x, z)) for x, _, z in park.track_3d]
        self.line2(track, (*CORAL[:3], 0.6), 2.0)
        self._plan_ellipse((CAROUSEL_CENTER[0], CAROUSEL_CENTER[2]), 2.29, 2.29, (0.78, 0.81, 0.86, 1))
        wx, wz = WHEEL_BASE
        (ax, ay), (bx, by) = self.plan_to_screen((wx - park.wheel_radius, wz + 0.7)), \
            self.plan_to_screen((wx + park.wheel_radius, wz - 0.7))
        self.rect(ax, ay, bx - ax, by - ay, (0.78, 0.81, 0.86, 1))
        for name, (x, z) in (("Rueda", (wx, wz - 1.3)), ("Carrusel", (CAROUSEL_CENTER[0], CAROUSEL_CENTER[2]))):
            sx, sy = self.plan_to_screen((x, z))
            self.text(name, sx - self._font(11).size(name)[0] / 2, sy - 7, 11, TEXT)
        gx, gy = self.plan_to_screen((0, 13.6))
        self.text("Entrada", gx - 22, gy - 18, 11, TEXT)

    def _plan_fence(self, park: ParkModel) -> None:
        hull = park.hull
        on_hull = set(hull)
        for (x, z), (tx, tz) in zip(hull, hull[1:] + hull[:1]):
            steps = max(1, round(hypot(tx - x, tz - z) / 0.5))
            run = []
            for i in range(steps + 1):
                px, pz = x + (tx - x) * i / steps, z + (tz - z) * i / steps
                if abs(px) < GATE_GAP and pz > 11.0:
                    if len(run) > 1:
                        self.line2(run, BLUE_DARK, 3.0)
                    run = []
                else:
                    run.append(self.plan_to_screen((px, pz)))
            if len(run) > 1:
                self.line2(run, BLUE_DARK, 3.0)
        selected = self.plan_selection
        for index, post in enumerate(park.fence_posts):
            sx, sy = self.plan_to_screen(post)
            active = selected == ("post", index)
            size = 12 if active else 9
            if post in on_hull:
                self.rounded_rect(sx - size / 2 - 2, sy - size / 2 - 2, size + 4, size + 4, 3, NAVY)
                self.rounded_rect(sx - size / 2, sy - size / 2, size, size, 2, ORANGE if active else SURFACE)
            else:
                self.rounded_outline(sx - size / 2, sy - size / 2, size, size, 2, ORANGE if active else NAVY, 1.5)

    def _plan_zones(self, park: ParkModel) -> None:
        hull = park.hull
        cell = TILE * self.plan_scale()
        for index, zone in enumerate(park.zones):
            report = zone_report(zone, hull)
            color = hsv_to_rgb((zone.hue, 0.55, 0.85))
            for x, z in report["tiles"]:
                sx, sy = self.plan_to_screen((x, z))
                self.rect(sx - cell * 0.45, sy - cell * 0.45, cell * 0.9, cell * 0.9, (*color, 0.85))
            original = [self.plan_to_screen(point) for point in zone.polygon()]
            self.line2(original, (*NAVY[:3], 0.35), 1.2, closed=True)
            if report["clipped"]:
                self.line2([self.plan_to_screen(point) for point in report["clipped"]], CORAL, 2.2, closed=True)
            sx, sy = self.plan_to_screen((zone.x, zone.z))
            if self.plan_selection == ("zone", index):
                self._outline(min(p[0] for p in original) - 4, min(p[1] for p in original) - 4,
                              max(p[0] for p in original) - min(p[0] for p in original) + 8,
                              max(p[1] for p in original) - min(p[1] for p in original) + 8, ORANGE_DARK)
            label = zone.name
            self.rect(sx - self._font(11).size(label)[0] / 2 - 5, sy - 9, self._font(11).size(label)[0] + 10, 18,
                      OVERLAY)
            self.text(label, sx - self._font(11).size(label)[0] / 2, sy - 8, 11, ON_DARK)

    def _plan_kiosks(self) -> None:
        for index, (x, z, color, label) in enumerate(KIOSKS):
            (ax, ay), (bx, by) = self.plan_to_screen((x - KIOSK_HALF[0], z + KIOSK_HALF[1])), \
                self.plan_to_screen((x + KIOSK_HALF[0], z - KIOSK_HALF[1]))
            self.rect(ax, ay, bx - ax, by - ay, (*color, 1))
            active = self.plan_selection == ("kiosk", index)
            self._outline(ax, ay, bx - ax, by - ay, ORANGE_DARK if active else NAVY)
            self.line2([((ax + bx) / 2, ay), ((ax + bx) / 2, by)], (*NAVY[:3], 0.6), 1.0)

    def _plan_board(self, park: ParkModel) -> None:
        board, *_ = self.plan_frames()
        x, y, w, h = board
        self._panel(board, "Plano del parque · vista superior")
        bounds = (x + w - 12 - 118, y + 9, 118, 28)
        self.button(bounds, "Restaurar", "R")
        legend_x = x + 16
        for color, label in ((BLUE_DARK, "Cerco (envolvente)"), (CORAL, "Parterre recortado"),
                             ((*NAVY[:3], 0.35), "Forma original"), (ORANGE, "Baldosas scan-line")):
            self.rect(legend_x, y + 48, 8, 8, color)
            self.text(label, legend_x + 13, y + 43, 11, TEXT_MUTED)
            legend_x += self._font(11).size(label)[0] + 28
        self._plan_context(park)
        self._plan_zones(park)
        self._plan_kiosks()
        self._plan_fence(park)
        hint = ("Arrastra postes o parterres   ·   clic en un espacio vacío agrega un poste   ·   "
                "clic derecho quita   ·   clic en una caseta muestra su B-rep")
        self.text_wrapped(hint, x + 18, y + h - 40, w - 36, 12, TEXT_MUTED, 16, 2)

    def plan_action_at(self, park: ParkModel, position) -> str | None:
        (x, y, w, _), *_ = self.plan_frames()
        if self.inside((x + w - 12 - 118, y + 9, 118, 28), position):
            return "plan_reset"
        for action, bounds, _ in self._plan_controls(park):
            if self.inside(bounds, position):
                return action
        return None

    # ------------------------------------------------------------------ panel de selección
    def _plan_controls(self, park: ParkModel):
        if not self.plan_selection or self.plan_selection[0] != "zone":
            return
        _, _, (x, y, w, h), _ = self.plan_frames()
        row_h = min(30, (h - 44) / 4)
        for row, name in enumerate(("rotate", "scale")):
            ry = y + 64 + row * row_h
            yield f"plan_{name}-", (x + 150, ry, 24, row_h - 6), "−"
            yield f"plan_{name}+", (x + 176, ry, 24, row_h - 6), "+"
        yield "plan_zone_reset", (x + 16, y + 64 + 2 * row_h, 184, row_h - 6), "Restaurar parterre"

    def _plan_selection_panel(self, park: ParkModel) -> None:
        _, _, rect, _ = self.plan_frames()
        x, y, w, h = rect
        kind, index = self.plan_selection or (None, None)
        if kind == "zone":
            zone = park.zones[index]
            report = zone_report(zone, park.hull)
            self._panel(rect, f"Parterre · {zone.name}")
            self.text(f"Centro ({zone.x:.1f}, {zone.z:.1f}) m · arrástralo", x + 18, y + 36, 12, TEXT_MUTED)
            row_h = min(30, (h - 44) / 4)
            for row, (label, value) in enumerate((("Rotación", f"{zone.angle:.0f}°"), ("Escala", f"{zone.scale:.2f}"))):
                ry = y + 64 + row * row_h + (row_h - 6 - 17) / 2
                self.text(label, x + 18, ry, 12, TEXT_MUTED)
                self.text(value, x + 94, ry, 12, TEXT, role="strong")
            for _, bounds, label in self._plan_controls(park):
                self.button(bounds, label, size=12 if len(label) > 2 else 15)
            matrix_x = x + 230
            if w - (matrix_x - x) > 170:
                self.text("M = T(x, z) · R(θ) · S(s)", matrix_x, y + 62, 12, BLUE_DARK, role="strong")
                column = 52
                self.rect(matrix_x, y + 84, 1.5, 3 * 16 + 4, NAVY)
                self.rect(matrix_x + 3 * column + 6, y + 84, 1.5, 3 * 16 + 4, NAVY)
                for row, values in enumerate(zone.matrix()):
                    for col, value in enumerate(values):
                        label = _matrix_text(value)
                        self.text(label, matrix_x + 8 + col * column + column - 12 - self._font(12).size(label)[0],
                                  y + 86 + row * 16, 12, ORANGE_DARK if col == 2 and row < 2 else TEXT)
                self.text(f"Área {report['area']:.1f} m² → {report['kept']:.1f} m² dentro del cerco",
                          matrix_x, y + 142, 12, TEXT)
                self.text(f"{len(report['tiles'])} baldosas de {TILE:.1f} m", matrix_x, y + 160, 12, TEXT_MUTED)
        elif kind == "kiosk":
            label = KIOSKS[index][3]
            report = KIOSK_ROOF.report()
            self._panel(rect, f"Caseta · {label.title()}")
            lines = (
                ("Techo a dos aguas: prisma triangular guardado como B-rep (vértices + caras).", TEXT),
                (f"V − A + C = {report['V']} − {report['E']} + {report['F']} = {report['chi']}", BLUE_DARK),
                ("Cerrado (cada arista tiene dos caras) y orientado (normales hacia afuera)."
                 if report['valid'] else "B-rep no válido", TEXT_MUTED),
                ("El 3D dibuja cada cara con su normal calculada por el método de Newell.", TEXT_MUTED),
            )
            line_y = y + 36
            for text, color in lines:
                line_y = self.text_wrapped(text, x + 16, line_y, w - 32, 13 if color is BLUE_DARK else 12, color, 18, 2) + 4
        else:
            hull = park.hull
            self._panel(rect, "Cerco del parque")
            inside = len(park.fence_posts) - len(hull)
            text = (f"{len(park.fence_posts)} postes: {len(hull)} forman la envolvente y {inside} quedan dentro "
                    f"(se dibujan huecos y no aportan al cerco).")
            line_y = self.text_wrapped(text, x + 18, y + 38, w - 36, 13, TEXT, 18, 3)
            self.text_wrapped("Selecciona un parterre para girarlo o escalarlo, o una caseta para ver su B-rep.",
                              x + 18, line_y + 6, w - 36, 12, TEXT_MUTED, 17, 3)

    # ------------------------------------------------------------------ teoría
    def _plan_theory(self, park: ParkModel) -> None:
        items = (
            ("Cerco", "Graham ordena los postes por ángulo desde el más bajo y descarta cada giro a la derecha: "
                      "queda la envolvente convexa."),
            ("Recorte", "Sutherland–Hodgman recorta cada parterre contra el cerco, borde por borde; "
                        "funciona porque la envolvente es convexa."),
            ("Relleno", f"Scan-line par-impar: en cada fila se pinta entre cruces del borde. Cada celda de "
                        f"{TILE:.1f} m es una baldosa del parterre en 3D."),
            ("Matrices", "Cada parterre se dibuja con M = T · R · S sobre su centro, en coordenadas homogéneas."),
        )
        self._theory_panel(self.plan_frames()[3], items)

    # ------------------------------------------------------------------ página
    def render_plan_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("plan", "Plano del parque",
                          "Define el cerco con postes y ubica los parterres: el recorte y el relleno se ven en 3D.")
        self._plan_board(park)
        self._plan_selection_panel(park)
        self._plan_theory(park)
        self._overlay_end()

        kind, index = self.plan_selection or (None, None)
        camera = dict(self.plan_preview_camera)
        if kind == "zone":
            zone = park.zones[index]
            target = (zone.x, 0.5, zone.z)
            camera["distance"] = min(camera["distance"], 16.0)
        elif kind == "kiosk":
            x, z, _, _ = KIOSKS[index]
            target = (x, 1.4, z)
            camera["distance"] = min(camera["distance"], 9.0)
        else:
            target = (1.0, 1.0, -2.5)

        def rides():
            self.draw_coaster(park)
            self.draw_wheel(park)
            self.draw_carousel(park)

        self._preview_scene(park, target, camera, rides, self.plan_frames())
        self._overlay_begin()
        caption = {"zone": "Parterre seleccionado", "kiosk": "Caseta seleccionada"}.get(kind, "Vista general del parque")
        self._preview_frame(caption, self.plan_frames())
        self._overlay_end()

