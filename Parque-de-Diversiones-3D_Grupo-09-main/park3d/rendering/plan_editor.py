"""Editor del plano: ubicación de atracciones, casetas, senderos y personas; cerco y parterres.

Las atracciones se cambian de lugar, las casetas se ponen, se mueven, se giran y se quitan, los
senderos se trazan con curvas de Bézier y las personas se agregan, se cambian de sendero o se
quitan. Cada cambio se refleja al instante en la escena 3D.
"""

from __future__ import annotations

from math import cos, dist, hypot, radians, sin, tau
from typing import TYPE_CHECKING

from OpenGL.GL import (
    GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_QUAD_STRIP, GL_TRIANGLE_FAN, glBegin, glClear, glColor4f, glEnd,
    glVertex2f,
)

from park3d.geometry.algorithms import sample_bezier
from park3d.geometry.color_models import hsv_to_rgb
from park3d.geometry.transforms import multiply3, rotate2, translate2
from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE_DARK, CORAL, NAVY, ON_DARK, ORANGE, ORANGE_DARK, OVERLAY, SURFACE, TEXT, TEXT_MUTED,
)
from park3d.scene.layout import visitor_position
from park3d.scene.plan import GATE_GAP, TILE, point_in_polygon, zone_report
from park3d.scenery.architecture import KIOSK_ROOF
from park3d.scenery.landscape import WALKERS
from park3d.scenery.terrain import LAGOON, PLAZAS

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

PLAN_CENTER, PLAN_EXTENT = (0.0, -2.5), 22.0
KIOSK_HALF = (1.31, 0.99)
PICK_RADIUS = {"wheel": 1.6, "carousel": 2.3}
PALETTE = (("add_kiosk", "Caseta"), ("add_path", "Sendero"), ("add_visitor", "Persona"))
PROP_COLORS = {"tree": (0.31, 0.55, 0.27, 0.55), "flowers": (0.86, 0.47, 0.62, 0.55),
               "bench": (0.55, 0.35, 0.22, 0.55), "lamp": (0.16, 0.24, 0.30, 0.55)}
ATTRACTION_NAMES = {"coaster": "Montaña rusa", "wheel": "Rueda panorámica", "carousel": "Carrusel"}


def _matrix_text(value: float) -> str:
    return "0" if abs(value) < 0.005 else f"{value:.2f}"


def kiosk_matrix(kiosk) -> list[list[float]]:
    """M = T(x, z) · R(−θ): glRotatef(θ) en torno a Y equivale a girar −θ en el plano (x, z)."""
    return multiply3(translate2(kiosk.x, kiosk.z), rotate2(-kiosk.angle))


def kiosk_corners(kiosk) -> list[tuple[float, float]]:
    matrix = kiosk_matrix(kiosk)
    corners = []
    for lx, lz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, z = lx * KIOSK_HALF[0], lz * KIOSK_HALF[1]
        corners.append((matrix[0][0] * x + matrix[0][1] * z + matrix[0][2], matrix[1][0] * x + matrix[1][1] * z + matrix[1][2]))
    return corners


class PlanEditorMixin(EditorPageMixin):
    """Página del editor del plano del parque."""

    plan_selection: tuple[str, int] | None = None     # (tipo, índice): post, zone, kiosk, path_point, visitor, …
    plan_message: str = ""

    def plan_frames(self):
        return self.editor_frames(0.30, 0.40)

    def in_plan_preview(self, position) -> bool:
        return self.inside(self.plan_frames()[1], position)

    # ------------------------------------------------------------------ coordenadas
    def plan_square(self):
        (x, y, w, h), *_ = self.plan_frames()
        available_w, available_h = w - 40, h - 62 - 92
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
        """Qué hay bajo el cursor, de lo más pequeño a lo más grande."""
        for index, post in enumerate(park.fence_posts):
            sx, sy = self.plan_to_screen(post)
            if hypot(position[0] - sx, position[1] - sy) < 10:
                return "post", index
        layout = park.layout
        near = []
        for index in range(len(layout.visitors)):
            sx, sy = self.plan_to_screen(visitor_position(layout, index, park.elapsed)[0])
            near.append((hypot(position[0] - sx, position[1] - sy), -index))
        if near and min(near)[0] < 8:
            return "visitor", -min(near)[1]
        for path_index, path in enumerate(layout.paths):
            for control, point in enumerate(path.controls):
                sx, sy = self.plan_to_screen(point)
                if hypot(position[0] - sx, position[1] - sy) < 7:
                    return "path_point", path_index * 4 + control
        world = self.plan_to_world(position)
        for index, kiosk in enumerate(layout.kiosks):
            dx, dz = world[0] - kiosk.x, world[1] - kiosk.z
            c, s = cos(radians(kiosk.angle)), sin(radians(kiosk.angle))
            local_x, local_z = dx * c - dz * s, dx * s + dz * c
            if abs(local_x) <= KIOSK_HALF[0] and abs(local_z) <= KIOSK_HALF[1]:
                return "kiosk", index
        if dist(world, park.coaster_center) < 1.1:
            return "coaster", 0
        if dist(world, layout.wheel) < PICK_RADIUS["wheel"]:
            return "wheel", 0
        if dist(world, layout.carousel) < PICK_RADIUS["carousel"]:
            return "carousel", 0
        for index, zone in enumerate(park.zones):
            if point_in_polygon(world, zone.polygon()):
                return "zone", index
        return None

    def item_center(self, park: ParkModel, kind: str, index: int):
        layout = park.layout
        return {"coaster": lambda: park.coaster_center, "wheel": lambda: layout.wheel,
                "carousel": lambda: layout.carousel,
                "kiosk": lambda: (layout.kiosks[index].x, layout.kiosks[index].z),
                "path_point": lambda: layout.paths[index // 4].controls[index % 4],
                "visitor": lambda: visitor_position(layout, index, park.elapsed)[0],
                "zone": lambda: (park.zones[index].x, park.zones[index].z),
                "post": lambda: park.fence_posts[index]}[kind]()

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

    def _plan_ellipse(self, center, rx, rz, color, filled=True, width=1.3) -> None:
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
            self.line2(points, color, width, closed=True)

    def _plan_polygon(self, points, color) -> None:
        screen = [self.plan_to_screen(point) for point in points]
        cx, cy = sum(x for x, _ in screen) / len(screen), sum(y for _, y in screen) / len(screen)
        glColor4f(*color)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for point in screen + screen[:1]:
            glVertex2f(*point)
        glEnd()

    def _plan_label(self, text, center, size=11) -> None:
        sx, sy = self.plan_to_screen(center)
        width = self._font(size).size(text)[0]
        self.text(text, sx - width / 2, sy - 7, size, TEXT)

    def _plan_context(self, park: ParkModel) -> None:
        left, top, side = self.plan_square()
        self.rect(left, top, side, side, (0.86, 0.92, 0.84, 1))
        layout = park.layout
        for path in layout.paths:
            self._plan_ribbon(sample_bezier(list(path.controls), 20), path.width, (0.96, 0.93, 0.87, 1))
        for x, z, rx, rz in PLAZAS:
            self._plan_ellipse((x, z), rx, rz, (0.96, 0.93, 0.87, 1))
        lx, lz, lrx, lrz = LAGOON
        self._plan_ellipse((lx, lz), lrx, lrz, (0.64, 0.82, 0.90, 1))
        # Bancos, faroles, árboles y flores: parte fija del escenario, solo como referencia.
        for prop in layout.props:
            radius = 0.35 * prop.scale if prop.kind in ("tree", "flowers") else 0.2
            self._plan_ellipse((prop.x, prop.z), radius, radius, PROP_COLORS[prop.kind])
        track = [self.plan_to_screen((x, z)) for x, _, z in park.track_3d]
        self.line2(track, (*CORAL[:3], 0.6), 2.0)
        gx, gy = self.plan_to_screen((0, 13.6))
        self.text("Entrada", gx - 22, gy - 18, 11, TEXT)

    def _plan_layout(self, park: ParkModel) -> None:
        """Atracciones, casetas, puntos de los senderos y personas."""
        layout, selected = park.layout, self.plan_selection
        cx, cz = layout.carousel
        self._plan_ellipse((cx, cz), 2.29, 2.29, (0.78, 0.81, 0.86, 1))
        wx, wz = layout.wheel
        (ax, ay), (bx, by) = self.plan_to_screen((wx - park.wheel_radius, wz + 0.7)), \
            self.plan_to_screen((wx + park.wheel_radius, wz - 0.7))
        self.rect(ax, ay, bx - ax, by - ay, (0.78, 0.81, 0.86, 1))
        for kind, center, radius in (("wheel", layout.wheel, PICK_RADIUS["wheel"]),
                                     ("carousel", layout.carousel, PICK_RADIUS["carousel"])):
            if selected == (kind, 0):
                self._plan_ellipse(center, radius + 0.3, radius + 0.3, ORANGE_DARK, False, 2.2)
        self._plan_label("Rueda", (wx, wz - 1.3))
        self._plan_label("Carrusel", (cx, cz))
        for index, kiosk in enumerate(layout.kiosks):
            corners = kiosk_corners(kiosk)
            self._plan_polygon(corners, (*kiosk.color, 1))
            self.line2([self.plan_to_screen(point) for point in corners[2:]], ON_DARK, 2.0)
            outline = ORANGE_DARK if selected == ("kiosk", index) else NAVY
            self.line2([self.plan_to_screen(point) for point in corners], outline, 2.0, closed=True)
        # Asa de la montaña rusa: arrastrarla traslada todo el trazado.
        hx, hy = self.plan_to_screen(park.coaster_center)
        self.rounded_rect(hx - 9, hy - 9, 18, 18, 4, ORANGE if selected == ("coaster", 0) else CORAL)
        self._plan_label("Montaña rusa", (park.coaster_center[0], park.coaster_center[1] - 1.1))
        for path_index, path in enumerate(layout.paths):
            chosen = selected and selected[0] == "path_point" and selected[1] // 4 == path_index
            if chosen:
                self.line2([self.plan_to_screen(point) for point in path.controls], (*BLUE_DARK[:3], 0.6), 1.2)
            for control, point in enumerate(path.controls):
                sx, sy = self.plan_to_screen(point)
                size = 8 if chosen else 5
                fill = ORANGE if selected == ("path_point", path_index * 4 + control) else SURFACE
                self.rounded_rect(sx - size / 2, sy - size / 2, size, size, 2, fill)
                self.rounded_outline(sx - size / 2, sy - size / 2, size, size, 2, BLUE_DARK, 1.2)
        for index, visitor in enumerate(layout.visitors):
            point, _ = visitor_position(layout, index, park.elapsed)
            sx, sy = self.plan_to_screen(point)
            _, _, coat, _ = WALKERS[visitor.look % len(WALKERS)]
            active = selected == ("visitor", index)
            self._disc((sx, sy), 7 if active else 5, ORANGE if active else NAVY)
            self._disc((sx, sy), 4 if active else 3, (*coat, 1))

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

    def _plan_toolbar(self, park: ParkModel):
        """Botón Restaurar de la cabecera y paleta para agregar casetas, senderos y personas."""
        (x, y, w, h), *_ = self.plan_frames()
        yield "plan_reset", (x + w - 12 - 118, y + 9, 118, 28), "Restaurar"
        count = len(PALETTE)
        gap = 8
        item_w = (w - 36 - gap * (count - 1)) / count
        for index, (action, label) in enumerate(PALETTE):
            yield f"plan_{action}", (x + 18 + index * (item_w + gap), y + h - 84, item_w, 30), f"+ {label}"

    def _plan_board(self, park: ParkModel) -> None:
        board, *_ = self.plan_frames()
        x, y, w, h = board
        self._panel(board, "Plano del parque · vista superior")
        for action, bounds, label in self._plan_toolbar(park):
            self.button(bounds, label, "R" if action == "plan_reset" else "", size=12)
        legend_x = x + 16
        for color, label in ((BLUE_DARK, "Cerco (envolvente)"), (CORAL, "Parterre recortado"),
                             (NAVY, "Personas"), (ORANGE, "Selección")):
            self.rect(legend_x, y + 48, 8, 8, color)
            self.text(label, legend_x + 13, y + 43, 11, TEXT_MUTED)
            legend_x += self._font(11).size(label)[0] + 28
        self._plan_context(park)
        self._plan_zones(park)
        self._plan_layout(park)
        self._plan_fence(park)
        hint = self.plan_message or ("Arrastra atracciones, casetas, personas, puntos de sendero, postes o parterres   ·   "
                                     "[ ] gira   ·   clic derecho o Supr quita")
        self.text_wrapped(hint, x + 18, y + h - 44, w - 36, 12, TEXT_MUTED, 16, 2)

    def plan_action_at(self, park: ParkModel, position) -> str | None:
        for action, bounds, _ in self._plan_toolbar(park):
            if self.inside(bounds, position):
                return action
        for action, bounds, _ in self._plan_controls(park):
            if self.inside(bounds, position):
                return action
        return None

    # ------------------------------------------------------------------ panel de selección
    def _plan_rows(self):
        _, _, (x, y, w, h), _ = self.plan_frames()
        return x, y, w, h, min(30, (h - 44) / 4)

    def _plan_controls(self, park: ParkModel):
        kind, index = self.plan_selection or (None, None)
        x, y, w, h, row_h = self._plan_rows()
        rows = {"zone": [("rotate", "Rotación"), ("scale", "Escala")], "kiosk": [("rotate", "Giro")],
                "path_point": [("scale", "Ancho")]}.get(kind, [])
        for row, (name, _) in enumerate(rows):
            ry = y + 64 + row * row_h
            yield f"plan_{name}-", (x + 150, ry, 24, row_h - 6), "−"
            yield f"plan_{name}+", (x + 176, ry, 24, row_h - 6), "+"
        base = y + 64 + len(rows) * row_h
        if kind == "zone":
            yield "plan_zone_reset", (x + 16, base, 184, row_h - 6), "Restaurar parterre"
        elif kind == "kiosk":
            yield "plan_label", (x + 16, base, 90, row_h - 6), "Letrero"
            yield "plan_remove", (x + 110, base, 90, row_h - 6), "Quitar"
        elif kind == "path_point":
            yield "plan_add_visitor", (x + 16, base, 90, row_h - 6), "+ Persona"
            yield "plan_remove", (x + 110, base, 90, row_h - 6), "Quitar"
        elif kind == "visitor":
            yield "plan_remove", (x + 16, base, 184, row_h - 6), "Quitar persona"

    def _plan_row_labels(self, park: ParkModel) -> list[tuple[str, str]]:
        kind, index = self.plan_selection
        layout = park.layout
        if kind == "zone":
            zone = park.zones[index]
            return [("Rotación", f"{zone.angle:.0f}°"), ("Escala", f"{zone.scale:.2f}")]
        if kind == "kiosk":
            return [("Giro", f"{layout.kiosks[index].angle:.0f}°")]
        if kind == "path_point":
            return [("Ancho", f"{layout.paths[index // 4].width:.2f} m")]
        return []

    def _plan_matrix(self, matrix, x, y, title) -> None:
        self.text(title, x, y, 12, BLUE_DARK, role="strong")
        column = 52
        self.rect(x, y + 22, 1.5, 3 * 16 + 4, NAVY)
        self.rect(x + 3 * column + 6, y + 22, 1.5, 3 * 16 + 4, NAVY)
        for row, values in enumerate(matrix):
            for col, value in enumerate(values):
                label = _matrix_text(value)
                self.text(label, x + 8 + col * column + column - 12 - self._font(12).size(label)[0],
                          y + 24 + row * 16, 12, ORANGE_DARK if col == 2 and row < 2 else TEXT)

    def _plan_selection_panel(self, park: ParkModel) -> None:
        _, _, rect, _ = self.plan_frames()
        x, y, w, h = rect
        kind, index = self.plan_selection or (None, None)
        layout = park.layout
        right_x = x + 230
        wide = w - (right_x - x) > 170
        if kind in ("zone", "kiosk", "path_point", "visitor"):
            title = {"zone": lambda: f"Parterre · {park.zones[index].name}",
                     "kiosk": lambda: f"Caseta · {layout.kiosks[index].label.title()}",
                     "path_point": lambda: f"Sendero {index // 4 + 1} · punto P{index % 4}",
                     "visitor": lambda: f"Persona {index + 1} · sendero {layout.visitors[index].path + 1}"}[kind]()
            self._panel(rect, title)
            cx, cz = self.item_center(park, kind, index)
            note = "arrástrala a otro sendero" if kind == "visitor" else "arrástralo"
            self.text(f"Posición ({cx:.1f}, {cz:.1f}) m · {note}", x + 18, y + 36, 12, TEXT_MUTED)
            row_h = self._plan_rows()[4]
            for row, (label, value) in enumerate(self._plan_row_labels(park)):
                ry = y + 64 + row * row_h + (row_h - 6 - 17) / 2
                self.text(label, x + 18, ry, 12, TEXT_MUTED)
                self.text(value, x + 94, ry, 12, TEXT, role="strong")
            for action, bounds, label in self._plan_controls(park):
                self.button(bounds, label, size=12 if len(label) > 2 else 15)
            if kind == "zone" and wide:
                zone = park.zones[index]
                report = zone_report(zone, park.hull)
                self._plan_matrix(zone.matrix(), right_x, y + 62, "M = T(x, z) · R(θ) · S(s)")
                self.text(f"Área {report['area']:.1f} m² → {report['kept']:.1f} m² dentro del cerco",
                          right_x, y + 142, 12, TEXT)
                self.text(f"{len(report['tiles'])} baldosas de {TILE:.1f} m", right_x, y + 160, 12, TEXT_MUTED)
            elif kind == "kiosk" and wide:
                self._plan_matrix(kiosk_matrix(layout.kiosks[index]), right_x, y + 62, "M = T(x, z) · R(θ)")
                report = KIOSK_ROOF.report()
                self.text(f"Techo B-rep: V − A + C = {report['V']} − {report['E']} + {report['F']} = {report['chi']}",
                          right_x, y + 142, 12, TEXT_MUTED)
            elif kind == "path_point" and wide:
                self.text_wrapped("Bézier cúbica: los puntos P0 y P3 son los extremos; P1 y P2 tiran de la curva. "
                                  "Las personas la recorren por longitud de arco.", right_x, y + 64,
                                  w - (right_x - x) - 16, 12, TEXT, 17, 4)
            elif kind == "visitor" and wide:
                self.text_wrapped("Camina de ida y vuelta a 0,61 m/s por su sendero. Al soltarla en otro lugar pasa "
                                  "al sendero más cercano.", right_x, y + 64, w - (right_x - x) - 16, 12, TEXT, 17, 4)
        elif kind in ATTRACTION_NAMES:
            self._panel(rect, ATTRACTION_NAMES[kind])
            cx, cz = self.item_center(park, kind, 0)
            self.text_wrapped(f"Centro ({cx:.1f}, {cz:.1f}) m. Arrástrala para cambiarla de lugar"
                              + (": todo el trazado se traslada con sus puntos de control." if kind == "coaster"
                                 else "; las cabinas, la cámara a bordo y las sombras la siguen."),
                              x + 18, y + 38, w - 36, 13, TEXT, 18, 3)
        else:
            hull = park.hull
            self._panel(rect, "Plano del parque")
            text = (f"{len(layout.kiosks)} casetas, {len(layout.paths)} senderos y {len(layout.visitors)} personas. "
                    f"Cerco de {len(park.fence_posts)} postes, {len(hull)} en la envolvente.")
            line_y = self.text_wrapped(text, x + 18, y + 38, w - 36, 13, TEXT, 18, 3)
            self.text_wrapped("Selecciona una atracción, una caseta, un sendero o una persona para moverlos; "
                              "agrega más con la paleta.", x + 18, line_y + 6, w - 36, 12, TEXT_MUTED, 17, 3)

    # ------------------------------------------------------------------ teoría
    def _plan_theory(self, park: ParkModel) -> None:
        items = (
            ("Cerco", "Graham ordena los postes por ángulo y descarta los giros a la derecha: queda la envolvente "
                      "convexa."),
            ("Matrices", "Casetas y parterres se ubican con M = T · R (· S) en coordenadas homogéneas."),
            ("Senderos", "Cada sendero es una Bézier cúbica; las personas avanzan por su longitud de arco."),
            ("Recorte", "Sutherland–Hodgman recorta los parterres contra el cerco y el scan-line los rellena."),
        )
        self._theory_panel(self.plan_frames()[3], items)

    # ------------------------------------------------------------------ página
    def render_plan_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("plan", "Plano del parque",
                          "Cambia de lugar las atracciones y edita casetas, senderos y personas; todo se ve en 3D.")
        self._plan_board(park)
        self._plan_selection_panel(park)
        self._plan_theory(park)
        self._overlay_end()

        kind, index = self.plan_selection or (None, None)
        camera = dict(self.plan_preview_camera)
        if kind and kind != "post":
            cx, cz = self.item_center(park, kind, index)
            near = {"zone": 16.0, "kiosk": 9.0, "path_point": 10.0, "visitor": 6.0, "coaster": 30.0,
                    "wheel": 14.0, "carousel": 11.0}[kind]
            target = (cx, 1.0 if kind == "visitor" else 1.4, cz)
            camera["distance"] = min(camera["distance"], near)
        else:
            target = (1.0, 1.0, -2.5)

        def rides():
            self.draw_coaster(park)
            self.draw_wheel(park)
            self.draw_carousel(park)

        self._preview_scene(park, target, camera, rides, self.plan_frames())
        self._overlay_begin()
        caption = {"zone": "Parterre seleccionado", "kiosk": "Caseta seleccionada", "path_point": "Sendero seleccionado",
                   "visitor": "Persona seleccionada", "coaster": "Montaña rusa", "wheel": "Rueda panorámica",
                   "carousel": "Carrusel"}.get(kind, "Vista general del parque")
        self._preview_frame(caption, self.plan_frames())
        self._overlay_end()
