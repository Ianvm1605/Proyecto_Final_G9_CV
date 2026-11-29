"""Capturas reproducibles de la aplicación Pygame/OpenGL (las dependencias deben estar instaladas)."""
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
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
app = ParkApplication()
app.renderer.resize(size)
app.park.tick(8.0)
records = []

def save(name, draw):
    pygame.event.pump()
    draw()
    glFinish()
    assert glGetError() == GL_NO_ERROR, name
    glReadBuffer(GL_BACK)
    data = glReadPixels(0, 0, *size, GL_RGB, GL_UNSIGNED_BYTE)
    surface = pygame.image.frombytes(data, size, 'RGB', True)
    pygame.image.save(surface, str(out / (name + '.png')))
    records.append(name)

try:
    save('01_parque_dia', lambda: app.renderer.render_park(app.park, app.camera, False))
    app.renderer.day_mode = False
    save('02_parque_noche', lambda: app.renderer.render_park(app.park, app.camera, False))
    app.renderer.day_mode = True
    app.renderer.perspective = False
    save('03_ortografica', lambda: app.renderer.render_park(app.park, app.camera, False))
    app.renderer.perspective = True
    app.renderer.selected_ride = 0
    save('04_camara_vagon', lambda: app.renderer.render_park(app.park, app.camera, True))
    for index, name in enumerate(['05_editor_plano', '06_rasterizacion', '07_curvas', '08_matrices2d', '09_matrices3d', '10_color']):
        app.renderer.editor_layer = index
        app.renderer.editor_transform = 2
        app.renderer.editor_transform3d = 3
        save(name, lambda: app.renderer.render_editor(app.park, False))
    app.renderer.editor_layer = 3
    save('11_recorte', lambda: app.renderer.render_editor(app.park, True))
    app.renderer.wireframe = True
    save('12_malla', lambda: app.renderer.render_park(app.park, app.camera, False))
    app.renderer.wireframe = False
    save('13_temario', app.renderer.render_lessons)
    save('14_diagnostico', app.renderer.render_help)
    app.renderer.editor_layer = 1
    save('15_raster_recorte', lambda: app.renderer.render_editor(app.park, True))
    app.renderer.editor_layer, app.renderer.editor_patch = 6, 0
    save('16_superficie', lambda: app.renderer.render_editor(app.park, False))
    app.renderer.editor_layer, app.renderer.editor_csg = 7, 3
    save('17_csg', lambda: app.renderer.render_editor(app.park, False))
    app.renderer.editor_layer, app.renderer.editor_zone_window = 8, 0
    save('20_zonas', lambda: app.renderer.render_editor(app.park, False))
    app.renderer.editor_layer, app.renderer.editor_brep = 9, 0
    save('21_brep', lambda: app.renderer.render_editor(app.park, False))
    app.renderer.selected_ride = None
    views = {
        '18_boveda': {'yaw': 2.8, 'pitch': 0.2, 'distance': 6.2, 'target': (0.0, 1.2, 8.9)},
        '19_toldo': {'yaw': 0.5, 'pitch': 0.16, 'distance': 3.7, 'target': (10.4, 1.7, 8.6)},
    }
    for name, camera in views.items():
        save(name, lambda camera=camera: app.renderer.render_park(app.park, camera, False))
    manifest = {
        'python': sys.version, 'pygame': pygame.version.ver,
        'opengl': app.renderer.gl_version, 'gpu': app.renderer.gl_device,
        'size': list(size), 'captures': records,
        'track_length': app.park.track_length, 'controls': len(app.park.control_points),
        'samples': len(app.park.track_3d), 'stencil': bool(app.renderer.stencil_available),
        'revision': 'Superficies, CSG, recorte de polígonos, relleno scan-line y B-rep',
    }
    (out / 'capturas.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'captures': len(records), 'size': size, 'opengl_errors': 0}))
finally:
    pygame.quit()
