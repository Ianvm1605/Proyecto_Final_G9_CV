"""Pruebas de funciones y controladores con contexto OpenGL real y ventana oculta.

Uso: python docs/informes/validar_funciones.py --project . --output carpeta
Cada caso llama a funciones del proyecto o envía eventos de Pygame a la aplicación
y comprueba el estado resultante; los estados dibujados no deben dejar errores OpenGL.
"""
import argparse
import json
import math
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--project', type=Path, required=True)
parser.add_argument('--output', type=Path, default=Path.cwd() / 'resultados_pruebas')
args = parser.parse_args()
sys.path.insert(0, str(args.project.resolve()))
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import pygame
from OpenGL.GL import (GL_DEPTH_TEST, GL_FLAT, GL_NO_ERROR, GL_SHADE_MODEL, GL_SMOOTH, glDeleteTextures, glFinish,
                       glGetError, glGetIntegerv, glIsEnabled, glIsTexture)

from park3d.app import PAGES, ParkApplication
from park3d.assets import load_texture
from park3d.geometry import brep, clipping, color_models, csg, curves, hull, raster, surfaces, transforms, transforms3d
from park3d.rendering.interface import RIDE_EDITORS
from park3d.rendering.wheel_editor import RESOLUTIONS, rasterize_wheel
from park3d.rides.carousel import canopy_height_at
from park3d.rides.seats import (CANOPY_COLORS, CANOPY_PROFILE, CAROUSEL_RING, gondola_matrix, spoke_matrix,
                                wheel_gondola_anchor)
from park3d.scene.park import ParkModel
from park3d.scene.layout import example_layout
from park3d.scene.plan import TILE, fill_tiles
from park3d.scenery import architecture

OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=True)
mode = pygame.display.set_mode
pygame.display.set_mode = lambda size, flags, *a, **kw: mode(size, flags | pygame.HIDDEN, *a, **kw)
app = ParkApplication()
r = app.renderer
r.resize((1360, 820))
results = []


def test(name, fn):
    try:
        value = fn()
        if value is False:
            raise AssertionError('Comprobación devolvió False')
        results.append({'name': name, 'status': 'pass', 'detail': '' if value is None else str(value)[:300]})
    except Exception as exc:  # se registra cualquier fallo con su traza
        results.append({'name': name, 'status': 'fail', 'detail': str(exc), 'trace': traceback.format_exc()})
    print(results[-1]['status'], name, flush=True)


def check(condition, message='Resultado inesperado'):
    if not condition:
        raise AssertionError(message)


def key(k):
    app._handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=''))


def event(kind, **kw):
    app._handle_event(pygame.event.Event(kind, kw))


def to_physical(point):
    pw, ph = r.physical_size
    return round(point[0] * pw / r.width), round(point[1] * ph / r.height)


def press(point, button=1):
    event(pygame.MOUSEBUTTONDOWN, button=button, pos=to_physical(point))


def release(point, button=1):
    event(pygame.MOUSEBUTTONUP, button=button, pos=to_physical(point))


def drag(start, end):
    press(start)
    event(pygame.MOUSEMOTION, pos=to_physical(end), rel=(end[0] - start[0], end[1] - start[1]), buttons=(1, 0, 0))
    release(end)


def center(bounds):
    x, y, w, h = bounds
    return x + w / 2, y + h / 2


def draw():
    app._draw()
    glFinish()
    check(glGetError() == GL_NO_ERROR, 'Error OpenGL')


def nav(page):
    return dict((name, bounds) for name, _, _, bounds in r._navigation_items())[page]


def park_item(name):
    return dict(r._park_items(app.rider_camera))[name]


# ---------------------------------------------------------------- navegación y página Parque
test('Inicio y renderizado del parque', draw)
for k, page in ((pygame.K_p, 'park'), (pygame.K_h, 'help')):
    test(f'Navegación con tecla: {page}', lambda k=k, page=page: (key(k), check(app.view == page), draw()))
for page in PAGES:
    def run(page=page):
        app._act('park')
        press(center(nav(page)))
        check(app.view == page)
        draw()
    test(f'Navegación con la barra superior: {page}', run)
test('Las tres atracciones tienen editor', lambda: check(sorted(RIDE_EDITORS) == [0, 1, 2]))
for index, page in RIDE_EDITORS.items():
    def run(index=index, page=page):
        app._act('park')
        press(center(park_item(f'edit{index}')))
        check(app.view == page)
        draw()
    test(f'Botón Editar abre el editor {page}', run)
for index, k in enumerate((pygame.K_1, pygame.K_2, pygame.K_3)):
    def run(index=index, k=k):
        app._act('park')
        key(k)
        check(r.selected_ride == index and not app.rider_camera)
        key(pygame.K_e)
        check(app.view == RIDE_EDITORS[index])
    test(f'Tecla {index + 1} y E abren el editor de la atracción elegida', run)
for index in range(3):
    def run(index=index):
        app._act('park')
        press(center(park_item(f'board{index}')))
        check(app.rider_camera and r.onboard_ride == index)
        eye, target, fov = r.onboard_view(app.park)
        check(all(math.isfinite(v) for v in (*eye, *target, fov)))
        draw()
        press(center(park_item(f'board{index}')))
        check(not app.rider_camera)
    test(f'Botón Subir y Bajar de la atracción {index + 1}', run)
for index, attr in enumerate(('wheel_gondolas', 'carousel_horses'), start=1):
    def run(index=index, attr=attr):
        app._act('park')
        app._board(index)
        start = r.onboard_seat(app.park)
        for _ in range(getattr(app.park, attr)):
            key(pygame.K_TAB)
        check(r.onboard_seat(app.park) == start)
        draw()
        key(pygame.K_ESCAPE)
        check(not app.rider_camera)
    test(f'Ciclo completo de asientos de la atracción {index + 1}', run)
for k, attr in ((pygame.K_t, 'show_texture'), (pygame.K_l, 'day_mode'), (pygame.K_o, 'perspective'),
                (pygame.K_m, 'wireframe'), (pygame.K_z, 'depth_test'), (pygame.K_g, 'smooth_shading')):
    def run(k=k, attr=attr):
        app._act('park')
        app.rider_camera = False
        before = getattr(r, attr)
        key(k)
        check(getattr(r, attr) != before)
        draw()
        press(center(park_item({'show_texture': 'texture', 'day_mode': 'lighting', 'perspective': 'projection',
                                'wireframe': 'mesh', 'depth_test': 'depth', 'smooth_shading': 'shade'}[attr])))
        check(getattr(r, attr) == before)
    test(f'Interruptor de Vista con tecla y botón: {attr}', run)


def projection_onboard():
    app._act('park')
    app._board(0)
    key(pygame.K_o)
    check(not app.rider_camera and not r.perspective)
    draw()
    r.perspective = True


test('Proyección ortográfica desde la cámara a bordo', projection_onboard)


def pause_and_speed():
    app._act('park')
    park = app.park
    park.paused = False
    key(pygame.K_SPACE)
    state = (park.ride_progress, park.wheel_angle, park.carousel_angle)
    park.tick(0.5)
    check(state == (park.ride_progress, park.wheel_angle, park.carousel_angle))
    press(center(park_item('pause')))
    check(not park.paused)
    park.tick(0.5)
    check(park.ride_progress != state[0])
    for _ in range(20):
        key(pygame.K_PLUS)
    check(park.time_scale == 3.0)
    for _ in range(20):
        press(center(park_item('slower')))
    check(park.time_scale == 0.25)
    press(center(park_item('faster')))
    check(park.time_scale == 0.5)
    park.time_scale = 1.0


test('Pausa, reanudación y escala de tiempo con límites', pause_and_speed)


def immersive():
    app._act('park')
    key(pygame.K_F11)
    check(r.immersive)
    draw()
    key(pygame.K_ESCAPE)
    check(not r.immersive and app.running)


test('Pantalla completa con F11 y salida con Esc', immersive)


def overview():
    app._act('park')
    key(pygame.K_3)
    press(center(park_item('overview')))
    check(r.selected_ride is None)
    key(pygame.K_2)
    key(pygame.K_HOME)
    check(r.selected_ride is None)


test('Vista general con botón y tecla Inicio', overview)


def orbit():
    app._act('park')
    app._focus(None)
    before = app.camera['yaw']
    drag((300, 300), (400, 260))
    check(app.camera['yaw'] != before and not app.dragging_camera)
    for amount in (100, -100):
        event(pygame.MOUSEWHEEL, x=0, y=amount)
        check(8 <= app.camera_goal['distance'] <= 58)
    app._update_camera(0.1)
    draw()


test('Órbita, acercamiento y suavizado de la cámara', orbit)


def onboard_look():
    app._act('park')
    app._board(0)
    drag((300, 300), (5000, 5000))
    check(abs(r.onboard_yaw) <= 1.45 and abs(r.onboard_pitch) <= 0.62)
    draw()
    app._board(0)


test('Mirada a bordo con límites angulares', onboard_look)


def gl_state():
    for flag in (False, True):
        r.depth_test = flag
        r._begin_scene(app.park, app.camera, False)
        check(bool(glIsEnabled(GL_DEPTH_TEST)) == flag)
        r.smooth_shading = flag
        r._begin_scene(app.park, app.camera, False)
        check(glGetIntegerv(GL_SHADE_MODEL) == (GL_SMOOTH if flag else GL_FLAT))


test('Estado real de profundidad y sombreado en OpenGL', gl_state)


def shadows():
    app._act('park')
    for stencil in (False, True):
        r.stencil_available = stencil
        draw()
    r.day_mode = False
    draw()
    r.day_mode = True


test('Escena de día y de noche, con y sin stencil', shadows)


def resize():
    for size in ((1360, 820), (980, 650), (800, 500), (1800, 1000)):
        event(pygame.VIDEORESIZE, w=size[0], h=size[1])
        check(r.physical_size == size and r.width >= 980 and r.height >= 650)
        for page in ('park', 'coaster', 'wheel', 'carousel', 'build', 'help'):
            app._act(page)
            draw()
    r.resize((1360, 820))


test('Redimensionado lógico de todas las páginas', resize)

# ---------------------------------------------------------------- editor de la montaña rusa
park = app.park


def coaster_drag():
    app._act('coaster')
    park.reset_track()
    point = r.coaster_to_screen(park.control_points[5])
    press(point)
    check(r.coaster_selected == 5)
    target = (point[0] + 30, point[1] + 20)
    event(pygame.MOUSEMOTION, pos=to_physical(target), rel=(30, 20), buttons=(1, 0, 0))
    check(r.coaster_draft)
    draw()
    release(target)
    check(not r.coaster_draft and abs(park.control_points[5][0] - r.coaster_to_world(target)[0]) < 0.05)


test('Arrastrar un punto de la montaña rusa (riel simplificado durante el arrastre)', coaster_drag)


def coaster_points():
    app._act('coaster')
    park.reset_track()
    count = len(park.control_points)
    spot = r.coaster_to_screen(park.track_2d[len(park.track_2d) // 3])
    press(spot)
    release(spot)
    check(len(park.control_points) == count + 1)
    key(pygame.K_DELETE)
    check(len(park.control_points) == count)
    press(r.coaster_to_screen(park.control_points[2]), button=3)
    check(len(park.control_points) == count - 1)
    for _ in range(40):
        park.remove_control_point(0)
    check(len(park.control_points) == 6)
    park.reset_track()


test('Agregar y quitar puntos de control con límite mínimo', coaster_points)


def coaster_height():
    app._act('coaster')
    park.reset_track()
    r.coaster_selected = 0
    before = park.track_heights[0]
    key(pygame.K_RIGHTBRACKET)
    check(abs(park.track_heights[0] - before - 0.25) < 1e-9)
    key(pygame.K_LEFTBRACKET)
    park.move_control_height(0, 999)
    park.move_control_point(0, (500, -500))
    check(park.track_heights[0] == 8.3 and park.control_points[0] == (8.0, -5.0))
    park.reset_track()


test('Altura del punto y límites de edición', coaster_height)


def coaster_buttons():
    app._act('coaster')
    park.move_control_height(3, 2.0)
    buttons = {action: bounds for action, _, _, bounds in r._coaster_buttons()}
    press(center(buttons['reset_track']))
    check(park.track_heights[3] == 7.3)
    press(center(buttons['test']))
    check(app.view == 'park' and app.rider_camera and r.onboard_ride == 0)
    draw()
    app._board(0)


test('Botones Restaurar y Probar recorrido', coaster_buttons)


def preview_orbit():
    app._act('coaster')
    _, preview, *_ = r.editor_frames()
    before = r.coaster_preview_camera['yaw']
    drag(center(preview), (center(preview)[0] + 40, center(preview)[1]))
    check(r.coaster_preview_camera['yaw'] != before)
    draw()


test('Órbita de la vista previa 3D', preview_orbit)


def energy():
    model = ParkModel()
    samples = len(model.track_3d) - 1
    station, peak = model.lift_range
    check(model.track_speeds[station] == 1.5 and max(model.track_speeds) < 12)
    heights = [p[1] for p in model.track_3d]
    index = (peak + 40) % samples
    travelled = model.track_distances[index] - model.track_distances[peak]
    expected = math.sqrt(2.4 ** 2 + 2 * 9.81 * (heights[peak] - heights[index]) - 2 * 0.010 * 9.81 * travelled)
    check(abs(model.track_speeds[index] - expected) < 1e-9, 'v no coincide con la ecuación de energía')
    check(not model.stall_indices)
    lap, total = 0.0, 0.0
    while total < 1:
        before = model.ride_progress
        model.tick(0.02)
        lap += 0.02
        total += (model.ride_progress - before) % 1
    return {'vmax': round(max(model.track_speeds), 2), 'vuelta_s': round(lap, 1)}


test('Velocidad por conservación de la energía con rozamiento', energy)


def stall():
    model = ParkModel()
    for i in (11, 12, 13):
        model.move_control_height(i, 7.0)
    check(len(model.stall_indices) == 1 and min(model.track_speeds) >= 1.2)
    return model.stall_indices


test('Detección de subida sin energía y ruedas impulsoras', stall)


def periodic():
    model = ParkModel()
    check(math.dist(model.track_3d[0], model.track_3d[-1]) == 0)
    check(all(b > a for a, b in zip(model.track_distances, model.track_distances[1:])))
    for t in (-1.5, 0, 0.25, 0.99, 3.2):
        check(math.dist(model.track_position(t), model.track_position(t + 1)) < 1e-8)
    try:
        ParkModel(track_heights=[1])
    except ValueError:
        pass
    else:
        raise AssertionError('Alturas incompletas aceptadas')
    return {'muestras': len(model.track_3d), 'longitud': round(model.track_length, 6)}


test('Circuito periódico, distancias crecientes y validación de alturas', periodic)

# ---------------------------------------------------------------- editor de la rueda


def wheel_matrices():
    from math import radians, tau
    for angle, index in ((0, 0), (37, 5), (200, 11)):
        theta = radians(angle) + index * tau / 12
        expected = (2.62 * math.cos(theta), 3.65 + 2.62 * math.sin(theta), 0.32)   # coordenadas locales
        check(math.dist(wheel_gondola_anchor(angle, index), expected) < 1e-9)
        cabin = gondola_matrix(angle, index)
        check(all(abs(cabin[i][j] - (i == j)) < 1e-12 for i in range(3) for j in range(3)))
    spoke = spoke_matrix(90, 0)
    check(abs(spoke[0][1] + 1) < 1e-12)


test('Matrices de la rueda: ancla igual a la fórmula y cabina sin giro', wheel_matrices)


def wheel_raster():
    for size in RESOLUTIONS:
        for circle in (0, 1):
            for line in (0, 1):
                for aa in (False, True):
                    data = rasterize_wheel(2.62, 12, 33, size, circle, line, aa)
                    check(data['rim'] and data['spokes'] and len(data['gondolas']) == 12)
                    check(all(0 <= x < size and 0 <= y < size for x, y in data['rim']))
    return len(rasterize_wheel(2.62, 12, 0, 48, 0, 0, False)['rim'])


test('Rasterización del alzado en todas las resoluciones y algoritmos', wheel_raster)


def wheel_controls():
    app._act('park')
    key(pygame.K_2)
    key(pygame.K_e)
    check(app.view == 'wheel')
    controls = {name: bounds for name, bounds, _ in r._wheel_controls(park)}
    for _ in range(20):
        press(center(controls['wheel_radius+']))
    check(park.wheel_radius == 3.4)
    press(center(controls['wheel_count-']))
    press(center(controls['wheel_speed+']))
    check(park.wheel_gondolas == 11 and park.wheel_speed == 12)
    for name in ('wheel_circle', 'wheel_line', 'wheel_aa', 'wheel_res-'):
        press(center(controls[name]))
    check(r.wheel_circle == 1 and r.wheel_line == 1 and r.wheel_antialias)
    draw()


test('Parámetros y algoritmos de la rueda con sus botones', wheel_controls)


def wheel_select_and_test():
    app._act('wheel')
    data = r._wheel_raster(park)
    ax, ay = data['anchors'][7]
    press(r._pixel_to_screen((ax, ay - 0.35 / data['pixel']), RESOLUTIONS[r.wheel_resolution]))
    check(r.wheel_selected == 7)
    key(pygame.K_TAB)
    check(r.wheel_selected == 8)
    key(pygame.K_c)
    check(app.rider_camera and r.onboard_ride == 1 and r.onboard_seat(park) == 8)
    park.set_wheel(gondolas=6)
    check(r.onboard_seat(park) < 6)
    draw()
    app._board(1)
    app._act('wheel')
    key(pygame.K_r)
    check((park.wheel_radius, park.wheel_gondolas, park.wheel_speed) == (2.62, 12, 10.0))


test('Selección de cabina, Probar cabina y restauración de la rueda', wheel_select_and_test)

# ---------------------------------------------------------------- editor del carrusel


def casteljau():
    control = [(0, 3.47), (0.8, 3.42), (1.5, 2.9), (2.16, 2.8)]
    for t in (0, 0.3, 0.5, 0.77, 1):
        check(math.dist(curves.de_casteljau_point(control, t), curves.bezier_point(control, t)) < 1e-12)
    h = 1e-6
    numeric = [(a - b) / (2 * h) for a, b in zip(curves.bezier_point(control, 0.4 + h), curves.bezier_point(control, 0.4 - h))]
    check(math.dist(numeric, curves.bezier_tangent(control, 0.4)) < 1e-5)
    levels = curves.de_casteljau(control, 0.5)
    check([len(level) for level in levels] == [4, 3, 2, 1])


test('De Casteljau igual a Bernstein y derivada de la Bézier', casteljau)


def canopy():
    height = canopy_height_at(list(CANOPY_PROFILE), CAROUSEL_RING)
    check(2.8 < height < 3.47)
    return round(height, 3)


test('Altura del techo sobre el círculo de caballos', canopy)


def carousel_editor():
    app._act('park')
    press(center(park_item('edit2')))
    check(app.view == 'carousel')
    point = r.carousel_to_screen(park.canopy_profile[1])
    drag(point, (point[0] + 40, point[1] - 30))
    check(park.canopy_profile[1] != CANOPY_PROFILE[1])
    apex = r.carousel_to_screen(park.canopy_profile[0])
    drag(apex, (apex[0] + 80, apex[1] - 30))
    check(park.canopy_profile[0][0] == 0.0 and park.canopy_profile[0][1] > CANOPY_PROFILE[0][1])
    controls = {name: bounds for name, bounds, _ in r._carousel_controls()}
    for name in ('car_horses+', 'car_sectors-', 'car_hueA+', 'car_speed+'):
        press(center(controls[name]))
    check(park.carousel_horses == 9 and park.carousel_sectors == 10 and park.carousel_speed == 30)
    check(abs(park.canopy_colors[0][0] - 16.0) < 1e-9)
    t = r.carousel_t
    key(pygame.K_RIGHTBRACKET)
    check(abs(r.carousel_t - t - 0.05) < 1e-9)
    draw()


test('Perfil del techo, parámetros, tono HSV y t del carrusel', carousel_editor)


def carousel_test():
    app._act('carousel')
    key(pygame.K_c)
    check(app.rider_camera and r.onboard_ride == 2)
    key(pygame.K_TAB)
    check(r.onboard_seat(park) < park.carousel_horses)
    draw()
    app._board(2)
    app._act('carousel')
    key(pygame.K_r)
    check(park.canopy_profile == list(CANOPY_PROFILE) and park.canopy_colors == list(CANOPY_COLORS)
          and park.carousel_horses == 8)


test('Probar caballo y restauración del carrusel', carousel_test)

# ---------------------------------------------------------------- constructor del parque


def build_cell(cell):
    x, y, w, h = r._cells_rect(cell, (1, 1))
    return x + w / 2, y + h / 2


def build_tool(tool):
    bounds = {name: rect for name, rect, _ in r._build_tool_buttons()}[tool]
    press(center(bounds))
    release(center(bounds))


def build_rules():
    app._act('build')
    park.layout.clear()
    build_tool('kiosk')
    press(build_cell((5, 5)))
    kiosk = park.layout.first('kiosk')
    check(kiosk is not None and (5, 5) in kiosk.cells())
    press(build_cell((5, 5)))
    check(park.layout.count('kiosk') == 1 and r.build_message[1], 'Debe rechazar la superposición')
    press(build_cell((0, 0)))
    check(park.layout.count('kiosk') == 1 and r.build_message[1], 'Debe rechazar salir del terreno')
    build_tool('carousel')
    press(build_cell((20, 10)))
    check(park.layout.has('carousel') and r.build_tool == 'select')
    build_tool('carousel')
    check(r.build_tool == 'select' and r.build_message[1], 'Solo un carrusel')
    occupancy = {cell: item.ident for item in park.layout.items for cell in item.cells()}
    check(park.layout.occupancy == occupancy)
    draw()
    return f'{len(park.layout.items)} objetos, {len(park.layout.occupancy)} celdas ocupadas'


test('Constructor: colocar, choques, límites y atracción única', build_rules)


def build_edit():
    app._act('build')
    carousel = park.layout.first('carousel')
    start = carousel.cell
    drag(build_cell(start), build_cell((start[0] + 4, start[1])))
    check(carousel.cell == (start[0] + 4, start[1]), 'Arrastrar mueve el objeto')
    kiosk = park.layout.first('kiosk')
    drag(build_cell(carousel.cell), build_cell(kiosk.cell))
    check(carousel.cell == (start[0] + 4, start[1]) and r.build_message[1], 'No se mueve sobre otro objeto')
    press(build_cell(carousel.cell))
    release(build_cell(carousel.cell))
    key(pygame.K_r)
    check(carousel.rotation == 1)
    x, z = carousel.to_world((1.0, 0.0))
    cx, cz = carousel.center()
    check(abs(x - cx) < 1e-9 and abs(z - cz - 1.0) < 1e-9, 'M = T · R gira 90° en el plano')
    key(pygame.K_DELETE)
    check(not park.layout.has('carousel'))
    entrance = park.layout.first('entrance')
    press(build_cell(entrance.cell))
    key(pygame.K_DELETE)
    check(park.layout.has('entrance'), 'La entrada es fija')
    hull = park.hull
    check(any(abs(z - 13.04) < 1e-9 for _, z in hull), 'El cerco llega a la portada')
    draw()


test('Constructor: mover, girar con su matriz, borrar y cerco automático', build_edit)


def build_visitors():
    app._act('build')
    layout = park.layout
    layout.clear()
    start, turn, end = (9, 9), (10, 9), (10, 10)
    build_tool('visitor')
    press(build_cell(start))
    release(build_cell(start))
    check(not layout.visitors and r.build_message[1], 'La persona debe partir de un camino')
    for cell in (start, turn, end):
        layout.add('path', cell)
    press(build_cell(start))
    release(build_cell(start))
    visitor = layout.visitors[start]
    check(layout.item_at(start).kind == 'path', 'La persona comparte la celda con el camino')
    origin, _, walking = layout.visitor_pose(start, 0)
    corner, heading, _ = layout.visitor_pose(start, 1.5 / 1.05)
    returned, _, _ = layout.visitor_pose(start, 4 / 1.05)
    check(walking and math.isclose(corner[0] - origin[0], 1)
          and math.isclose(corner[1] - origin[1], 0.5) and heading == 0 and returned == origin)
    draw()
    app._act('park')
    draw()
    app._act('build')
    build_tool('select')
    drag(build_cell(start), build_cell(end))
    check(layout.visitors.get(end) is visitor and start not in layout.visitors)
    layout.remove(layout.item_at(turn).ident)
    check(not layout.visitor_pose(end, 2)[2], 'Un tramo aislado deja a la persona quieta')
    build_tool('path')
    press(build_cell(end), 3)
    release(build_cell(end), 3)
    check(not layout.visitors and layout.item_at(end) is None)
    build_tool('select')


test('Personas: colocar, caminar con giro y retorno, mover y borrar con el camino', build_visitors)


def build_fast_paths():
    park.layout.clear()
    app._act('build')
    build_tool('path')
    layout = park.layout
    start, corner, end = (3, 4), (10, 4), (15, 9)
    # Una sola notificación de arrastre y un cambio de posición al soltar.
    press(build_cell(start))
    event(pygame.MOUSEMOTION, pos=to_physical(build_cell(corner)), rel=(70, 0), buttons=(1, 0, 0))
    release(build_cell(end))
    paths = {item.cell for item in layout.items if item.kind == 'path'}
    check(all((column, 4) in paths for column in range(3, 11)))
    path_length = abs(start[0] - end[0]) + abs(start[1] - end[1])
    _, _, walking = layout.visitor_pose(start, 0)
    point, _, _ = layout.visitor_pose(start, path_length / 1.05)
    check(walking and point == layout.item_at(end).center(), 'La diagonal conecta los extremos por lados')
    press(build_cell(end), 3)
    event(pygame.MOUSEMOTION, pos=to_physical(build_cell(corner)), rel=(-50, 50), buttons=(0, 0, 1))
    release(build_cell(start), 3)
    check(not layout.has('path'))


test('Caminos continuos al arrastrar rápido o en diagonal; el borrado sigue el mismo trazado', build_fast_paths)


def cancel_build_action():
    park.layout = example_layout()
    app._act('build')
    build_tool('select')
    app._act('build_clear')
    key(pygame.K_ESCAPE)
    app._act('build')
    app._act('build_clear')
    check(park.layout.has('coaster'), 'Esc cancela la confirmación anterior')
    kiosk = park.layout.first('kiosk')
    original = kiosk.cell
    press(build_cell(kiosk.cell))
    event(pygame.WINDOWFOCUSLOST)
    release(build_cell((4, 22)))
    check(kiosk.cell == original and r.build_drag is None)
    build_tool('path')
    press(build_cell((1, 22)))
    check(park.layout.item_at((1, 22)).kind == 'path')
    key(pygame.K_ESCAPE)
    release(build_cell((6, 22)))
    check(park.layout.item_at((6, 22)) is None, 'Soltar el ratón tras Esc no prolonga el camino')


test('Esc y la pérdida de foco cancelan la confirmación o el arrastre pendiente', cancel_build_action)


def build_garden():
    layout = park.layout
    layout.clear()
    garden = layout.add('garden', (10, 10), 1)
    octagon = [garden.to_world((1.32 * math.cos(math.tau * (i + 0.5) / 8), 1.32 * math.sin(math.tau * (i + 0.5) / 8)))
               for i in range(8)]
    tiles = fill_tiles(octagon)
    check(len(tiles) > 0)
    check(all(abs(x / TILE - round(x / TILE)) < 1e-9 for x, _ in tiles))
    x0, z0 = garden.corners()[0]
    check(all(x0 <= x <= x0 + 3 and z0 <= z <= z0 + 3 for x, z in tiles), 'Las baldosas quedan en su lote')
    draw()
    return f'{len(tiles)} baldosas'


test('Cantero: octágono transformado y relleno scan-line', build_garden)


def build_kiosk():
    report = architecture.KIOSK_ROOF.report()
    check((report['V'], report['E'], report['F'], report['chi']) == (6, 9, 5, 2) and report['valid'])
    normals = [brep.face_normal(architecture.KIOSK_ROOF, face) for face in architecture.KIOSK_ROOF.faces]
    check(all(abs(math.hypot(*n) - 1) < 1e-9 for n in normals))


test('Techo de caseta como B-rep válido con normales de Newell', build_kiosk)


def build_files():
    app.save_path = Path(tempfile.mkdtemp()) / 'partidas' / 'mi_parque.json'
    park.layout = example_layout()
    before = park.layout.to_dict()
    app._act('build_save')
    check(app.save_path.is_file())
    app._act('build_clear')
    app._act('build_clear')
    check(len(park.layout.items) == 1)
    app._act('build_load')
    check(park.layout.to_dict() == before)
    app.save_path.write_text('{dañado', encoding='utf-8')
    app._act('build_load')
    check(park.layout.to_dict() == before and r.build_message[1], 'Un archivo dañado no cambia el parque')
    app._act('park')
    draw()


test('Guardar, vaciar, cargar y archivo dañado', build_files)


def load_editor_selection():
    app._act('build')
    current = park.to_dict()
    r.coaster_selected = len(park.control_points) - 1
    check(r.coaster_selected >= 6)
    smaller = {**current, 'coaster': current['coaster'][:6]}
    app.save_path.write_text(json.dumps(smaller), encoding='utf-8')
    app._act('build_load')
    check(len(park.control_points) == 6 and r.coaster_selected is None)
    app._act('coaster')
    key(pygame.K_RIGHTBRACKET)
    draw()
    app._act('build')
    app.save_path.write_text(json.dumps(current), encoding='utf-8')
    app._act('build_load')


test('Cargar una pista más corta limpia la selección anterior del editor', load_editor_selection)


def placed_rides():
    park.layout = example_layout()
    app._act('park')
    wheel = park.ride_item('wheel')
    app._focus(1)
    target, _, _, _ = r.ride_view(park, 1)
    cx, cz = wheel.center()
    check(abs(target[0] - cx) < 1e-9 and abs(target[2] - cz) < 1e-9)
    park.layout.remove(park.ride_item('carousel').ident)
    app._focus(2)
    app._board(2)
    check(r.selected_ride == 1 and not app.rider_camera, 'Una atracción ausente no se puede ver ni subir')
    draw()
    park.layout = example_layout()
    app._focus(None)


test('Atracciones ubicadas por el usuario y atracciones ausentes', placed_rides)

# ---------------------------------------------------------------- geometría


def raster_octants():
    for fn in (raster.basic_line, raster.dda_line, raster.bresenham_line):
        for end in ((5, 3), (-5, 3), (5, -3), (-5, -3), (0, 5), (5, 0), (0, 0)):
            points = fn((0, 0), end)
            check(points[0] == (0, 0) and points[-1] == end)
    for end in ((5, 3), (-5, 3), (0, 5), (5, 0)):
        check(all(0 < c <= 1 for _, _, c in raster.coverage_line((0, 0), end)))
    for fn in (raster.bresenham_circle, raster.midpoint_circle):
        check(fn((0, 0), 0) == [(0, 0)])
        try:
            fn((0, 0), -1)
        except ValueError:
            pass
        else:
            raise AssertionError('Radio negativo aceptado')


test('Rasterización de rectas en todos los octantes y circunferencias', raster_octants)


def fill():
    def inside(polygon, x, y):
        result = False
        for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                result = not result
        return result
    for polygon in ([(0.3, 0.2), (9.7, 1.4), (6.1, 8.8), (2.2, 5.3)],
                    [(0.5, 0.5), (8.5, 0.5), (8.5, 8.5), (4.5, 3.5), (0.5, 8.5)]):
        filled = set(raster.scanline_fill(polygon))
        expected = {(x, y) for x in range(-1, 12) for y in range(-1, 12) if inside(polygon, x, y)}
        check(filled == expected, 'Relleno distinto de la regla par-impar')


test('Relleno scan-line frente a la regla par-impar', fill)


def polygon_clip():
    square = [(0, 0), (10, 0), (10, 10), (0, 10)]
    check(abs(clipping.polygon_area(clipping.sutherland_hodgman([(-5, -5), (15, 5), (5, 15)], square)) - 87.5) < 1e-9)
    check(clipping.sutherland_hodgman([(20, 20), (30, 20), (25, 30)], square) == [])


test('Recorte de polígonos Sutherland–Hodgman', polygon_clip)


def hull_test():
    check(hull.graham_scan([]) == [] and hull.graham_scan([(0, 0)]) == [(0, 0)])
    check(set(hull.graham_scan([(0, 0), (1, 0), (2, 0)])) == {(0, 0), (2, 0)})
    square = [(0, 0), (4, 0), (4, 4), (0, 4)]
    check(set(hull.graham_scan(square + [(2, 2), (1, 3)])) == set(square))


test('Graham: casos degenerados y puntos interiores descartados', hull_test)


def matrices():
    m = transforms.multiply3(transforms.translate2(1, 2), transforms.rotate2(90))
    check(math.dist(transforms.transform2((1, 0), m), (1, 3)) < 1e-9)
    for rotate in (transforms3d.rotation_x, transforms3d.rotation_y, transforms3d.rotation_z):
        m = transforms3d.multiply4(rotate(-37), rotate(37))
        check(math.dist(transforms3d.transform_point((1, 2, 3), m), (1, 2, 3)) < 1e-9)
    m = transforms3d.multiply4(transforms3d.translation3(1, 0, 0), transforms3d.scale3(2, 3, 4))
    check(transforms3d.transform_point((1, 1, 1), m) == (3, 3, 4))


test('Matrices 2D y 3D: composición y giros inversos', matrices)


def colors():
    for rgb in ((0, 0, 0), (1, 1, 1), (1, 0, 0), (0, 1, 0), (0, 0, 1), (0.2, 0.3, 0.4)):
        check(math.dist(color_models.hsv_to_rgb(color_models.rgb_to_hsv(rgb)), rgb) < 1e-12)


test('Conversión de color RGB y HSV de ida y vuelta', colors)


def csg_tests():
    a, b = csg.Circle(0, 0, 1), csg.Box(1, 0, 1, 1)
    check((a | b).contains((1.8, 0)) and (a & b).contains((0.5, 0)) and (a - b).contains((-0.5, 0)))
    segments, triangles = csg.polygonize(csg.Circle(0, 0, 1), (-1.5, -1.5, 1.5, 1.5), 0.03)
    check(abs(csg.area(triangles) - math.pi) < 0.01 * math.pi)
    architecture.vault_mesh.cache_clear()
    segments, triangles = architecture.vault_mesh()
    expected = math.pi / 2 * (architecture.VAULT_OUTER ** 2 - architecture.VAULT_INNER ** 2)
    check(abs(csg.area(triangles) - expected) < 0.01 * expected)
    return {'segmentos': len(segments), 'triangulos': len(triangles)}


test('CSG: operaciones, marching squares y bóveda', csg_tests)


def patch():
    flat = [[(i, 2.0, j) for j in range(4)] for i in range(4)]
    check(abs(surfaces.bezier_patch_point(flat, 0.37, 0.81)[1] - 2) < 1e-12)
    check(abs(abs(surfaces.bezier_patch_normal(flat, 0.4, 0.6)[1]) - 1) < 1e-12)


test('Superficie de Bézier de los toldos: plano y normal', patch)


def brep_topology():
    for solid, chi, genus in ((brep.box(1, 2, 3), 2, 0), (brep.kiosk(), 2, 0), (brep.frame(), 0, 1), (brep.gable(), 2, 0)):
        report = solid.report()
        check(report['valid'] and report['chi'] == chi and report['genus'] == genus)
    box = brep.box(1, 1, 1)
    check(brep.BRep(box.vertices, box.faces[:-1]).report()['open_edges'] == 4)


test('B-rep: semiaristas y fórmula de Euler', brep_topology)


def textures():
    folder = Path(tempfile.mkdtemp())
    broken = folder / 'roto.png'
    broken.write_bytes(b'no es una imagen')
    check(load_texture(broken) is None and load_texture(folder / 'falta.png') is None)
    handle = load_texture(args.project / 'assets/textures/brick_sample.png')
    check(bool(glIsTexture(handle)))
    glDeleteTextures([handle])


test('Carga de textura real y archivos dañados o ausentes', textures)


def exit_path():
    app.running = True
    app._act('park')
    app._board(0)
    key(pygame.K_ESCAPE)
    check(not app.rider_camera and app.running)
    app._act('build')
    key(pygame.K_ESCAPE)
    check(app.view == 'park' and app.running)
    key(pygame.K_ESCAPE)
    check(not app.running)
    app.running = True
    event(pygame.QUIT)
    check(not app.running)


test('Esc baja, vuelve al parque y finalmente cierra', exit_path)

pygame.quit()
payload = {'date': time.strftime('%Y-%m-%d'), 'project': str(args.project.resolve()), 'tests': results,
           'passed': sum(t['status'] == 'pass' for t in results),
           'failed': sum(t['status'] == 'fail' for t in results)}
(OUT / 'functional_results.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'passed': payload['passed'], 'failed': payload['failed']}))
