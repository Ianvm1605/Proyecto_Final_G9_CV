"""Crea los diagramas del informe y los recortes legibles de las capturas originales (requiere Pillow)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FIGURES = Path(__file__).resolve().parent / 'fuente' / 'figuras'
INK, FILL, SOFT = (20, 30, 40), (232, 239, 247), (246, 246, 246)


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
    image, draw = canvas(760)
    box(draw, (550, 20, 1050, 150), 'Coordinación', ('main.py, app.py',))
    box(draw, (40, 260, 500, 420), 'Estado de la escena', ('scene/park.py',))
    box(draw, (570, 260, 1030, 420), 'Presentación', ('rendering/',))
    box(draw, (1100, 260, 1560, 420), 'Modelos 3D', ('rides/, scenery/',))
    box(draw, (40, 560, 500, 720), 'Geometría', ('geometry/ (sin OpenGL)',), SOFT)
    box(draw, (570, 560, 1030, 720), 'OpenGL y Pygame', ('bibliotecas externas',), SOFT)
    box(draw, (1100, 560, 1560, 720), 'Recursos', ('assets.py, assets/',), SOFT)
    for start, end in (((700, 150), (300, 260)), ((800, 150), (800, 260)), ((270, 420), (270, 560)),
                       ((800, 420), (800, 560)), ((1030, 340), (1100, 340)), ((600, 420), (440, 560)),
                       ((1330, 420), (1330, 560)), ((1150, 420), (980, 560))):
        arrow(draw, start, end)
    image.save(FIGURES / 'd1_arquitectura.png')


def frame_flow():
    image, draw = canvas(280)
    steps = (('Reloj', ('Δt; hasta 60', 'cuadros/s')), ('Eventos', ('teclado y ratón',)),
             ('Actualización', ('ParkModel.tick', 'y cámara')), ('Dibujo', ('vista activa',)),
             ('Presentación', ('display.flip',)))
    for index, (title, lines) in enumerate(steps):
        x = 15 + index * 320
        box(draw, (x, 50, x + 270, 230), title, lines)
        if index:
            arrow(draw, (x - 50, 140), (x, 140))
    image.save(FIGURES / 'd2_ciclo.png')


def coaster_chain():
    image, draw = canvas(550)
    top = (('25 controles', ('(x, z) y altura',)), ('B-spline cúbica', ('periódica',)),
           ('501 muestras', ('polilínea 3D',)), ('Distancias', ('longitud acumulada',)))
    for index, (title, lines) in enumerate(top):
        x = 15 + index * 405
        box(draw, (x, 30, x + 355, 190), title, lines)
        if index:
            arrow(draw, (x - 50, 110), (x, 110))
    bottom = (('Progreso q', ('ritmo según', 'pendiente y estación')), ('Posición', ('interpolación',)),
              ('Orientación', ('rumbo, pendiente', 'y peralte')), ('Representación', ('tres vagones y', 'cámara a bordo')))
    for index, (title, lines) in enumerate(bottom):
        x = 15 + index * 405
        box(draw, (x, 340, x + 355, 520), title, lines, SOFT)
        if index:
            arrow(draw, (x - 50, 430), (x, 430))
    draw.line(((1408, 190), (1408, 265), (598, 265)), fill=INK, width=4)
    arrow(draw, (598, 265), (598, 340))
    image.save(FIGURES / 'd3_montana.png')


def crops():
    """Recorta la zona útil del editor (capturas de 1360 × 820) sin alterar sus píxeles."""
    board, profile, matrix = (190, 190, 812, 778), (1018, 536, 1320, 782), (1018, 662, 1320, 772)
    for name, side in (('05_editor_plano', profile), ('07_curvas', profile), ('08_matrices2d', matrix),
                       ('09_matrices3d', matrix), ('06_rasterizacion', None), ('15_raster_recorte', None),
                       ('11_recorte', None), ('10_color', None),
                       ('16_superficie', None), ('17_csg', None),
                       ('20_zonas', None), ('21_brep', None)):
        source = Image.open(FIGURES / f'{name}.png').convert('RGB')
        left = source.crop((190, 190, 812, 560) if name == '10_color' else board)
        result = left
        if side == matrix:
            # La matriz se amplía y se coloca debajo del plano.
            extra = source.crop(side)
            extra = extra.resize((left.width, round(extra.height * left.width / extra.width)), Image.LANCZOS)
            result = Image.new('RGB', (left.width, left.height + extra.height + 8), (17, 24, 22))
            result.paste(left, (0, 0))
            result.paste(extra, (0, left.height + 8))
        elif side:
            extra = source.crop(side)
            result = Image.new('RGB', (left.width + extra.width + 12, left.height), (17, 24, 22))
            result.paste(left, (0, 0))
            result.paste(extra, (left.width + 12, left.height - extra.height))
        result.save(FIGURES / f'r_{name}.png')


if __name__ == '__main__':
    architecture()
    frame_flow()
    coaster_chain()
    crops()
