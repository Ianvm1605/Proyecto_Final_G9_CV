"""Capturas reproducibles de la aplicación Pygame/OpenGL (las dependencias deben estar instaladas).

Uso: python docs/informes/capturar_app.py --project . --output docs/informes/fuente/figuras
Cada estado se dibuja con la misma función que usa la aplicación y se lee del búfer
trasero antes de presentarlo, de modo que la imagen es el framebuffer real.
"""
import argparse
import json
import os
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--project', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--width', type=int, default=1360)
parser.add_argument('--height', type=int, default=820)
args = parser.parse_args()

sys.path.insert(0, str(args.project.resolve()))
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
import pygame
from OpenGL.GL import GL_BACK, GL_NO_ERROR, GL_RGB, GL_UNSIGNED_BYTE, glFinish, glGetError, glReadBuffer, glReadPixels

from park3d.app import ParkApplication

size = (args.width, args.height)
mode = pygame.display.set_mode
pygame.display.set_mode = lambda _, flags, *a, **kw: mode(size, flags | pygame.HIDDEN, *a, **kw)
pygame.display.flip = lambda: None          # se lee el búfer trasero antes de presentarlo
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
app = ParkApplication()
app.renderer.resize(size)
app.park.tick(6.0)
r, park = app.renderer, app.park
records = []


def save(name):
    pygame.event.pump()
    app._draw()
    glFinish()
    assert glGetError() == GL_NO_ERROR, name
    glReadBuffer(GL_BACK)
    data = glReadPixels(0, 0, *size, GL_RGB, GL_UNSIGNED_BYTE)
    pygame.image.save(pygame.image.frombytes(data, size, 'RGB', True), str(out / (name + '.png')))
    records.append(name)


def settle(seconds=3.0):
    for _ in range(int(seconds * 30)):
        app._update_camera(1 / 30)


def look(target, yaw, pitch, distance):
    app._focus(None)
    app.camera_goal = {'yaw': yaw, 'pitch': pitch, 'distance': distance, 'target': target}
    settle()


try:
    # Página Parque
    save('01_parque_dia')
    r.day_mode = False
    save('02_parque_noche')
    r.day_mode = True
    r.perspective = False
    save('03_ortografica')
    r.perspective = True
    app._board(0)
    save('04_camara_vagon')
    app._board(0)
    app._focus(0)
    settle()
    save('05_parque_seleccion')
    r.wireframe = True
    app._focus(None)
    settle()
    save('16_malla')
    r.wireframe = False

    # Editor de la montaña rusa
    app._act('coaster')
    r.coaster_selected = 3
    save('06_editor_montana')
    for index in (11, 12, 13):
        park.move_control_height(index, 7.0)
    r.coaster_selected = 12
    save('07_montana_sin_energia')
    park.reset_track()
    r.coaster_selected = None

    # Editor de la rueda
    app._act('wheel')
    save('08_editor_rueda')
    for action in ('wheel_radius+', 'wheel_radius+', 'wheel_radius+', 'wheel_count+', 'wheel_count+',
                   'wheel_res-', 'wheel_res-', 'wheel_res-', 'wheel_line', 'wheel_aa', 'wheel_circle'):
        app._act(action)
    save('09_rueda_baja_resolucion')
    app._act('wheel_test')
    save('10_cabina')
    app._board(1)
    app._act('wheel')
    app._act('wheel_reset')
    r.wheel_resolution, r.wheel_circle, r.wheel_line, r.wheel_antialias = 3, 0, 0, False

    # Editor del carrusel
    app._act('carousel')
    save('11_editor_carrusel')
    park.move_canopy_point(0, (0, 4.1))
    park.move_canopy_point(1, (1.2, 4.0))
    r.carousel_t = 0.35
    for action in ('car_horses+', 'car_horses+', 'car_sectors-', 'car_sectors-', 'car_hueA+', 'car_hueA+',
                   'car_hueA+', 'car_hueB-', 'car_hueB-', 'car_hueB-'):
        app._act(action)
    save('12_carrusel_editado')
    app._act('car_reset')
    r.carousel_t = 0.5

    # Constructor y visitantes
    app._act('build')
    r.build_selected = park.layout.visitors[(19, 22)].ident
    save('13_editor_plano')
    r.build_selected = park.layout.first('kiosk').ident
    save('14_plano_caseta')
    r.build_selected = None
    app._act('park')
    x, z = park.layout.visitor_pose((19, 22), park.elapsed)[0]
    look((x, 0.9, z), 1.4, 0.45, 6.0)
    save('15_parterre_3d')

    # Ayuda y detalles del escenario
    app._act('help')
    save('17_ayuda')
    app._act('park')
    look((0.0, 1.2, 8.9), 2.8, 0.2, 6.2)
    save('18_boveda')
    x, z = park.layout.first('kiosk').center()
    look((x, 1.7, z), 0.5, 0.16, 4.6)
    save('19_toldo')

    manifest = {
        'python': sys.version, 'pygame': pygame.version.ver,
        'opengl': r.gl_version, 'gpu': r.gl_device,
        'size': list(size), 'captures': records,
        'track_length': park.track_length, 'controls': len(park.control_points),
        'samples': len(park.track_3d), 'stencil': bool(r.stencil_available),
        'revision': 'Constructor en cuadrícula con visitantes animados',
    }
    (out / 'capturas.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'captures': len(records), 'size': list(size), 'opengl_errors': 0}))
finally:
    pygame.quit()
