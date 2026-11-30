"""Navegación, panel del parque y página de ayuda."""

from __future__ import annotations

from math import cos, pi, sin

INK = (0.062, 0.100, 0.099, 1)
DEEP = (0.043, 0.075, 0.074, 1)
PANEL = (0.082, 0.131, 0.124, 1)
TILE = (0.112, 0.174, 0.157, 1)
LINE = (0.176, 0.252, 0.223, 1)
PAPER = (0.950, 0.942, 0.875, 1)
MUTED = (0.714, 0.790, 0.746, 1)
DIM = (0.42, 0.50, 0.47, 1)
MINT = (0.617, 0.815, 0.699, 1)
GOLD = (0.947, 0.767, 0.461, 1)
CORAL = (0.952, 0.595, 0.470, 1)

# Páginas de la barra superior: (vista, título, tecla).
NAVIGATION = (
    ("park", "Parque", "P"),
    ("coaster", "Montaña rusa", ""),
    ("wheel", "Rueda", ""),
    ("carousel", "Carrusel", ""),
    ("plan", "Plano", ""),
    ("help", "Ayuda", "H"),
)

RIDES = (
    ("Montaña rusa", "B-spline y conservación de la energía", CORAL, "coaster"),
    ("Rueda panorámica", "Cabinas suspendidas en jerarquía", MINT, "wheel"),
    ("Carrusel", "Techo de revolución y caballos", GOLD, "carousel"),
)
# Atracción → vista de su editor. Las demás se agregan cuando su editor exista.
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


class InterfaceMixin:
    """Controles visibles con las mismas áreas activas que usa el mouse."""

    header_height = 74
    footer_height = 48

    @property
    def scene_width(self) -> int:
        return self.width - (288 if self.width >= 1080 else 256)

    # ------------------------------------------------------------------ navegación
    def _navigation_items(self):
        widths = [self._font(15).size(label)[0] + (42 if key else 24) for _, label, key in NAVIGATION]
        x = max(300, (self.width - sum(widths) - 6 * (len(widths) - 1)) / 2)
        for (action, label, key), width in zip(NAVIGATION, widths):
            yield action, label, key, (x, 19, width, 36)
            x += width + 6

    def _navigation(self, active):
        self.rect(0, 0, self.width, self.header_height, DEEP)
        self.rect(0, self.header_height - 1, self.width, 1, LINE)
        self.rect(24, 21, 32, 32, TILE)
        self.line2([(29, 44), (36, 32), (42, 40), (49, 28)], GOLD, 2)
        self.line2([(29, 48), (50, 48)], MINT, 1)
        self.text("Mirador del Valle", 68, 13, 23, PAPER)
        self.text("Parque Visual 3D", 69, 43, 13, MUTED)
        for action, label, key, (x, y, w, h) in self._navigation_items():
            if action == active:
                self.rect(x, y, w, h, TILE)
                self.rect(x, y + h - 2, w, 2, MINT)
            self.text(label, x + 12, y + 9, 15, PAPER if action == active else MUTED)
            if key:
                self.text(key, x + w - 20, y + 11, 12, MINT)
        if self.width >= 1180:
            self.text("Computación Visual", self.width - 165, 28, 15, MUTED)

    def _outline(self, x, y, w, h, color=LINE):
        self.rect(x, y, w, 1, color)
        self.rect(x, y + h - 1, w, 1, color)
        self.rect(x, y, 1, h, color)
        self.rect(x + w - 1, y, 1, h, color)

    def button(self, bounds, label, key="", active=False, enabled=True, accent=MINT, size=13):
        x, y, w, h = bounds
        self.rect(x, y, w, h, TILE if active else PANEL)
        self._outline(x, y, w, h, accent if active else LINE)
        color = PAPER if enabled else DIM
        label_width = self._font(size).size(label)[0]
        if key:
            self.text(label, x + 9, y + (h - size - 5) / 2, size, color)
            self.text(key, x + w - 9 - self._font(12).size(key)[0], y + (h - 17) / 2, 12, accent if enabled else DIM)
        else:
            self.text(label, x + (w - label_width) / 2, y + (h - size - 5) / 2, size, color)

    # ------------------------------------------------------------------ página Parque
    def _park_items(self, rider_camera=False):
        left, width = self.scene_width + 16, self.width - self.scene_width - 32
        if self.selected_ride is not None or rider_camera:
            yield "overview", (left + width - 100, 92, 100, 26)
        for index in range(len(RIDES)):
            y = 128 + index * 94
            yield f"ride{index}", (left, y, width, 48)
            third = (width - 20 - 12) / 3
            for column, name in enumerate(("ride", "board", "edit")):
                yield f"{name}{index}", (left + 10 + column * (third + 6), y + 52, third, 24)
        half = (width - 8) / 2
        for index, (action, *_rest) in enumerate(VIEW_TOGGLES):
            yield action, (left + index % 2 * (half + 8), 442 + index // 2 * 42, half, 34)
        footer = self.height - self.footer_height
        right = self.width - 16
        yield "faster", (right - 30, footer + 9, 30, 30)
        yield "slower", (right - 30 - 64 - 30, footer + 9, 30, 30)
        yield "pause", (right - 30 - 64 - 30 - 10 - 100, footer + 9, 100, 30)

    def action_at(self, position, view, rider_camera=False):
        items = [(name, bounds) for name, _, _, bounds in self._navigation_items()]
        if view == "park":
            items += list(self._park_items(rider_camera))
        x, y = position
        return next((name for name, (left, top, width, height) in items
                     if left <= x < left + width and top <= y < top + height), None)

    def _ride_icon(self, kind, x, y, color):
        if kind == "wheel":
            rim = [(x + 10 * cos(i * pi / 12), y + 10 * sin(i * pi / 12)) for i in range(24)]
            self.line2(rim, color, 1.4, closed=True)
            for i in range(0, 24, 4):
                self.line2([(x, y), rim[i]], color, 1)
        elif kind == "carousel":
            self.line2([(x - 11, y - 1), (x, y - 9), (x + 11, y - 1),
                        (x - 11, y - 1)], color, 1.5)
            self.line2([(x, y - 1), (x, y + 8)], color, 1.5)
            self.line2([(x - 9, y + 8), (x + 9, y + 8)], color, 1.5)
        else:
            self.line2([(x - 11, y + 6), (x - 7, y - 4), (x - 3, y - 7),
                        (x + 3, y + 4), (x + 7, y + 4), (x + 11, y - 2)], color, 1.7)
            self.line2([(x - 7, y - 4), (x - 7, y + 8)], color)
            self.line2([(x, y), (x, y + 8)], color)

    def _rider_caption(self, park) -> str:
        ride = self.onboard_ride
        if ride == 0:
            _, height, _ = park.track_position(park.ride_progress)
            speed = park.current_speed
            return f"Primer vagón   ·   {speed:.1f} m/s ({speed * 3.6:.0f} km/h)   ·   altura {height:.1f} m"
        seat_label = "Cabina" if ride == 1 else "Caballo"
        return f"{seat_label} {self.onboard_seat(park) + 1:02d} / {self.seat_count(park)}"

    def _draw_park_hud(self, park, rider_camera):
        self._overlay_begin()
        self._navigation("park")
        panel_x = self.scene_width
        self.rect(panel_x, self.header_height, self.width - panel_x, self.height - self.header_height, INK)
        self.rect(panel_x, self.header_height, 1, self.height - self.header_height, LINE)
        self.text("Atracciones", panel_x + 16, 92, 20, PAPER)
        riding = self.onboard_ride if rider_camera else None
        labels = {"overview": "‹ Vista general"}
        for action, bounds in self._park_items(rider_camera):
            x, y, w, h = bounds
            kind, index = action.rstrip("012"), action[-1]
            if action == "overview":
                self.button(bounds, labels[action], size=12)
            elif kind == "ride" and h == 48:
                ride = int(index)
                name, detail, color, icon = RIDES[ride]
                active = self.selected_ride == ride or riding == ride
                self.rect(x, y, w, 84, TILE if active else PANEL)
                self._outline(x, y, w, 84, color if active else LINE)
                self._ride_icon(icon, x + 22, y + 24, color)
                self.text(name, x + 42, y + 7, 16, PAPER)
                self.text_wrapped(detail, x + 42, y + 28, w - 52, 12, MUTED, max_lines=1)
                self.text(str(ride + 1), x + w - 17, y + 9, 11, color)
            elif kind == "ride":
                self.button(bounds, "Ver", size=12)
            elif kind == "board":
                ride = int(index)
                on_board = riding == ride
                self.button(bounds, "Bajar" if on_board else "Subir", active=on_board, size=12)
            elif kind == "edit":
                ride = int(index)
                available = ride in RIDE_EDITORS
                self.button(bounds, "Editar" if available else "Pronto", enabled=available, size=12)
        self.text("Vista", panel_x + 16, 412, 20, PAPER)
        for action, attribute, on_label, off_label, key in VIEW_TOGGLES:
            bounds = dict(self._park_items(rider_camera))[action]
            value = getattr(self, attribute)
            if action == "projection" and rider_camera:
                value = True
            changed = value != TOGGLE_DEFAULTS[attribute]
            self.button(bounds, on_label if value else off_label, key, active=changed, accent=GOLD, size=12)

        footer = self.height - self.footer_height
        self.rect(0, footer, self.width, self.footer_height, DEEP)
        self.rect(0, footer, self.width, 1, LINE)
        if rider_camera:
            caption = self._rider_caption(park)
            width = self._font(14).size(caption)[0] + 26
            self.rect(18, footer - 50, width, 34, DEEP)
            self.text(caption, 31, footer - 42, 14, PAPER)
            seat_hint = "   ·   Tab cambia de asiento" if self.onboard_ride else ""
            hint = f"Arrastra para mirar   ·   C o Esc para bajar{seat_hint}   ·   F11 pantalla completa"
        else:
            hint = "Arrastra para orbitar   ·   Rueda para acercar   ·   C para subir   ·   F11 pantalla completa"
        self.text(hint, 23, footer + 14, 14, MUTED)
        items = dict(self._park_items(rider_camera))
        self.button(items["pause"], "Reanudar" if park.paused else "Pausar",
                    active=park.paused, accent=GOLD, size=13)
        self.button(items["slower"], "−", size=15)
        self.button(items["faster"], "+", size=15)
        fx, fy, _, _ = items["slower"]
        scale = f"{park.time_scale:.2g} ×"
        self.text(scale, fx + 30 + (64 - self._font(15).size(scale)[0]) / 2, fy + 5, 15, PAPER)
        self._overlay_end()

    # ------------------------------------------------------------------ página Ayuda
    def render_help(self):
        self._begin_panel("help")
        self.text("Cómo usar el parque", 32, 96, 30, PAPER)
        self.text("Recorre el parque, súbete a las atracciones y modifícalas en su editor.", 33, 138, 16, MUTED)
        groups = (
            ("Parque", (
                ("Arrastrar", "Orbitar la cámara"),
                ("Rueda del mouse", "Acercar o alejar"),
                ("1 · 2 · 3", "Ver una atracción"),
                ("Inicio", "Volver a la vista general"),
                ("Espacio", "Pausar la simulación"),
                ("− / +", "Cambiar la velocidad de la simulación"),
            )),
            ("Subirse a una atracción", (
                ("C o «Subir»", "Subir a la atracción elegida"),
                ("Arrastrar", "Mirar alrededor"),
                ("Tab", "Cambiar de cabina o de caballo"),
                ("C o Esc", "Bajar"),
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
            ("Editores (E abre el de la atracción elegida)", (
                ("Montaña rusa", "Arrastra puntos; clic en el riel agrega, clic derecho quita"),
                ("", "Rueda del mouse o [ ] cambia la altura del punto"),
                ("Rueda", "Botones − / + cambian radio, cabinas y velocidad"),
                ("", "Clic en una cabina o Tab muestra su matriz"),
                ("Carrusel", "Arrastra P0 – P3 del techo; rueda o [ ] mueve t"),
                ("Plano", "Arrastra postes y parterres; [ ] gira y − / + escala"),
                ("C · R · Esc", "Probar · restaurar · volver al parque"),
            )),
        )
        w = (self.width - 76) / 2
        h = (self.height - 236) / 2
        for index, (title, rows) in enumerate(groups):
            x, y = 32 + index % 2 * (w + 12), 176 + index // 2 * (h + 12)
            self.rect(x, y, w, h, PANEL)
            self._outline(x, y, w, h)
            self.text(title, x + 17, y + 12, 19, MINT)
            key_width = max(self._font(14).size(key)[0] for key, _ in rows) + 24
            row_height = min(26, (h - 52) / len(rows))
            for row, (key, detail) in enumerate(rows):
                self.text(key, x + 17, y + 48 + row_height * row, 14, GOLD)
                self.text(detail, x + 17 + key_width, y + 48 + row_height * row, 14, PAPER)
        self.text(f"OpenGL {self.gl_version}  ·  {self.gl_device}", 33, self.height - 40, 12, DIM)
        self._overlay_end()

    def _begin_panel(self, view):
        from OpenGL.GL import GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, glClear

        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._overlay_begin()
        self.rect(0, 0, self.width, self.height, INK)
        self._navigation(view)
