"""Constructor del parque: el usuario coloca, mueve, gira y borra objetos sobre la cuadrícula."""

from __future__ import annotations

from math import floor
from typing import TYPE_CHECKING

from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, glClear

from park3d.rendering.editor_base import EditorPageMixin
from park3d.rendering.theme import (
    BLUE_DARK, NAVY, ON_DARK, ORANGE_DARK, RED, RIDE_COLORS, TEXT, TEXT_MUTED,
)
from park3d.scene.layout import (
    CATALOG, CELL, COLUMNS, ORIGIN_X, ORIGIN_Z, ROWS, footprint_cells, footprint_size, inside_grid,
)

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel

# Orden del catálogo: (tipo, nombre corto del botón).
TOOLS = (("select", "Seleccionar"), ("coaster", "Montaña rusa"), ("wheel", "Rueda"), ("carousel", "Carrusel"),
         ("kiosk", "Caseta"), ("fountain", "Fuente"), ("garden", "Jardín"), ("tree", "Árbol"),
         ("bench", "Banco"), ("lamp", "Farol"), ("path", "Camino"), ("visitor", "Persona"))
KIND_COLORS = {
    "entrance": (0.24, 0.36, 0.55, 1), "coaster": (*RIDE_COLORS[0][:3], 0.88),
    "wheel": (*RIDE_COLORS[1][:3], 0.88), "carousel": (*RIDE_COLORS[2][:3], 0.92),
    "kiosk": (0.93, 0.66, 0.50, 1), "fountain": (0.56, 0.78, 0.92, 1), "garden": (0.60, 0.79, 0.50, 1),
    "tree": (0.27, 0.52, 0.26, 1), "bench": (0.60, 0.44, 0.30, 1), "lamp": (0.22, 0.25, 0.31, 1),
    "path": (0.94, 0.90, 0.81, 1), "visitor": (0.33, 0.19, 0.59, 1),
}
GRASS_2D = (0.87, 0.92, 0.84, 1)
VALID, INVALID = (0.20, 0.68, 0.36, 0.45), (*RED[:3], 0.45)
RIDE_PAGES = {"coaster": "coaster", "wheel": "wheel", "carousel": "carousel"}


def _matrix_text(value: float) -> str:
    return "0" if abs(value) < 0.005 else f"{value:.2f}"


class BuildEditorMixin(EditorPageMixin):
    """Página Constructor. El estado de la herramienta vive aquí; el parque, en ParkModel.layout."""

    build_tool = "select"
    build_rotation = 0                       # giro del objeto que se va a colocar
    build_selected: int | None = None        # identificador del objeto seleccionado
    build_drag: tuple[int, tuple[int, int]] | None = None   # (objeto, desfase en celdas)
    build_mouse: tuple[float, float] | None = None
    build_message: tuple[str, bool] = ("", False)            # (texto, es error)

    def build_frames(self):
        return self.editor_frames(0.30, 0.38)

    def in_build_preview(self, position) -> bool:
        return self.inside(self.build_frames()[1], position)

    # ------------------------------------------------------------------ coordenadas
    def build_grid(self):
        """Esquina superior izquierda y lado de celda en píxeles."""
        (x, y, w, h), *_ = self.build_frames()
        available_w, available_h = w - 36, h - 60 - 52
        cell = max(4.0, min(available_w / COLUMNS, available_h / ROWS))
        return x + 18 + (available_w - cell * COLUMNS) / 2, y + 60 + (available_h - cell * ROWS) / 2, cell

    def build_cell_at(self, position):
        left, top, cell = self.build_grid()
        column = floor((position[0] - left) / cell)
        row = ROWS - 1 - floor((position[1] - top) / cell)
        return column, row

    def in_build_board(self, position) -> bool:
        return inside_grid(self.build_cell_at(position))

    def build_to_screen(self, point):
        left, top, cell = self.build_grid()
        x, z = point
        return left + (x - ORIGIN_X) / CELL * cell, top + (ROWS - (z - ORIGIN_Z) / CELL) * cell

    def _cells_rect(self, cell, size):
        """Rectángulo de pantalla de un bloque de celdas (esquina de menor X y Z)."""
        left, top, px = self.build_grid()
        (column, row), (width, depth) = cell, size
        return left + column * px, top + (ROWS - row - depth) * px, width * px, depth * px

    @staticmethod
    def build_anchor(kind: str, rotation: int, cell):
        """Esquina del objeto para que el cursor quede en su centro."""
        width, depth = footprint_size(kind, rotation)
        return cell[0] - (width - 1) // 2, cell[1] - (depth - 1) // 2

    def build_ghost(self, park: ParkModel):
        """(tipo, esquina, giro, válido) de lo que se colocaría o movería bajo el cursor."""
        if self.build_mouse is None or not self.in_build_board(self.build_mouse):
            return None
        cell = self.build_cell_at(self.build_mouse)
        layout = park.layout
        if self.build_drag:
            ident, (dc, dr) = self.build_drag
            item = layout.get(ident)
            if item is None:
                return None
            anchor = (cell[0] - dc, cell[1] - dr)
            return item.kind, anchor, item.rotation, layout.check(item.kind, anchor, item.rotation, ident) is None
        if self.build_tool == "select":
            return None
        anchor = self.build_anchor(self.build_tool, self.build_rotation, cell)
        return (self.build_tool, anchor, self.build_rotation,
                layout.check(self.build_tool, anchor, self.build_rotation) is None)

    # ------------------------------------------------------------------ botones
    def _build_file_buttons(self):
        (x, y, w, _), *_ = self.build_frames()
        right = x + w - 12
        for action, label in (("build_example", "Ejemplo"), ("build_clear", "Vaciar"), ("build_load", "Cargar"),
                              ("build_save", "Guardar")):
            width = self._font(13, "strong").size(label)[0] + 26
            right -= width
            yield action, (right, y + 9, width, 28), label
            right -= 6

    def _build_tool_buttons(self):
        _, _, (x, y, w, h), _ = self.build_frames()
        columns = 3
        rows = -(-len(TOOLS) // columns)
        button_w = (w - 32 - (columns - 1) * 6) / columns
        button_h = max(22, min(32, (h - 44 - (rows - 1) * 6) / rows))
        for index, (tool, label) in enumerate(TOOLS):
            row, column = divmod(index, columns)
            yield tool, (x + 16 + column * (button_w + 6), y + 38 + row * (button_h + 6), button_w, button_h), label

    def _build_item_buttons(self, park: ParkModel):
        item = park.layout.get(self.build_selected) if self.build_selected else None
        if item is None or CATALOG[item.kind].fixed:
            return
        _, _, _, (x, y, w, h) = self.build_frames()
        buttons = [("build_remove", "Borrar", "Supr")]
        if item.kind != "visitor":
            buttons.insert(0, ("build_rotate", "Girar", "R"))
        if item.kind in RIDE_PAGES:
            buttons.append(("build_edit", "Editar", "E"))
        bx = x + 16
        for action, label, key in buttons:
            width = self._font(13, "strong").size(label)[0] + 30 + max(18, self._font(11).size(key)[0] + 10)
            yield action, (bx, y + h - 44, width, 30), label, key
            bx += width + 6

    def build_action_at(self, park: ParkModel, position) -> str | None:
        for action, bounds, _ in self._build_file_buttons():
            if self.inside(bounds, position):
                return action
        for tool, bounds, _ in self._build_tool_buttons():
            if self.inside(bounds, position):
                return f"build_tool:{tool}"
        for action, bounds, _, _ in self._build_item_buttons(park):
            if self.inside(bounds, position):
                return action
        return None

    # ------------------------------------------------------------------ plano
    def _build_item(self, item, selected: bool) -> None:
        x, y, w, h = self._cells_rect(item.cell, item.size)
        color = KIND_COLORS[item.kind]
        _, _, px = self.build_grid()
        if item.kind == "path":
            self.rect(x, y, w, h, color)
        elif item.kind in ("tree", "lamp", "visitor"):
            radius = px * {"tree": 0.42, "lamp": 0.22, "visitor": 0.35}[item.kind]
            self._disc((x + w / 2, y + h / 2), radius, color, 14)
        else:
            inset = max(1.0, px * 0.08)
            self.rounded_rect(x + inset, y + inset, w - 2 * inset, h - 2 * inset, min(6, px * 0.4), color)
            label = CATALOG[item.kind].name
            if self._font(11, "strong").size(label)[0] < w - 8 and h > 18:
                text_color = ON_DARK if item.kind in ("entrance", "coaster", "wheel", "lamp") else TEXT
                self.text(label, x + (w - self._font(11, "strong").size(label)[0]) / 2,
                          y + (h - 15) / 2, 11, text_color, role="strong")
        if selected:
            self.rounded_outline(x - 2, y - 2, w + 4, h + 4, 4, ORANGE_DARK, 2.5)

    def _build_board(self, park: ParkModel) -> None:
        board, *_ = self.build_frames()
        x, y, w, h = board
        self._panel(board, "Plano del parque · vista superior" if w > 680 else "Plano del parque")
        for action, bounds, label in self._build_file_buttons():
            self.button(bounds, label)
        left, top, px = self.build_grid()
        self.rect(left, top, px * COLUMNS, px * ROWS, GRASS_2D)
        if px >= 7:
            for column in range(COLUMNS + 1):
                alpha = 0.16 if column % 5 else 0.30
                self.rect(left + column * px, top, 1, px * ROWS, (*NAVY[:3], alpha))
            for row in range(ROWS + 1):
                alpha = 0.16 if row % 5 else 0.30
                self.rect(left, top + row * px, px * COLUMNS, 1, (*NAVY[:3], alpha))
        layout = park.layout
        for kind_pass in (("path",), None):
            for item in layout.items:
                if (kind_pass is None) == (item.kind == "path"):
                    continue
                self._build_item(item, item.ident == self.build_selected)
        for visitor in layout.visitors.values():
            self._build_item(visitor, visitor.ident == self.build_selected)
        hull = layout.fence_hull()
        if len(hull) >= 3:
            self.line2([self.build_to_screen(point) for point in hull], BLUE_DARK, 2.0, closed=True)
        ghost = self.build_ghost(park)
        if ghost:
            kind, anchor, rotation, valid = ghost
            for cell in footprint_cells(kind, anchor, rotation):
                if inside_grid(cell):
                    self.rect(*self._cells_rect(cell, (1, 1)), VALID if valid else INVALID)
            gx, gy, gw, gh = self._cells_rect(anchor, footprint_size(kind, rotation))
            self.rounded_outline(gx, gy, gw, gh, 3, (0.12, 0.45, 0.24, 1) if valid else RED, 2.0)
        text, error = self.build_message
        if not text:
            text = self._build_hint()
        self.text_wrapped(text, x + 18, y + h - 42, w - 36, 12, RED if error else TEXT_MUTED, 16, 2)

    def _build_hint(self) -> str:
        if self.build_tool == "select":
            return ("Elige un objeto del catálogo y haz clic en el plano para colocarlo   ·   arrastra para "
                    "moverlo   ·   clic derecho lo borra")
        if self.build_tool == "path":
            return "Haz clic y arrastra para pintar el camino   ·   clic derecho y arrastra lo borra   ·   Esc termina"
        if self.build_tool == "visitor":
            return "Haz clic en un camino para colocar a una persona. Caminará por las celdas conectadas."
        return f"Clic para colocar {CATALOG[self.build_tool].name.lower()}   ·   R lo gira   ·   Esc termina"

    # ------------------------------------------------------------------ paneles
    def _build_catalog(self, park: ParkModel) -> None:
        _, _, rect, _ = self.build_frames()
        self._panel(rect, "Catálogo")
        for tool, bounds, label in self._build_tool_buttons():
            taken = tool != "select" and CATALOG[tool].unique and park.layout.has(tool)
            self.button(bounds, label, active=tool == self.build_tool, enabled=not taken, size=12)

    def _build_details(self, park: ParkModel) -> None:
        _, _, _, rect = self.build_frames()
        x, y, w, h = rect
        item = park.layout.get(self.build_selected) if self.build_selected else None
        if item is None:
            layout = park.layout
            self._panel(rect, "Tu parque")
            built = sum(1 for item in layout.items if item.kind not in ("entrance", "path"))
            paths = layout.count("path")
            rides = [CATALOG[kind].name for kind in ("coaster", "wheel", "carousel") if layout.has(kind)]
            lines = (
                (f"{built} objetos · {paths} m de camino · {len(layout.visitors)} visitantes", TEXT),
                ("Atracciones: " + (", ".join(rides) if rides else "ninguna todavía"), TEXT),
                ("El cerco azul rodea automáticamente todo lo construido (envolvente convexa de Graham).",
                 TEXT_MUTED),
            )
            line_y = y + 38
            for text, color in lines:
                line_y = self.text_wrapped(text, x + 18, line_y, w - 36, 13, color, 18, 2) + 4
            return
        width, depth = item.size
        cx, cz = item.center()
        self._panel(rect, CATALOG[item.kind].name)
        if item.kind == "visitor":
            self.text_wrapped("Arrastra la persona a otra celda de camino para cambiar su punto de partida.",
                              x + 18, y + 36, w - 36, 12, TEXT, 16, 3)
            for _, bounds, label, key in self._build_item_buttons(park):
                self.button(bounds, label, key)
            return
        self.text(f"Centro ({cx:.1f}, {cz:.1f}) m · giro {item.angle:.0f}° · {width} × {depth} m",
                  x + 18, y + 36, 12, TEXT_MUTED)
        if not CATALOG[item.kind].fixed:
            matrix_x, matrix_y = x + 18, y + 60
            self.text("M = T(centro) · R(θ)", matrix_x, matrix_y, 12, BLUE_DARK, role="strong")
            column = 48
            grid_x, grid_y = matrix_x + 150, matrix_y
            if grid_x + 3 * column + 10 > x + w:
                grid_x, grid_y = matrix_x, matrix_y + 20
            if grid_y + 52 < y + h - 48:
                self.rect(grid_x, grid_y + 2, 1.5, 3 * 16 + 2, NAVY)
                self.rect(grid_x + 3 * column + 6, grid_y + 2, 1.5, 3 * 16 + 2, NAVY)
                for row, values in enumerate(item.matrix()):
                    for col, value in enumerate(values):
                        label = _matrix_text(value)
                        self.text(label, grid_x + 8 + col * column + column - 12 - self._font(12).size(label)[0],
                                  grid_y + 3 + row * 16, 12, ORANGE_DARK if col == 2 and row < 2 else TEXT)
        else:
            self.text_wrapped("La entrada está fija frente a la portada del parque.", x + 18, y + 60, w - 36, 12, TEXT)
        for action, bounds, label, key in self._build_item_buttons(park):
            self.button(bounds, label, key)

    # ------------------------------------------------------------------ página
    def render_build_editor(self, park: ParkModel) -> None:
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self._page_header("build", "Constructor del parque",
                          "Coloca atracciones y decoración. Pinta caminos para tus visitantes.")
        self._build_board(park)
        self._build_catalog(park)
        self._build_details(park)
        self._overlay_end()

        item = park.layout.get(self.build_selected) if self.build_selected else None
        camera = dict(self.build_preview_camera)
        if item is not None:
            cx, cz = item.center()
            target = (cx, 1.0, cz)
            camera["distance"] = min(camera["distance"], 10.0 + 1.2 * max(item.size))
        else:
            target = (0.0, 1.0, -3.0)

        self._preview_scene(park, target, camera, lambda: self.draw_rides(park), self.build_frames())
        self._overlay_begin()
        caption = f"Seleccionado: {CATALOG[item.kind].name}" if item else "Vista general del parque"
        self._preview_frame(caption, self.build_frames())
        self._overlay_end()
