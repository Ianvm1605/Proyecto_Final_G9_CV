"""Navegación, componentes de la interfaz, panel del parque y página de ayuda."""

from __future__ import annotations

from math import cos, pi, radians, sin

import pygame
from OpenGL.GL import GL_POLYGON, glBegin, glColor4f, glEnd, glVertex2f

from park3d.rendering.theme import (
    BG, BLUE, BLUE_DARK, BLUE_SOFT, BORDER, BORDER_STRONG, BUTTON_RADIUS, CORAL, HEADER, HEADER_ACTIVE, NAVY,
    ON_DARK, ON_DARK_MUTED, ORANGE, ORANGE_DARK, ORANGE_SOFT, OVERLAY, RADIUS, RIDE_COLORS, SURFACE, SURFACE_ALT,
    TEXT, TEXT_FAINT, TEXT_MUTED,
)

# Nombres usados por los editores (semántica del tema claro).
PAPER, MUTED, DIM = TEXT, TEXT_MUTED, TEXT_FAINT
MINT, GOLD, LINE, PANEL, TILE, DEEP, INK = BLUE, ORANGE, BORDER, SURFACE, BLUE_SOFT, OVERLAY, NAVY

# Páginas de la barra superior: (vista, título, tecla).
NAVIGATION = (
    ("park", "Parque", "P"),
    ("coaster", "Montaña rusa", ""),
    ("wheel", "Rueda", ""),
    ("carousel", "Carrusel", ""),
    ("build", "Constructor", ""),
    ("help", "Ayuda", "H"),
)

RIDES = (
    ("Montaña rusa", "B-spline y conservación de la energía", RIDE_COLORS[0], "coaster"),
    ("Rueda panorámica", "Cabinas suspendidas en jerarquía", RIDE_COLORS[1], "wheel"),
    ("Carrusel", "Techo de revolución y caballos", RIDE_COLORS[2], "carousel"),
)
RIDE_EDITORS = {0: "coaster", 1: "wheel", 2: "carousel"}

VIEW_TOGGLES = (
    # acción, atributo del renderizador, texto activo, texto inactivo, tecla
    ("lighting", "day_mode", "Día", "Noche", "L"),
    ("projection", "perspective", "Perspectiva", "Ortográfica", "O"),
    ("texture", "show_texture", "Texturas", "Color plano", "T"),
    ("mesh", "wireframe", "Malla", "Sólidos", "M"),
    ("depth", "depth_test", "Z-buffer", "Sin Z-buffer", "Z"),
    ("shade", "smooth_shading", "Gouraud", "Plano", "G"),
)
# Valor por defecto de cada interruptor; se resalta cuando el usuario lo cambia.
TOGGLE_DEFAULTS = {"day_mode": True, "perspective": True, "show_texture": True, "wireframe": False,
                   "depth_test": True, "smooth_shading": True}

CARD_TOP, CARD_HEIGHT, CARD_GAP = 108, 94, 10
VIEW_TOP = CARD_TOP + 3 * (CARD_HEIGHT + CARD_GAP) + 34


def _soft(accent):
    return ORANGE_SOFT if accent in (ORANGE, ORANGE_DARK, CORAL) else BLUE_SOFT


def _strong(accent):
    return ORANGE_DARK if accent in (ORANGE, ORANGE_DARK, CORAL) else BLUE_DARK


class InterfaceMixin:
    """Componentes visibles con las mismas áreas activas que usa el mouse."""

    header_height = 64
    footer_height = 52

    @property
    def scene_width(self) -> int:
        return self.width - (300 if self.width >= 1080 else 264)

    # ------------------------------------------------------------------ componentes
    def _corner_points(self, x, y, w, h, radius):
        r = max(0.0, min(radius, w / 2, h / 2))
        points = []
        for cx, cy, start in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                              (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(7):
                angle = radians(start + 90 * i / 6)
                points.append((cx + r * cos(angle), cy + r * sin(angle)))
        return points

    def rounded_rect(self, x, y, w, h, radius, color) -> None:
        glColor4f(*color)
        glBegin(GL_POLYGON)
        for point in self._corner_points(x, y, w, h, radius):
            glVertex2f(*point)
        glEnd()

    def rounded_outline(self, x, y, w, h, radius, color, width=1.0) -> None:
        self.line2(self._corner_points(x + 0.5, y + 0.5, w - 1, h - 1, radius), color, width, closed=True)

    def card(self, x, y, w, h, fill=SURFACE, border=BORDER, radius=RADIUS, shadow=True) -> None:
        if shadow:
            self.rounded_rect(x, y + 2, w, h, radius, (*NAVY[:3], 0.05))
        self.rounded_rect(x, y, w, h, radius, fill)
        self.rounded_outline(x, y, w, h, radius, border)

    def _outline(self, x, y, w, h, color=BORDER):
        self.rect(x, y, w, 1, color)
        self.rect(x, y + h - 1, w, 1, color)
        self.rect(x, y, 1, h, color)
        self.rect(x + w - 1, y, 1, h, color)

    def hovered(self, bounds) -> bool:
        if not pygame.display.get_init() or not pygame.mouse.get_focused():
            return False
        mx, my = self.logical_position(pygame.mouse.get_pos())
        x, y, w, h = bounds
        return x <= mx < x + w and y <= my < y + h

    def key_badge(self, key, x, y, color=TEXT_MUTED, fill=SURFACE_ALT) -> float:
        width = max(18, self._font(11).size(key)[0] + 10)
        self.rounded_rect(x, y, width, 18, 4, fill)
        self.text(key, x + (width - self._font(11).size(key)[0]) / 2, y + 1, 11, color)
        return width

    def button(self, bounds, label, key="", active=False, enabled=True, accent=BLUE, size=13, style="secondary"):
        """Botón redondeado: secundario, activo (relleno suave del acento) o principal (naranja)."""
        x, y, w, h = bounds
        hover = enabled and self.hovered(bounds)
        if style == "primary" and enabled:
            fill, border, color, key_color = (ORANGE_DARK if hover else ORANGE), None, ON_DARK, ON_DARK
        elif active and enabled:
            fill, border, color, key_color = _soft(accent), accent, _strong(accent), _strong(accent)
        else:
            fill = SURFACE_ALT if hover else SURFACE
            border = BORDER_STRONG if hover else BORDER
            color = TEXT if enabled else TEXT_FAINT
            key_color = TEXT_MUTED
        self.rounded_rect(x, y, w, h, BUTTON_RADIUS, fill)
        if border:
            self.rounded_outline(x, y, w, h, BUTTON_RADIUS, border)
        text_y = y + (h - self._font(size, "strong").get_linesize()) / 2
        if key:
            self.text(label, x + 11, text_y, size, color, role="strong")
            badge_w = max(18, self._font(11).size(key)[0] + 10)
            badge_fill = (*ON_DARK[:3], 0.25) if style == "primary" else (*key_color[:3], 0.10)
            self.key_badge(key, x + w - 8 - badge_w, y + (h - 18) / 2, key_color, badge_fill)
        else:
            self.text(label, x + (w - self._font(size, "strong").size(label)[0]) / 2, text_y, size, color, role="strong")

    def section_label(self, label, x, y, color=TEXT_MUTED) -> None:
        self.text(label.upper(), x, y, 11, color, role="strong")

    def overlay_pill(self, text, x, y, size=13) -> None:
        width = self._font(size).size(text)[0] + 24
        self.rounded_rect(x, y, width, 30, 15, OVERLAY)
        self.text(text, x + 12, y + (30 - self._font(size).get_linesize()) / 2, size, ON_DARK)

    # ------------------------------------------------------------------ barra superior
    def _navigation_items(self):
        widths = [self._font(14).size(label)[0] + (44 if key else 28) for _, label, key in NAVIGATION]
        x = max(330, (self.width - sum(widths) - 4 * (len(widths) - 1)) / 2)
        for (action, label, key), width in zip(NAVIGATION, widths):
            yield action, label, key, (x, 15, width, 34)
            x += width + 4

    def _logo(self, x, y) -> None:
        self.rounded_rect(x, y, 34, 34, 8, ORANGE)
        self.line2([(x + 7, y + 24), (x + 13, y + 12), (x + 19, y + 20), (x + 27, y + 9)], ON_DARK, 2.2)
        self.rect(x + 7, y + 27, 20, 2, (*ON_DARK[:3], 0.7))

    def _navigation(self, active):
        self.rect(0, 0, self.width, self.header_height, HEADER)
        self._logo(22, 15)
        self.text("Mirador del Valle", 66, 12, 20, ON_DARK)
        self.text("Parque Visual 3D", 67, 37, 12, ON_DARK_MUTED)
        for action, label, key, bounds in self._navigation_items():
            x, y, w, h = bounds
            selected = action == active
            hover = self.hovered(bounds)
            if selected or hover:
                self.rounded_rect(x, y, w, h, 6, HEADER_ACTIVE if selected else (*HEADER_ACTIVE[:3], 0.6))
            if selected:
                self.rounded_rect(x + 12, self.header_height - 3, w - 24, 3, 1.5, ORANGE)
            text_y = y + (h - self._font(14).get_linesize()) / 2
            self.text(label, x + 14, text_y, 14, ON_DARK if selected or hover else ON_DARK_MUTED)
            if key:
                self.text(key, x + w - 22, text_y + 2, 11, ON_DARK_MUTED)
        if self.width >= 1200:
            label = "Computación Visual · 2026"
            self.text(label, self.width - 22 - self._font(12).size(label)[0], 25, 12, ON_DARK_MUTED)

    # ------------------------------------------------------------------ página Parque
    def _park_items(self, rider_camera=False):
        left, width = self.scene_width + 18, self.width - self.scene_width - 36
        if self.selected_ride is not None or rider_camera:
            yield "overview", (left + width - 110, CARD_TOP - 32, 110, 24)
        for index in range(len(RIDES)):
            y = CARD_TOP + index * (CARD_HEIGHT + CARD_GAP)
            yield f"ride{index}", (left, y, width, 52)
            third = (width - 24 - 12) / 3
            for column, name in enumerate(("ride", "board", "edit")):
                yield f"{name}{index}", (left + 12 + column * (third + 6), y + 56, third, 28)
        half = (width - 8) / 2
        for index, (action, *_rest) in enumerate(VIEW_TOGGLES):
            yield action, (left + index % 2 * (half + 8), VIEW_TOP + 24 + index // 2 * 40, half, 32)
        footer = self.height - self.footer_height
        right = self.width - 18
        yield "faster", (right - 32, footer + 10, 32, 32)
        yield "slower", (right - 32 - 60 - 32, footer + 10, 32, 32)
        yield "pause", (right - 32 - 60 - 32 - 12 - 104, footer + 10, 104, 32)

    def action_at(self, position, view, rider_camera=False):
        items = [(name, bounds) for name, _, _, bounds in self._navigation_items()]
        if view == "park":
            items += list(self._park_items(rider_camera))
        x, y = position
        return next((name for name, (left, top, width, height) in items
                     if left <= x < left + width and top <= y < top + height), None)

    def _ride_icon(self, kind, x, y, color):
        if kind == "wheel":
            rim = [(x + 9 * cos(i * pi / 12), y + 9 * sin(i * pi / 12)) for i in range(24)]
            self.line2(rim, color, 1.6, closed=True)
            for i in range(0, 24, 4):
                self.line2([(x, y), rim[i]], color, 1.2)
        elif kind == "carousel":
            self.line2([(x - 10, y - 1), (x, y - 9), (x + 10, y - 1), (x - 10, y - 1)], color, 1.7)
            self.line2([(x, y - 1), (x, y + 8)], color, 1.7)
            self.line2([(x - 8, y + 8), (x + 8, y + 8)], color, 1.7)
        else:
            self.line2([(x - 10, y + 6), (x - 6, y - 4), (x - 2, y - 7),
                        (x + 3, y + 4), (x + 6, y + 4), (x + 10, y - 2)], color, 1.9)
            self.line2([(x - 6, y - 4), (x - 6, y + 8)], color, 1.2)
            self.line2([(x, y), (x, y + 8)], color, 1.2)

    def _rider_caption(self, park) -> str:
        ride = self.onboard_ride
        if ride == 0:
            _, height, _ = park.track_position(park.ride_progress)
            speed = park.current_speed
            return f"Primer vagón   ·   {speed:.1f} m/s ({speed * 3.6:.0f} km/h)   ·   altura {height:.1f} m"
        seat_label = "Cabina" if ride == 1 else "Caballo"
        return f"{seat_label} {self.onboard_seat(park) + 1:02d} de {self.seat_count(park)}"

    def _draw_park_hud(self, park, rider_camera):
        self._overlay_begin()
        self._navigation("park")
        panel_x = self.scene_width
        self.rect(panel_x, self.header_height, self.width - panel_x, self.height - self.header_height, SURFACE)
        self.rect(panel_x, self.header_height, 1, self.height - self.header_height, BORDER)
        left = panel_x + 18
        self.section_label("Atracciones", left, CARD_TOP - 26)
        riding = self.onboard_ride if rider_camera else None
        items = dict(self._park_items(rider_camera))
        if "overview" in items:
            self.button(items["overview"], "‹ Vista general", size=12)
        width = self.width - panel_x - 36
        for ride, (name, detail, color, icon) in enumerate(RIDES):
            x, y, w = left, CARD_TOP + ride * (CARD_HEIGHT + CARD_GAP), width
            active = self.selected_ride == ride or riding == ride
            self.card(x, y, w, CARD_HEIGHT, BLUE_SOFT if active else SURFACE, BLUE if active else BORDER, shadow=not active)
            self.rounded_rect(x + 12, y + 12, 34, 34, 17, (*color[:3], 0.14))
            self._ride_icon(icon, x + 29, y + 29, color)
            placed = park.ride_placed(ride)
            self.text(name, x + 56, y + 10, 15, TEXT if placed else TEXT_MUTED)
            if not placed:
                detail = "No está en el parque: colócala en el Constructor"
            self.text_wrapped(detail, x + 56, y + 31, w - 66, 12, TEXT_MUTED, max_lines=1)
            self.text(str(ride + 1), x + w - 18, y + 10, 11, TEXT_FAINT)
            on_board = riding == ride
            self.button(items[f"ride{ride}"], "Ver", enabled=placed, size=12)
            self.button(items[f"board{ride}"], "Bajar" if on_board else "Subir", enabled=placed, size=12,
                        style="primary" if active and placed else "secondary")
            available = ride in RIDE_EDITORS
            self.button(items[f"edit{ride}"], "Editar" if available else "Pronto", enabled=available, size=12)
        self.section_label("Vista", left, VIEW_TOP)
        for action, attribute, on_label, off_label, key in VIEW_TOGGLES:
            value = getattr(self, attribute)
            if action == "projection" and rider_camera:
                value = True
            changed = value != TOGGLE_DEFAULTS[attribute]
            self.button(items[action], on_label if value else off_label, key, active=changed, accent=ORANGE, size=12)

        footer = self.height - self.footer_height
        self.rect(0, footer, self.width, self.footer_height, SURFACE)
        self.rect(0, footer, self.width, 1, BORDER)
        if rider_camera:
            self.overlay_pill(self._rider_caption(park), 18, footer - 44, 14)
            seat_hint = "   ·   Tab cambia de asiento" if self.onboard_ride else ""
            hint = f"Arrastra para mirar   ·   C o Esc para bajar{seat_hint}   ·   F11 pantalla completa"
        else:
            hint = "Arrastra para orbitar   ·   Rueda para acercar   ·   C para subir   ·   F11 pantalla completa"
        self.text(hint, 22, footer + (self.footer_height - self._font(13).get_linesize()) / 2, 13, TEXT_MUTED)
        self.button(items["pause"], "Reanudar" if park.paused else "Pausar",
                    active=park.paused, accent=ORANGE, size=13)
        self.button(items["slower"], "−", size=15)
        self.button(items["faster"], "+", size=15)
        fx, fy, _, fh = items["slower"]
        scale = f"{park.time_scale:.2g}×"
        self.text(scale, fx + 32 + (60 - self._font(16).size(scale)[0]) / 2,
                  fy + (fh - self._font(16).get_linesize()) / 2, 16, TEXT, role="display")
        self._overlay_end()

    # ------------------------------------------------------------------ página Ayuda
    def render_help(self):
        self._begin_panel("help")
        self.text("Cómo usar el parque", 32, 86, 28, TEXT)
        self.text("Construye tu parque, recórrelo, súbete a las atracciones y modifícalas en su editor.", 33, 122, 14, TEXT_MUTED)
        groups = (
            ("Parque", (
                ("Arrastrar", "Orbitar la cámara"),
                ("Rueda", "Acercar o alejar"),
                ("1 2 3", "Ver una atracción"),
                ("Inicio", "Volver a la vista general"),
                ("Espacio", "Pausar la simulación"),
                ("− +", "Cambiar la velocidad de la simulación"),
            )),
            ("Subirse a una atracción", (
                ("C", "Subir a la atracción elegida (o botón Subir)"),
                ("Arrastrar", "Mirar alrededor"),
                ("Tab", "Cambiar de cabina o de caballo"),
                ("Esc", "Bajar"),
                ("F11", "Pantalla completa"),
            )),
            ("Panel Vista", (
                ("L", "Día o noche: iluminación y sombras"),
                ("O", "Proyección perspectiva u ortográfica"),
                ("T", "Texturas o color plano"),
                ("M", "Sólidos o malla de alambre"),
                ("Z", "Con o sin Z-buffer"),
                ("G", "Sombreado suave (Gouraud) o plano"),
            )),
            ("Editores", (
                ("E", "Abrir el editor de la atracción elegida"),
                ("Montaña rusa", "Arrastra puntos; clic en el riel agrega, clic derecho quita"),
                ("Rueda", "Radio, cabinas y algoritmos; clic en una cabina ve su matriz"),
                ("Carrusel", "Arrastra P0–P3 del techo; rueda del mouse mueve t"),
                ("Constructor", "Elige del catálogo y haz clic; R gira, Supr borra, Ctrl+S guarda"),
                ("Personas", "Elige Persona y haz clic en un camino para añadir un visitante"),
                ("C  R  Esc", "Probar · restaurar · volver al parque"),
            )),
        )
        w = (self.width - 80) / 2
        h = (self.height - 206) / 2
        for index, (title, rows) in enumerate(groups):
            x, y = 32 + index % 2 * (w + 16), 156 + index // 2 * (h + 16)
            self.card(x, y, w, h)
            self.text(title, x + 20, y + 16, 16, BLUE_DARK)
            key_width = max(max(18, self._font(11).size(key)[0] + 10) for key, _ in rows) + 16
            row_height = min(30, (h - 58) / len(rows))
            for row, (key, detail) in enumerate(rows):
                ry = y + 52 + row_height * row
                self.key_badge(key, x + 20, ry + 1, TEXT, BLUE_SOFT)
                self.text(detail, x + 20 + key_width, ry, 13, TEXT)
        self.text(f"OpenGL {self.gl_version}  ·  {self.gl_device}", 33, self.height - 26, 11, TEXT_FAINT)
        self._overlay_end()

    def _begin_panel(self, view):
        from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, glClear

        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self.rect(0, 0, self.width, self.height, BG)
        self._navigation(view)
