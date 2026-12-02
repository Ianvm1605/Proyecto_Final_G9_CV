"""Crea los diagramas del informe y los recortes legibles de las capturas originales (requiere Pillow).

Uso: python docs/informes/generar_figuras.py   (después de capturar_app.py)
Los recortes no alteran los píxeles: solo seleccionan zonas de las capturas de 1360 × 820.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FIGURES = Path(__file__).resolve().parent / 'fuente' / 'figuras'
INK, FILL, SOFT, ACCENT = (16, 41, 74), (227, 238, 250), (245, 248, 252), (253, 239, 228)
WIDTH, HEIGHT = 1360, 820
SCENE = (0, 64, 1060, 768)          # vista 3D de la página Parque, sin paneles
SIDEBAR = (1060, 64, 1360, 610)     # tarjetas de atracciones y panel Vista


def font(size, bold=False):
    return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size)


def box(draw, rect, title, lines=(), fill=FILL):
    x0, y0, x1, y1 = rect
    draw.rounded_rectangle(rect, radius=14, fill=fill, outline=INK, width=3)
    y = (y0 + y1 - 40 - 32 * len(lines)) / 2
    draw.text(((x0 + x1) / 2, y + 18), title, font=font(30, True), fill=INK, anchor='mm')
    for index, line in enumerate(lines):
        draw.text(((x0 + x1) / 2, y + 56 + 32 * index), line, font=font(25), fill=INK, anchor='mm')


def arrow(draw, start, end):
    draw.line((start, end), fill=INK, width=4)
    (x0, y0), (x1, y1) = start, end
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    draw.polygon([(x1, y1), (x1 - 18 * ux - 9 * uy, y1 - 18 * uy + 9 * ux),
                  (x1 - 18 * ux + 9 * uy, y1 - 18 * uy - 9 * ux)], fill=INK)


def canvas(height):
    image = Image.new('RGB', (1600, height), 'white')
    return image, ImageDraw.Draw(image)


def architecture():
    """Flechas = dependencias de importación entre capas."""
    image, draw = canvas(800)
    box(draw, (550, 20, 1050, 150), 'Coordinación', ('main.py, app.py',))
    box(draw, (20, 250, 500, 450), 'Estado de la escena', ('scene/park.py', 'scene/plan.py'))
    box(draw, (560, 250, 1040, 450), 'Presentación', ('rendering/: páginas,', 'editores y tema'))
    box(draw, (1100, 250, 1580, 450), 'Modelos 3D', ('rides/, scenery/',))
    box(draw, (20, 600, 500, 760), 'Geometría', ('geometry/ (sin OpenGL)',), SOFT)
    box(draw, (560, 600, 1040, 760), 'OpenGL y Pygame', ('bibliotecas externas',), SOFT)
    box(draw, (1100, 600, 1580, 760), 'Recursos', ('assets.py, assets/',), SOFT)
    for start, end in (((700, 150), (300, 250)), ((800, 150), (800, 250)), ((260, 450), (260, 600)),
                       ((800, 450), (800, 600)), ((1040, 350), (1100, 350)), ((600, 450), (440, 600)),
                       ((1340, 450), (1340, 600)), ((1150, 450), (980, 600)), ((560, 350), (500, 350))):
        arrow(draw, start, end)
    image.save(FIGURES / 'd1_arquitectura.png')


def frame_flow():
    image, draw = canvas(280)
    steps = (('Reloj', ('Δt; hasta 60', 'cuadros/s')), ('Eventos', ('teclado y ratón',)),
             ('Actualización', ('ParkModel.tick', 'y cámara')), ('Dibujo', ('página activa',)),
             ('Presentación', ('display.flip',)))
    for index, (title, lines) in enumerate(steps):
        x = 15 + index * 320
        box(draw, (x, 50, x + 270, 230), title, lines)
        if index:
            arrow(draw, (x - 50, 140), (x, 140))
    image.save(FIGURES / 'd2_ciclo.png')


def coaster_chain():
    image, draw = canvas(550)
    top = (('Controles', ('(x, z) y altura',)), ('B-spline cúbica', ('periódica',)),
           ('Muestras', ('polilínea 3D',)), ('Distancias', ('longitud acumulada',)))
    for index, (title, lines) in enumerate(top):
        x = 15 + index * 405
        box(draw, (x, 30, x + 355, 190), title, lines)
        if index:
            arrow(draw, (x - 50, 110), (x, 110))
    bottom = (('Velocidad v(s)', ('cadena, energía', 'y frenos')), ('Progreso q', ('avance v·Δt / L',)),
              ('Posición', ('rumbo, pendiente', 'y peralte')), ('Representación', ('tres vagones y', 'cámara a bordo')))
    for index, (title, lines) in enumerate(bottom):
        x = 15 + index * 405
        box(draw, (x, 340, x + 355, 520), title, lines, ACCENT if index == 0 else SOFT)
        if index:
            arrow(draw, (x - 50, 430), (x, 430))
    draw.line(((1408, 190), (1408, 265), (192, 265)), fill=INK, width=4)
    arrow(draw, (192, 265), (192, 340))
    image.save(FIGURES / 'd3_montana.png')


def frames(middle_share, preview_share):
    """Misma distribución que EditorPageMixin.editor_frames a 1360 × 820."""
    margin, top, bottom = 24, 138, HEIGHT - 22
    split = round(WIDTH * 0.56)
    board = (margin, top, split, bottom)
    column_x = split + 14
    total = bottom - top
    preview_h, middle_h = round(total * preview_share), round(total * middle_share)
    preview = (column_x, top, WIDTH - margin, top + preview_h)
    middle = (column_x, top + preview_h + 10, WIDTH - margin, top + preview_h + 10 + middle_h)
    info = (column_x, middle[3] + 10, WIDTH - margin, bottom)
    return board, preview, middle, info


def crops():
    def open_(name):
        return Image.open(FIGURES / f'{name}.png').convert('RGB')

    coaster, wheel = frames(0.29, 0.44), frames(0.28, 0.38)
    carousel, plan = frames(0.28, 0.40), frames(0.30, 0.40)
    for name in ('02_parque_noche', '03_ortografica', '04_camara_vagon', '10_cabina', '15_parterre_3d',
                 '16_malla', '18_boveda', '19_toldo'):
        open_(name).crop(SCENE).save(FIGURES / f'r_{name}.png')
    open_('05_parque_seleccion').crop(SIDEBAR).save(FIGURES / 'r_05_panel.png')
    image = open_('07_montana_sin_energia')
    image.crop(coaster[0]).save(FIGURES / 'r_07_planta.png')
    image.crop(coaster[2]).save(FIGURES / 'r_07_perfil.png')
    image = open_('08_editor_rueda')
    image.crop(wheel[0]).save(FIGURES / 'r_08_rueda.png')
    image.crop(wheel[3]).save(FIGURES / 'r_08_matrices.png')
    open_('09_rueda_baja_resolucion').crop(wheel[0]).save(FIGURES / 'r_09_aliasing.png')
    image = open_('12_carrusel_editado')
    image.crop(carousel[0]).save(FIGURES / 'r_12_carrusel.png')
    image.crop(carousel[1]).save(FIGURES / 'r_12_vista.png')
    image = open_('13_editor_plano')
    image.crop(plan[0]).save(FIGURES / 'r_13_plano.png')
    image.crop(plan[2]).save(FIGURES / 'r_13_panel.png')
    open_('14_plano_caseta').crop(plan[2]).save(FIGURES / 'r_14_caseta.png')
    open_('20_plano_diseno').crop(plan[0]).save(FIGURES / 'r_20_plano_diseno.png')
    image = open_('21_plano_persona')
    image.crop(plan[2]).save(FIGURES / 'r_21_persona_panel.png')
    image.crop(plan[1]).save(FIGURES / 'r_21_persona_vista.png')
    open_('22_parque_diseno').crop(SCENE).save(FIGURES / 'r_22_parque_diseno.png')


def main_screen():
    """Pantalla principal numerada para el instructivo de uso."""
    image = Image.open(FIGURES / '01_parque_dia.png').convert('RGB')
    draw = ImageDraw.Draw(image)
    zones = (((206, 4, 930, 58), (960, 30)), ((8, 66, 1040, 766), (540, 120)), ((1076, 70, 1356, 412), (1050, 240)),
             ((1076, 440, 1356, 598), (1050, 520)), ((6, 774, 1356, 816), (560, 795)))
    for number, (box, (cx, cy)) in enumerate(zones, start=1):
        draw.rectangle(box, outline=(232, 106, 38), width=4)
        draw.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=(232, 106, 38), outline=(255, 255, 255), width=3)
        draw.text((cx, cy), str(number), font=font(28, True), fill=(255, 255, 255), anchor='mm')
    image.save(FIGURES / 'i1_pantalla_principal.png')


if __name__ == '__main__':
    architecture()
    frame_flow()
    coaster_chain()
    crops()
    main_screen()
