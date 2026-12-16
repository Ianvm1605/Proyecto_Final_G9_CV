"""Bucle de aplicación e interacción del Parque Visual 3D."""

from __future__ import annotations

from math import exp, pi
from time import monotonic

import pygame

from park3d.geometry.raster import bresenham_line
from park3d.rendering import Renderer
from park3d.rendering.build_editor import RIDE_PAGES
from park3d.rendering.interface import RIDE_EDITORS
from park3d.rendering.wheel_editor import RESOLUTIONS
from park3d.rendering.renderer import CAMERA_HOME, OVERVIEW_TARGET
from park3d.scene import ParkModel
from park3d.scene.layout import CATALOG, Cell, example_layout, inside_grid
from park3d.scene.park import MAX_TIME_SCALE, MIN_TIME_SCALE, SAVE_PATH

PAGES = ("park", "coaster", "wheel", "carousel", "build", "help")
VIEW_SETTINGS = {
    "lighting": "day_mode", "texture": "show_texture", "projection": "perspective",
    "mesh": "wireframe", "aa": "antialias", "depth": "depth_test", "shade": "smooth_shading",
}
MINUS_KEYS = (pygame.K_LEFTBRACKET, pygame.K_MINUS, pygame.K_KP_MINUS)
PLUS_KEYS = (pygame.K_RIGHTBRACKET, pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS)


class ParkApplication:
    """Coordina modelos, vistas e interacción sin mezclarla con los algoritmos."""

    WINDOW_SIZE = (1360, 820)

    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Parque Visual 3D · Computación Visual")
        desktop_width, desktop_height = pygame.display.get_desktop_sizes()[0]
        size = (min(self.WINDOW_SIZE[0], desktop_width - 48), min(self.WINDOW_SIZE[1], desktop_height - 100))
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_STENCIL_SIZE, 8)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        flags = pygame.DOUBLEBUF | pygame.OPENGL | pygame.RESIZABLE
        try:
            pygame.display.set_mode(size, flags)
        except pygame.error:
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 0)
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 0)
            pygame.display.gl_set_attribute(pygame.GL_STENCIL_SIZE, 0)
            pygame.display.set_mode(size, flags)
        self.clock = pygame.time.Clock()
        self.renderer = Renderer(size)
        self.park = ParkModel()
        self.view = "park"
        self.running = True
        self.rider_camera = False
        self.drag_control: int | None = None      # punto arrastrado en un editor
        self.build_painting = False                # arrastre con la herramienta Camino
        self.build_erasing = False                 # arrastre con clic derecho: borra caminos
        self.build_stroke: Cell | None = None
        self.confirm_pending = ("", 0.0)           # Vaciar y Ejemplo piden un segundo clic
        self.save_path = SAVE_PATH
        self.dragging_camera = False               # órbita del parque o de la vista previa
        self.camera = {**CAMERA_HOME, "target": OVERVIEW_TARGET}
        self.camera_goal = self.camera.copy()

    # ------------------------------------------------------------------ acciones
    def _focus(self, index: int | None) -> None:
        if index is not None and not self.park.ride_placed(index):
            return                          # la atracción no está en el parque
        self.renderer.selected_ride = index
        self.rider_camera = False
        self.renderer.reset_onboard_look()
        if index is None:
            self.camera_goal = {**CAMERA_HOME, "target": OVERVIEW_TARGET}
        else:
            target, yaw, pitch, distance = self.renderer.ride_view(self.park, index)
            self.camera_goal = {"yaw": yaw, "pitch": pitch, "distance": distance, "target": target}

    def _board(self, index: int) -> None:
        """Sube a la atracción o baja si ya se está en ella."""
        if self.rider_camera and self.renderer.onboard_ride == index:
            self.rider_camera = False
        elif not self.park.ride_placed(index):
            return
        else:
            self._focus(index)
            self.rider_camera = True
        self.renderer.reset_onboard_look()

    def _open(self, page: str) -> None:
        self.view = page
        self._release_drags()
        self._drop_missing_ride()
        if page == "park" and self.renderer.selected_ride is not None and not self.rider_camera:
            self._focus(self.renderer.selected_ride)   # pudo moverse: la cámara la vuelve a encuadrar
        if page != "park":
            self.renderer.immersive = False

    def _act(self, action: str) -> None:
        if action in PAGES:
            self._open(action)
        elif action in VIEW_SETTINGS:
            attribute = VIEW_SETTINGS[action]
            if action == "projection" and self.rider_camera:
                self.rider_camera = False
                self.renderer.perspective = False
                return
            setattr(self.renderer, attribute, not getattr(self.renderer, attribute))
        elif action == "camera":
            self._board(self.renderer.onboard_ride)
        elif action == "seat" and self.rider_camera:
            self.renderer.next_onboard_seat(self.park)
        elif action == "immersive":
            self.renderer.immersive = not self.renderer.immersive
        elif action == "pause":
            self.park.paused = not self.park.paused
        elif action in ("slower", "faster"):
            scale = self.park.time_scale + (0.25 if action == "faster" else -0.25)
            self.park.time_scale = min(MAX_TIME_SCALE, max(MIN_TIME_SCALE, scale))
        elif action == "overview":
            self._focus(None)
        elif action.startswith("ride"):
            self._focus(int(action[-1]))
        elif action.startswith("board"):
            self._board(int(action[-1]))
        elif action.startswith("edit"):
            page = RIDE_EDITORS.get(int(action[-1]))
            if page:
                self._open(page)
        # Editor de la montaña rusa
        elif action == "test":
            if not self._test_ride(0):
                return
            self._open("park")
            self._board(0)
        elif action == "reset_track":
            self.park.reset_track()
            self.renderer.coaster_selected = None
        elif action == "remove_point":
            selected = self.renderer.coaster_selected
            if selected is not None and self.park.remove_control_point(selected):
                self.renderer.coaster_selected = None
        elif action.startswith("wheel_"):
            self._wheel_act(action[6:])
        elif action.startswith("car_"):
            self._carousel_act(action[4:])
        elif action.startswith("build_"):
            self._build_act(action[6:])
            self._drop_missing_ride()

    def _drop_missing_ride(self) -> None:
        """Si se borró la atracción elegida (o en la que se iba a bordo), vuelve a la vista general."""
        selected = self.renderer.selected_ride
        if selected is not None and not self.park.ride_placed(selected):
            self.rider_camera = False
            self._focus(None)

    def _test_ride(self, index: int) -> bool:
        """Probar desde un editor: si la atracción no está colocada, lleva al Constructor."""
        if self.park.ride_placed(index):
            return True
        names = ("la montaña rusa", "la rueda", "el carrusel")
        self._open("build")
        self._say(f"Coloca {names[index]} en el parque para probarla.", True)
        return False

    def _wheel_act(self, name: str) -> None:
        park, renderer = self.park, self.renderer
        if name == "test":
            if not self._test_ride(1):
                return
            renderer.onboard_seats[1] = renderer.wheel_selected % park.wheel_gondolas
            self._open("park")
            self._focus(1)
            self.rider_camera = True
        elif name == "reset":
            park.reset_wheel()
        elif name in ("radius-", "radius+"):
            park.set_wheel(radius=park.wheel_radius + (0.2 if name[-1] == "+" else -0.2))
        elif name in ("count-", "count+"):
            park.set_wheel(gondolas=park.wheel_gondolas + (1 if name[-1] == "+" else -1))
        elif name in ("speed-", "speed+"):
            park.set_wheel(speed=park.wheel_speed + (2 if name[-1] == "+" else -2))
        elif name in ("res-", "res+"):
            step = 1 if name[-1] == "+" else -1
            renderer.wheel_resolution = max(0, min(len(RESOLUTIONS) - 1, renderer.wheel_resolution + step))
        elif name == "circle":
            renderer.wheel_circle = 1 - renderer.wheel_circle
        elif name == "line":
            renderer.wheel_line = 1 - renderer.wheel_line
        elif name == "aa":
            renderer.wheel_antialias = not renderer.wheel_antialias
        elif name in ("prev", "next"):
            step = 1 if name == "next" else -1
            renderer.wheel_selected = (renderer.wheel_selected % park.wheel_gondolas + step) % park.wheel_gondolas

    def _carousel_act(self, name: str) -> None:
        park, renderer = self.park, self.renderer
        sign = 1 if name.endswith("+") else -1
        if name == "test":
            if not self._test_ride(2):
                return
            self._open("park")
            self._focus(2)
            self.rider_camera = True
        elif name == "reset":
            park.reset_carousel()
            renderer.carousel_selected = None
        elif name[:-1] == "horses":
            park.set_carousel(horses=park.carousel_horses + sign)
        elif name[:-1] == "speed":
            park.set_carousel(speed=park.carousel_speed + 6 * sign)
        elif name[:-1] == "sectors":
            park.set_carousel(sectors=park.carousel_sectors + 2 * sign)
        elif name[:-1] == "t":
            renderer.carousel_t = round(max(0.0, min(1.0, renderer.carousel_t + 0.05 * sign)), 2)
        elif name[:-1] in ("hueA", "hueB"):
            park.shift_canopy_hue(0 if name[3] == "A" else 1, 15 * sign)

    # ------------------------------------------------------------------ constructor
    def _say(self, text: str, error: bool = False) -> None:
        self.renderer.build_message = (text, error)

    def _build_act(self, name: str) -> None:
        park, renderer = self.park, self.renderer
        layout = park.layout
        item = layout.get(renderer.build_selected) if renderer.build_selected else None
        if name not in ("clear", "example"):
            self.confirm_pending = ("", 0.0)
        if name.startswith("tool:"):
            tool = name[5:]
            if tool != "select" and CATALOG[tool].unique and layout.has(tool):
                self._say(f"Ya existe: {CATALOG[tool].name} (solo se permite uno por parque).", True)
                return
            renderer.build_tool, renderer.build_rotation = tool, 0
            renderer.build_selected = None
            self._release_drags()
            self._say("")
        elif name == "rotate":
            if renderer.build_tool == "visitor" or (item is not None and item.kind == "visitor"):
                return
            if renderer.build_tool != "select":
                renderer.build_rotation = (renderer.build_rotation + 1) % 4
            elif item is not None:
                if layout.rotate(item.ident):
                    self._say(f"{CATALOG[item.kind].name}: girado a {item.angle:.0f}°.")
                elif not CATALOG[item.kind].fixed:
                    self._say("No se puede girar aquí: chocaría con otro objeto o saldría del terreno.", True)
        elif name == "remove" and item is not None:
            if layout.remove(item.ident):
                renderer.build_selected = None
                self._say(f"Borrado: {CATALOG[item.kind].name}.")
        elif name == "edit" and item is not None and item.kind in RIDE_PAGES:
            self._open(RIDE_PAGES[item.kind])
        elif name == "save":
            try:
                park.save(self.save_path)
                self._say(f"Parque guardado en {self.save_path.parent.name}/{self.save_path.name}.")
            except OSError as error:
                self._say(f"No se pudo guardar: {error.strerror or error}.", True)
        elif name == "load":
            if not self.save_path.is_file():
                self._say("Todavía no hay un parque guardado (usa Guardar primero).", True)
                return
            try:
                skipped = park.load(self.save_path)
            except (OSError, ValueError) as error:
                self._say(f"No se pudo cargar: {error}", True)
                return
            self._release_drags()
            renderer.coaster_selected = renderer.carousel_selected = None
            renderer.wheel_selected = 0
            renderer.build_tool = "select"
            renderer.build_selected = None
            self._say("Parque cargado." + (f" Se descartaron {skipped} objetos inválidos." if skipped else ""))
        elif name in ("clear", "example"):
            # Reemplazan todo el diseño: el segundo clic (antes de 4 s) confirma.
            pending, since = self.confirm_pending
            if pending == name and monotonic() - since < 4.0:
                if name == "clear":
                    layout.clear()
                else:
                    park.layout = example_layout()
                self._release_drags()
                renderer.build_selected = None
                self.confirm_pending = ("", 0.0)
                self._say("Terreno vacío: solo queda la entrada." if name == "clear" else "Parque de ejemplo cargado.")
            else:
                self.confirm_pending = (name, monotonic())
                label = "Vaciar" if name == "clear" else "Ejemplo"
                self._say(f"Pulsa {label} otra vez para reemplazar todo el parque.", True)
        elif name == "escape":
            self._release_drags()
            if renderer.build_tool != "select":
                renderer.build_tool = "select"
            elif renderer.build_selected is not None:
                renderer.build_selected = None
            else:
                self._open("park")
            self._say("")

    def _build_press(self, position, button: int) -> None:
        renderer, layout = self.renderer, self.park.layout
        if renderer.in_build_preview(position):
            self.dragging_camera = button == 1
            return
        if not renderer.in_build_board(position):
            return
        self.confirm_pending = ("", 0.0)
        cell = renderer.build_cell_at(position)
        item = layout.item_at(cell)
        tool = renderer.build_tool
        if tool != "path":
            item = layout.visitors.get(cell, item)
        if button == 3:
            self.build_erasing = item is None or item.kind != "visitor"
            self.build_stroke = cell if self.build_erasing else None
            if item is not None and layout.remove(item.ident):
                if renderer.build_selected is not None and layout.get(renderer.build_selected) is None:
                    renderer.build_selected = None
                self._say(f"Borrado: {CATALOG[item.kind].name}.")
            return
        if button != 1:
            return
        if tool == "path" and item is not None and item.kind == "path":
            self.build_painting = True
            self.build_stroke = cell
            self._say("")
            return
        if tool == "select":
            renderer.build_selected = item.ident if item else None
            if item is not None and not CATALOG[item.kind].fixed:
                renderer.build_drag = (item.ident, (cell[0] - item.column, cell[1] - item.row))
            self._say("")
            return
        anchor = renderer.build_anchor(tool, renderer.build_rotation, cell)
        reason = layout.check(tool, anchor, renderer.build_rotation)
        if reason:
            self._say(reason, True)
            return
        placed = layout.add(tool, anchor, renderer.build_rotation)
        self._say(f"Colocado: {CATALOG[tool].name}.")
        if tool == "path":
            self.build_painting = True
            self.build_stroke = cell
        if CATALOG[tool].unique:
            renderer.build_tool, renderer.build_selected = "select", placed.ident

    def _build_motion(self, position) -> None:
        renderer, layout = self.renderer, self.park.layout
        renderer.build_mouse = position
        if not renderer.in_build_board(position):
            self.build_stroke = None
            return
        if not self.build_painting and not self.build_erasing:
            return
        cell = renderer.build_cell_at(position)
        start, end = sorted((self.build_stroke or cell, cell))
        self.build_stroke = cell
        previous = start
        for target in bresenham_line(start, end):
            bridge = (target[0], previous[1])
            # Conecta por lados las diagonales de Bresenham.
            cells = (bridge, target) if bridge not in (target, previous) else (target,)
            for step in cells:
                if self.build_erasing:
                    item = layout.item_at(step)
                    if item is not None and item.kind == "path":
                        layout.remove(item.ident)
                else:
                    layout.add("path", step)
            previous = target
        if renderer.build_selected is not None and layout.get(renderer.build_selected) is None:
            renderer.build_selected = None

    def _build_release(self, position) -> None:
        renderer, layout = self.renderer, self.park.layout
        if renderer.build_drag is None:
            return
        ident, (dc, dr) = renderer.build_drag
        renderer.build_drag = None
        item = layout.get(ident)
        if item is None:
            return
        cell = renderer.build_cell_at(position)
        target = (cell[0] - dc, cell[1] - dr)
        if target == item.cell:
            return
        reason = layout.check(item.kind, target, item.rotation, ignore=ident) if inside_grid(cell) else "Se sale del terreno."
        if reason or not layout.move(ident, target):
            self._say(f"No se movió: {(reason or 'posición inválida').lower()}", True)
        else:
            self._say(f"Movido: {CATALOG[item.kind].name}.")

    def _release_drags(self) -> None:
        self.drag_control, self.dragging_camera = None, False
        self.build_painting = self.build_erasing = False
        self.build_stroke = None
        self.renderer.build_drag = None
        self.renderer.coaster_draft = False

    def _adjust_coaster_height(self, change: float) -> None:
        selected = self.renderer.coaster_selected
        if selected is not None:
            self.park.move_control_height(selected, self.park.track_heights[selected] + change)

    # ------------------------------------------------------------------ teclado
    def _handle_key(self, key: int) -> None:
        general = {pygame.K_p: "park", pygame.K_e: f"edit{self.renderer.selected_ride or 0}", pygame.K_h: "help"}
        page_actions = {
            "park": {
                pygame.K_c: "camera", pygame.K_SPACE: "pause", pygame.K_t: "texture", pygame.K_l: "lighting",
                pygame.K_o: "projection", pygame.K_m: "mesh", pygame.K_z: "depth", pygame.K_g: "shade",
                pygame.K_HOME: "overview", pygame.K_1: "ride0", pygame.K_2: "ride1", pygame.K_3: "ride2",
                pygame.K_TAB: "seat", pygame.K_F11: "immersive",
            },
            "coaster": {pygame.K_c: "test", pygame.K_r: "reset_track", pygame.K_DELETE: "remove_point",
                        pygame.K_BACKSPACE: "remove_point"},
            "wheel": {pygame.K_c: "wheel_test", pygame.K_r: "wheel_reset", pygame.K_TAB: "wheel_next"},
            "carousel": {pygame.K_c: "car_test", pygame.K_r: "car_reset"},
            "build": {pygame.K_r: "build_rotate", pygame.K_LEFTBRACKET: "build_rotate",
                      pygame.K_RIGHTBRACKET: "build_rotate", pygame.K_DELETE: "build_remove",
                      pygame.K_BACKSPACE: "build_remove", pygame.K_e: "build_edit"},
        }
        if self.view == "build" and pygame.key.get_mods() & pygame.KMOD_CTRL:
            if key in (pygame.K_s, pygame.K_o):
                self._act("build_save" if key == pygame.K_s else "build_load")
            return
        action = page_actions.get(self.view, {}).get(key) if self.view == "build" else None
        action = action or general.get(key) or page_actions.get(self.view, {}).get(key)
        if key == pygame.K_ESCAPE and self.view == "build":
            self._act("build_escape")
        elif key == pygame.K_ESCAPE:
            if self.renderer.immersive:
                self.renderer.immersive = False
            elif self.view == "park" and self.rider_camera:
                self._act("camera")
            elif self.view != "park":
                self._open("park")
            else:
                self.running = False
        elif action:
            self._act(action)
        elif key in MINUS_KEYS or key in PLUS_KEYS:
            sign = 1 if key in PLUS_KEYS else -1
            if self.view == "park":
                self._act("faster" if sign > 0 else "slower")
            elif self.view == "coaster":
                self._adjust_coaster_height(0.25 * sign)
            elif self.view == "carousel":
                self._act("car_t+" if sign > 0 else "car_t-")

    # ------------------------------------------------------------------ mouse
    def _coaster_press(self, position, button: int) -> None:
        renderer, park = self.renderer, self.park
        if renderer.in_coaster_preview(position) and button == 1:
            self.dragging_camera = True
            return
        if not renderer.in_coaster_board(position):
            return
        index = renderer.coaster_point_at(park, position)
        if button == 3:
            if index is not None and park.remove_control_point(index):
                renderer.coaster_selected = None
            return
        if index is None and renderer.coaster_near_track(park, position):
            index = park.insert_control_point(renderer.coaster_to_world(position))
        renderer.coaster_selected = index
        self.drag_control = index

    def _handle_press(self, event) -> None:
        position = self.renderer.logical_position(event.pos)
        if self.view == "coaster":
            if event.button == 1:
                action = self.renderer.action_at(position, self.view) or self.renderer.coaster_action_at(position)
                if action:
                    self._act(action)
                    return
            self._coaster_press(position, event.button)
            return
        if self.view == "build":
            action = self.renderer.action_at(position, self.view) if event.button == 1 else None
            action = action or (self.renderer.build_action_at(self.park, position) if event.button == 1 else None)
            if action:
                self._act(action)
            else:
                self._build_press(position, event.button)
            return
        if self.view == "carousel":
            if event.button != 1:
                return
            action = self.renderer.action_at(position, self.view) or self.renderer.carousel_action_at(position)
            if action:
                self._act(action)
            elif self.renderer.in_carousel_preview(position):
                self.dragging_camera = True
            elif self.renderer.in_carousel_board(position):
                index = self.renderer.carousel_point_at(self.park, position)
                self.renderer.carousel_selected = index
                self.drag_control = index
            return
        if self.view == "wheel":
            if event.button != 1:
                return
            action = self.renderer.action_at(position, self.view) or self.renderer.wheel_action_at(self.park, position)
            if action:
                self._act(action)
            elif self.renderer.in_wheel_preview(position):
                self.dragging_camera = True
            else:
                index = self.renderer.wheel_gondola_at(self.park, position)
                if index is not None:
                    self.renderer.wheel_selected = index
            return
        if event.button != 1:
            return
        action = None if self.renderer.immersive else self.renderer.action_at(position, self.view, self.rider_camera)
        if action:
            self._act(action)
            return
        if self.view == "park" and (self.renderer.immersive or (
                position[0] < self.renderer.scene_width
                and self.renderer.header_height <= position[1] < self.renderer.height - self.renderer.footer_height)):
            self.dragging_camera = True

    def _handle_motion(self, event) -> None:
        position = self.renderer.logical_position(event.pos)
        dx, dy = event.rel
        if self.view == "coaster":
            if self.drag_control is not None:
                self.renderer.coaster_draft = True
                self.park.move_control_point(self.drag_control, self.renderer.coaster_to_world(position))
            elif self.dragging_camera:
                self._orbit_preview(self.renderer.coaster_preview_camera, dx, dy)
        elif self.view == "wheel" and self.dragging_camera:
            self._orbit_preview(self.renderer.wheel_preview_camera, dx, dy)
        elif self.view == "carousel":
            if self.drag_control is not None:
                self.park.move_canopy_point(self.drag_control, self.renderer.carousel_to_world(position))
            elif self.dragging_camera:
                self._orbit_preview(self.renderer.carousel_preview_camera, dx, dy)
        elif self.view == "build":
            if self.dragging_camera:
                self._orbit_preview(self.renderer.build_preview_camera, dx, dy)
            else:
                self._build_motion(position)
        elif self.view == "park" and self.dragging_camera:
            if self.rider_camera:
                yaw = self.renderer.onboard_yaw - dx * 0.008
                pitch = self.renderer.onboard_pitch - dy * 0.008
                self.renderer.onboard_yaw = max(-1.45, min(1.45, yaw))
                self.renderer.onboard_pitch = max(-0.62, min(0.62, pitch))
            else:
                self.camera["yaw"] += dx * 0.010
                self.camera["pitch"] = max(0.10, min(pi * 0.47, self.camera["pitch"] - dy * 0.010))
                self.camera_goal.update(yaw=self.camera["yaw"], pitch=self.camera["pitch"])

    @staticmethod
    def _orbit_preview(camera, dx, dy) -> None:
        camera["yaw"] += dx * 0.010
        camera["pitch"] = max(0.05, min(pi * 0.47, camera["pitch"] - dy * 0.010))

    def _handle_wheel(self, event) -> None:
        if self.view == "park" and not self.rider_camera:
            distance = self.camera_goal["distance"] * 0.90**event.y
            self.camera_goal["distance"] = max(8.0, min(58.0, distance))
        elif self.view == "coaster":
            position = self.renderer.logical_position(pygame.mouse.get_pos())
            if self.renderer.in_coaster_preview(position):
                camera = self.renderer.coaster_preview_camera
                camera["distance"] = max(12.0, min(70.0, camera["distance"] * 0.90**event.y))
            else:
                self._adjust_coaster_height(0.25 * event.y)
        elif self.view == "build":
            position = self.renderer.logical_position(pygame.mouse.get_pos())
            if self.renderer.in_build_preview(position):
                camera = self.renderer.build_preview_camera
                camera["distance"] = max(10.0, min(70.0, camera["distance"] * 0.90**event.y))
        elif self.view == "carousel":
            position = self.renderer.logical_position(pygame.mouse.get_pos())
            if self.renderer.in_carousel_preview(position):
                camera = self.renderer.carousel_preview_camera
                camera["distance"] = max(4.0, min(30.0, camera["distance"] * 0.90**event.y))
            else:
                self._act("car_t+" if event.y > 0 else "car_t-")
        elif self.view == "wheel":
            position = self.renderer.logical_position(pygame.mouse.get_pos())
            if self.renderer.in_wheel_preview(position):
                camera = self.renderer.wheel_preview_camera
                camera["distance"] = max(6.0, min(40.0, camera["distance"] * 0.90**event.y))

    def _handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE and event.w > 0 and event.h > 0:
            self.renderer.resize((event.w, event.h))
        elif event.type == pygame.KEYDOWN:
            self._handle_key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._handle_press(event)
        elif event.type == pygame.MOUSEBUTTONUP and event.button in (1, 3):
            if self.view == "build":
                position = self.renderer.logical_position(event.pos)
                if (event.button == 1 and self.build_painting) or (event.button == 3 and self.build_erasing):
                    self._build_motion(position)
                if event.button == 1:
                    self._build_release(position)
            self._release_drags()
        elif event.type == pygame.MOUSEMOTION:
            self._handle_motion(event)
        elif event.type == pygame.MOUSEWHEEL:
            self._handle_wheel(event)
        if self.view == "build":
            self._drop_missing_ride()              # el Constructor pudo borrar o reemplazar atracciones
        if event.type == pygame.WINDOWLEAVE:
            self.renderer.build_mouse = None       # sin cursor no hay fantasma en el plano
            self.build_stroke = None
        elif event.type == pygame.WINDOWFOCUSLOST:
            self._release_drags()
            self.confirm_pending = ("", 0.0)

    # ------------------------------------------------------------------ ciclo
    def _update_camera(self, seconds: float) -> None:
        blend = 1 - exp(-7 * seconds)
        for value in ("pitch", "distance"):
            self.camera[value] += (self.camera_goal[value] - self.camera[value]) * blend
        yaw_delta = (self.camera_goal["yaw"] - self.camera["yaw"] + pi) % (2 * pi) - pi
        self.camera["yaw"] += yaw_delta * blend
        self.camera["target"] = tuple(a + (b - a) * blend for a, b in zip(self.camera["target"], self.camera_goal["target"]))

    def _draw(self) -> None:
        if self.view == "park":
            self.renderer.render_park(self.park, self.camera, self.rider_camera)
        elif self.view == "coaster":
            self.renderer.render_coaster_editor(self.park)
        elif self.view == "wheel":
            self.renderer.render_wheel_editor(self.park)
        elif self.view == "carousel":
            self.renderer.render_carousel_editor(self.park)
        elif self.view == "build":
            self.renderer.render_build_editor(self.park)
        else:
            self.renderer.render_help()
        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            seconds = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                self._handle_event(event)
            self.park.tick(seconds)
            self._update_camera(seconds)
            self._draw()
        pygame.quit()
