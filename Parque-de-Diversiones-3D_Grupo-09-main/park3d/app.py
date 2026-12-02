"""Bucle de aplicación e interacción del Parque Visual 3D."""

from __future__ import annotations

from math import exp, pi

import pygame

from park3d.rendering import Renderer
from park3d.rendering.interface import RIDE_EDITORS
from park3d.rendering.wheel_editor import RESOLUTIONS
from park3d.rendering.renderer import CAMERA_HOME, OVERVIEW_TARGET, RIDE_VIEWS
from park3d.scene.layout import FOOTPRINT, KIOSK_COLORS, KIOSK_LABELS, LAYOUT_FOLDER, free_spot
from park3d.scene import ParkModel
from park3d.scene.park import MAX_TIME_SCALE, MIN_TIME_SCALE

LAYOUT_FILE = LAYOUT_FOLDER / "mi_parque.json"
PAGES = ("park", "coaster", "wheel", "carousel", "plan", "help")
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
        self.plan_drag: tuple | None = None        # (tipo, índice, desfase) en el editor del plano
        self.dragging_camera = False               # órbita del parque o de la vista previa
        self.camera = {**CAMERA_HOME, "target": OVERVIEW_TARGET}
        self.camera_goal = self.camera.copy()

    # ------------------------------------------------------------------ acciones
    def _focus(self, index: int | None) -> None:
        self.renderer.selected_ride = index
        self.rider_camera = False
        self.renderer.reset_onboard_look()
        if index is None:
            self.camera_goal = {**CAMERA_HOME, "target": OVERVIEW_TARGET}
        else:
            target, yaw, pitch, distance = RIDE_VIEWS[index]
            # El objetivo sigue a la atracción donde el diseño la haya ubicado.
            park = self.park
            if index == 0:
                target = (park.coaster_center[0], target[1], park.coaster_center[1])
            elif index == 1:
                target = (park.wheel_base[0], target[1], park.wheel_base[1])
            else:
                target = (park.carousel_center[0], target[1], park.carousel_center[2])
            self.camera_goal = {"yaw": yaw, "pitch": pitch, "distance": distance, "target": target}

    def _board(self, index: int) -> None:
        """Sube a la atracción o baja si ya se está en ella."""
        if self.rider_camera and self.renderer.onboard_ride == index:
            self.rider_camera = False
        else:
            self._focus(index)
            self.rider_camera = True
        self.renderer.reset_onboard_look()

    def _open(self, page: str) -> None:
        self.view = page
        self.drag_control, self.dragging_camera, self.plan_drag = None, False, None
        self.renderer.coaster_draft = False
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
        elif action.startswith("plan_"):
            self._plan_act(action[5:])

    def _wheel_act(self, name: str) -> None:
        park, renderer = self.park, self.renderer
        if name == "test":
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

    def _plan_act(self, name: str) -> None:
        park, renderer = self.park, self.renderer
        kind, index = renderer.plan_selection or (None, None)
        layout = park.layout
        renderer.plan_message = ""
        if name == "reset":
            park.reset_plan()
            park.reset_track()
            park.apply_template(park.template_index)
            renderer.plan_selection = None
        elif name == "template":
            park.apply_template(park.template_index + 1)
            renderer.plan_selection = None
            renderer.plan_message = f"Plantilla «{park.layout.name}» aplicada."
        elif name == "save":
            park.save_layout(LAYOUT_FILE)
            renderer.plan_message = f"Diseño guardado en assets/layouts/{LAYOUT_FILE.name}."
        elif name == "open":
            if LAYOUT_FILE.is_file():
                park.load_layout(LAYOUT_FILE)
                renderer.plan_selection = None
                renderer.plan_message = f"Diseño abierto desde assets/layouts/{LAYOUT_FILE.name}."
            else:
                renderer.plan_message = "Todavía no hay un diseño guardado. Usa Guardar primero."
        elif name.startswith("add_"):
            radius = FOOTPRINT.get(name[4:], 2.0)
            spot = free_spot(layout, park.hull, park.track_2d, radius)
            if name == "add_kiosk":
                renderer.plan_selection = ("kiosk", layout.add_kiosk(spot))
            elif name == "add_path":
                renderer.plan_selection = ("path_point", layout.add_path(spot) * 4)
            else:
                renderer.plan_selection = ("prop", layout.add_prop(name[4:], spot))
            renderer.plan_message = "Elemento agregado: arrástralo a su lugar."
        elif kind == "zone" and name in ("rotate-", "rotate+"):
            park.rotate_zone(index, 15 if name[-1] == "+" else -15)
        elif kind == "zone" and name in ("scale-", "scale+"):
            park.scale_zone(index, 1.1 if name[-1] == "+" else 1 / 1.1)
        elif kind == "zone" and name == "zone_reset":
            park.zones[index].reset()
        elif kind in ("kiosk", "prop") and name in ("rotate-", "rotate+"):
            park.rotate_item(kind, index, 15 if name[-1] == "+" else -15)
        elif kind == "prop" and name in ("scale-", "scale+"):
            prop = layout.props[index]
            if prop.kind in ("tree", "flowers"):
                prop.scale = round(max(0.6, min(1.8, prop.scale * (1.1 if name[-1] == "+" else 1 / 1.1))), 2)
        elif kind == "path_point" and name in ("scale-", "scale+"):
            path = layout.paths[index // 4]
            path.width = round(max(0.8, min(3.6, path.width + (0.2 if name[-1] == "+" else -0.2))), 2)
        elif kind == "kiosk" and name == "label":
            kiosk = layout.kiosks[index]
            position = KIOSK_LABELS.index(kiosk.label) if kiosk.label in KIOSK_LABELS else -1
            kiosk.label = KIOSK_LABELS[(position + 1) % len(KIOSK_LABELS)]
            kiosk.color = KIOSK_COLORS[KIOSK_LABELS.index(kiosk.label) % len(KIOSK_COLORS)]
        elif kind == "post" and name == "remove":
            if park.remove_fence_post(index):
                renderer.plan_selection = None
        elif name == "remove" and kind is not None and park.remove_item(kind, index):
            renderer.plan_selection = None

    def _plan_press(self, position, button: int) -> None:
        renderer, park = self.renderer, self.park
        if renderer.in_plan_preview(position):
            self.dragging_camera = button == 1
            return
        if not renderer.in_plan_board(position):
            return
        picked = renderer.plan_pick(park, position)
        if button == 3:
            if picked and picked[0] == "post":
                removed = park.remove_fence_post(picked[1])
            else:
                removed = bool(picked) and park.remove_item(*picked)
            if removed:
                renderer.plan_selection = None
            return
        world = renderer.plan_to_world(position)
        if picked is None:
            picked = ("post", park.add_fence_post(world))
        renderer.plan_selection = picked
        renderer.plan_message = ""
        kind, index = picked
        cx, cz = renderer.item_center(park, kind, index)
        offset = (0.0, 0.0) if kind in ("post", "path_point") else (world[0] - cx, world[1] - cz)
        self.plan_drag = (kind, index, offset)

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
            "plan": {pygame.K_r: "plan_reset", pygame.K_LEFTBRACKET: "plan_rotate-",
                     pygame.K_RIGHTBRACKET: "plan_rotate+", pygame.K_DELETE: "plan_remove",
                     pygame.K_BACKSPACE: "plan_remove"},
        }
        action = general.get(key) or page_actions.get(self.view, {}).get(key)
        if key == pygame.K_ESCAPE:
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
            elif self.view == "plan":
                self._act("plan_scale+" if sign > 0 else "plan_scale-")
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
        if self.view == "plan":
            action = self.renderer.action_at(position, self.view) if event.button == 1 else None
            action = action or (self.renderer.plan_action_at(self.park, position) if event.button == 1 else None)
            if action:
                self._act(action)
            else:
                self._plan_press(position, event.button)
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
        elif self.view == "plan":
            if self.plan_drag:
                kind, index, (ox, oz) = self.plan_drag
                x, z = self.renderer.plan_to_world(position)
                if kind == "post":
                    self.park.move_fence_post(index, (x, z))
                elif kind == "zone":
                    self.park.move_zone(index, (x - ox, z - oz))
                else:
                    self.park.move_item(kind, index, (x - ox, z - oz))
            elif self.dragging_camera:
                self._orbit_preview(self.renderer.plan_preview_camera, dx, dy)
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
        elif self.view == "plan":
            position = self.renderer.logical_position(pygame.mouse.get_pos())
            if self.renderer.in_plan_preview(position):
                camera = self.renderer.plan_preview_camera
                camera["distance"] = max(10.0, min(70.0, camera["distance"] * 0.90**event.y))
            else:
                self._act("plan_scale+" if event.y > 0 else "plan_scale-")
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
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.drag_control, self.dragging_camera, self.plan_drag = None, False, None
            self.renderer.coaster_draft = False
        elif event.type == pygame.MOUSEMOTION:
            self._handle_motion(event)
        elif event.type == pygame.MOUSEWHEEL:
            self._handle_wheel(event)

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
        elif self.view == "plan":
            self.renderer.render_plan_editor(self.park)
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
