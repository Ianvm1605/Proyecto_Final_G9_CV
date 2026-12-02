"""Genera el informe Word (formato APA 7) desde una fuente editable y comprueba su vigencia.

Con --instructivo genera además el instructivo básico de uso, con la misma portada y formato, desde
fuente/instructivo.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


BASE = Path(__file__).resolve().parent
SOURCE = BASE / 'fuente'
NAME = 'Informe_Final_Parque_3D_Grupo_09.docx'
GUIDE = 'Instructivo_Basico_Parque_3D_Grupo_09.docx'
TOKEN = re.compile(r'\{(fig|tab|eq):([a-z0-9_]+)\}')

# Subconjunto de LaTeX admitido en las ecuaciones.
SYMBOLS = {
    'alpha': 'α', 'beta': 'β', 'delta': 'δ', 'theta': 'θ', 'psi': 'ψ', 'phi': 'φ', 'lambda': 'λ', 'Delta': 'Δ', 'mu': 'μ',
    'varepsilon': 'ε', 'pi': 'π', 'sum': '∑', 'cdot': '·', 'times': '×', 'le': '≤', 'ge': '≥',
    'in': '∈', 'cup': '∪', 'cap': '∩', 'leftarrow': '←', 'pm': '±', 'approx': '≈', 'lfloor': '⌊', 'rfloor': '⌋', 'Vert': '‖',
    'quad': '\u2003', ',': '\u2009', ';': '\u2004', '{': '{', '}': '}', 'cdots': '⋯', 'ldots': '…',
}
FUNCTIONS = {'cos', 'sin', 'min', 'max', 'atan2', 'mod', 'clamp', 'exp'}


def _digest(path: Path) -> str:
    """SHA-256 del contenido; en los archivos de texto se normalizan los saltos de línea (CRLF y LF)."""
    content = path.read_bytes()
    if path.suffix in ('.py', '.json', '.md', '.txt'):
        content = content.replace(b'\r\n', b'\n')
    return hashlib.sha256(content).hexdigest()


def hashes(project: Path) -> dict[str, str]:
    files = list((project / 'park3d').rglob('*.py'))
    files += [project / 'main.py', project / 'requirements.txt', project / 'assets/textures/brick_sample.png']
    return {str(p.relative_to(project)).replace('\\', '/'): _digest(p)
            for p in sorted(files) if p.is_file()}


def source_hashes() -> dict[str, str]:
    return {str(p.relative_to(BASE)).replace('\\', '/'): _digest(p)
            for p in sorted(SOURCE.rglob('*')) if p.is_file()}


def omml(tex: str):
    """Convierte LaTeX básico en una ecuación nativa de Word."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tokens = re.findall(
        r'\\begin\{bmatrix\}|\\end\{bmatrix\}|\\\\|\\text\{[^{}]*\}|\\[A-Za-z]+|\\.|[{}_^&]|\d+(?:,\d+)?|.', tex)
    position = 0

    def el(tag, *children):
        node = OxmlElement('m:' + tag)
        for child in children:
            node.append(child)
        return node

    def valued(tag, value):
        node = el(tag)
        node.set(qn('m:val'), value)
        return node

    def run(text, plain=False):
        node = el('r')
        if plain:
            node.append(el('rPr', valued('sty', 'p')))
        content = el('t')
        content.text = text
        content.set(qn('xml:space'), 'preserve')
        node.append(content)
        return node

    def group():
        nonlocal position
        while tokens[position] == ' ':
            position += 1
        if tokens[position] == '{':
            position += 1
            nodes = sequence(('}',))
            position += 1
            return nodes
        return [atom()]

    def atom():
        nonlocal position
        token = tokens[position]
        position += 1
        if token == '\\frac':
            num, den = group(), group()
            return el('f', el('num', *num), el('den', *den))
        if token == '\\sqrt':
            return el('rad', el('radPr', valued('degHide', '1')), el('deg'), el('e', *group()))
        if token == '\\begin{bmatrix}':
            rows, cells = [], []
            while True:
                cells.append(sequence(('&', '\\\\', '\\end{bmatrix}')))
                separator = tokens[position]
                position += 1
                if separator != '&':
                    rows.append(cells)
                    cells = []
                if separator == '\\end{bmatrix}':
                    break
            matrix = el('m', *[el('mr', *[el('e', *cell) for cell in row]) for row in rows])
            return el('d', el('dPr', valued('begChr', '['), valued('endChr', ']')), el('e', matrix))
        if token.startswith('\\text{'):
            return run(token[6:-1], True)
        if token == '{':
            position -= 1
            return el('box', el('e', *group()))
        if token.startswith('\\'):
            name = token[1:]
            return run(name, True) if name in FUNCTIONS else run(SYMBOLS[name])
        if token == '-':
            return run('−')
        return run(token, token[0].isdigit())

    def sequence(stops=()):
        nonlocal position
        nodes = []
        while position < len(tokens) and tokens[position] not in stops:
            if tokens[position] == ' ':
                position += 1
                continue
            if tokens[position] in ('_', '^'):
                base = nodes.pop()
                scripts = {}
                while position < len(tokens) and tokens[position] in ('_', '^'):
                    kind = tokens[position]
                    position += 1
                    scripts[kind] = group()
                if len(scripts) == 2:
                    nodes.append(el('sSubSup', el('e', base), el('sub', *scripts['_']), el('sup', *scripts['^'])))
                elif '_' in scripts:
                    nodes.append(el('sSub', el('e', base), el('sub', *scripts['_'])))
                else:
                    nodes.append(el('sSup', el('e', base), el('sup', *scripts['^'])))
                continue
            nodes.append(atom())
        return nodes

    return el('oMath', *sequence())


def build(project: Path, target: Path, guide: bool = False) -> None:
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    data = json.loads((SOURCE / 'informe.json').read_text(encoding='utf-8'))
    if guide:
        # El instructivo comparte portada, autores y firmas del código con el informe.
        data.update(json.loads((SOURCE / 'instructivo.json').read_text(encoding='utf-8')))
    tests = json.loads((SOURCE / 'resultados_funcionales.json').read_text(encoding='utf-8'))
    current = hashes(project)
    expected = data['evidence_code_hashes']
    stale = sorted(k for k in current.keys() | expected.keys() if current.get(k) != expected.get(k))
    if stale:
        raise SystemExit('La app cambió desde las evidencias. Actualiza el contenido, las pruebas y sus firmas '
                         'antes de generar: ' + ', '.join(stale))

    # Numeración previa para las referencias cruzadas; toda figura y tabla debe citarse.
    numbers = {'fig': {}, 'tab': {}, 'eq': {}}
    for block in data['blocks']:
        kind = {'figure': 'fig', 'table': 'tab', 'equation': 'eq', 'test_matrix': 'tab'}.get(block['type'])
        if kind:
            if block['key'] in numbers[kind]:
                raise SystemExit('Clave repetida: ' + block['key'])
            numbers[kind][block['key']] = len(numbers[kind]) + 1
    cited = set(TOKEN.findall(json.dumps(data['blocks'], ensure_ascii=False)))
    missing = [f'{kind}:{key}' for kind in ('fig', 'tab') for key in numbers[kind] if (kind, key) not in cited]
    unknown = [f'{kind}:{key}' for kind, key in cited if key not in numbers[kind]]
    if missing or unknown:
        raise SystemExit(f'Sin citar en el texto: {missing}. Claves inexistentes: {unknown}')

    def resolve(text: str) -> str:
        def replace(match):
            kind, key = match.groups()
            number = numbers[kind][key]
            return {'fig': f'Figura {number}', 'tab': f'Tabla {number}', 'eq': f'({number})'}[kind]
        return TOKEN.sub(replace, text)

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    for side in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
        setattr(section, side, Cm(2.54))
    section.header_distance = Cm(1.27)
    section.different_first_page_header_footer = True
    center, right = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT

    def style(name, size, bold=False, italic=False, align=None, spacing=2.0, before=0, after=0):
        if name not in doc.styles:
            doc.styles.add_style(name, 1, builtin=name.startswith('toc'))
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.bold, st.font.italic = 'Times New Roman', Pt(size), bold, italic
        st.font.color.rgb = RGBColor(0, 0, 0)
        rpr = st.element.get_or_add_rPr()
        fonts = rpr.find(qn('w:rFonts'))
        if fonts is None:
            fonts = OxmlElement('w:rFonts')
            rpr.append(fonts)
        for theme in ('asciiTheme', 'hAnsiTheme', 'cstheme', 'eastAsiaTheme'):
            fonts.attrib.pop(qn('w:' + theme), None)
        for script in ('ascii', 'hAnsi', 'cs', 'eastAsia'):
            fonts.set(qn('w:' + script), 'Times New Roman')
        fmt = st.paragraph_format
        fmt.line_spacing, fmt.space_before, fmt.space_after = spacing, Pt(before), Pt(after)
        fmt.widow_control = True
        if align is not None:
            fmt.alignment = align
        if name.startswith('Heading'):
            fmt.keep_with_next = True
        ppr = st.element.find(qn('w:pPr'))
        if name == 'Title' and ppr is not None:
            for line in ppr.findall(qn('w:pBdr')):
                ppr.remove(line)
        return st

    style('Normal', 12)
    style('Title', 16, True, align=center, spacing=1.5, before=12, after=6)
    style('Heading 1', 12, True, align=center)
    style('Heading 2', 12, True)
    style('Heading 3', 12, True, True)
    for level, indent in ((1, 0), (2, 0.6), (3, 1.2)):
        toc = style(f'toc {level}', 11, level == 1, spacing=1.0, after=1)
        toc.paragraph_format.left_indent = Cm(indent)
        toc.paragraph_format.tab_stops.add_tab_stop(Cm(15.9), right, 1)
    style('List Bullet', 12)

    header = section.header.paragraphs[0]
    header.alignment = right
    page_field = OxmlElement('w:fldSimple')
    page_field.set(qn('w:instr'), 'PAGE')
    header._p.append(page_field)

    figures, tables, lists = [], [], {}
    bookmark_id = 0

    def mark(paragraph, name):
        nonlocal bookmark_id
        bookmark_id += 1
        start = OxmlElement('w:bookmarkStart')
        start.set(qn('w:id'), str(bookmark_id))
        start.set(qn('w:name'), name)
        end = OxmlElement('w:bookmarkEnd')
        end.set(qn('w:id'), str(bookmark_id))
        paragraph._p.insert(1, start)
        paragraph._p.append(end)

    def rich(par, text, bold=False, italic=False, size=None):
        """Texto con referencias cruzadas resueltas y matemática en línea entre signos $."""
        for index, piece in enumerate(resolve(text).split('$')):
            if index % 2:
                par._p.append(omml(piece))
            elif piece:
                run = par.add_run(piece)
                if bold:
                    run.bold = True
                if italic:
                    run.italic = True
                if size:
                    run.font.size = Pt(size)
        return par

    def para(text='', bold=False, italic=False, align=None, indent=None, spacing=None, keep=False):
        par = doc.add_paragraph()
        if align is not None:
            par.alignment = align
        if indent is not None:
            par.paragraph_format.first_line_indent = Cm(indent)
        if spacing is not None:
            par.paragraph_format.line_spacing = spacing
        if keep:
            par.paragraph_format.keep_with_next = True
        return rich(par, text, bold, italic)

    def front_title(text, new_page=True):
        par = para(text, bold=True, align=center, keep=True)
        par.paragraph_format.page_break_before = new_page
        return par

    def label(kind, text):
        entries = figures if kind == 'Figura' else tables
        number = len(entries) + 1
        par = para(f'{kind} {number}', bold=True, keep=True, spacing=1.5)
        name = ('figura' if kind == 'Figura' else 'tabla') + str(number)
        mark(par, name)
        entries.append((number, text, name))
        para(text, italic=True, keep=True, spacing=1.5)

    def note(text):
        par = doc.add_paragraph()
        par.paragraph_format.line_spacing = 1.15
        par.paragraph_format.space_before = Pt(4)
        par.paragraph_format.space_after = Pt(12)
        rich(par, 'Nota. ', italic=True, size=10)
        rich(par, text, size=10)

    def border(cell, edges):
        pr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement('w:tcBorders')
        for edge in ('top', 'left', 'bottom', 'right'):
            line = OxmlElement('w:' + edge)
            line.set(qn('w:val'), 'single' if edge in edges else 'nil')
            line.set(qn('w:sz'), '6')
            line.set(qn('w:color'), '000000')
            borders.append(line)
        pr.append(borders)

    def table(title, headers, rows, widths, footnote=None):
        label('Tabla', title)
        grid = doc.add_table(rows=1, cols=len(headers))
        grid.alignment = WD_TABLE_ALIGNMENT.CENTER
        grid.autofit = False
        for cell, text in zip(grid.rows[0].cells, headers):
            rich(cell.paragraphs[0], str(text))
        repeat = OxmlElement('w:tblHeader')
        grid.rows[0]._tr.get_or_add_trPr().append(repeat)
        for values in rows:
            for cell, text in zip(grid.add_row().cells, values):
                rich(cell.paragraphs[0], str(text))
        for col, width in zip(grid.columns, widths):
            col.width = Cm(width)
        last = len(grid.rows) - 1
        for ri, row in enumerate(grid.rows):
            row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
            for ci, cell in enumerate(row.cells):
                cell.width = Cm(widths[ci])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                border(cell, (['top', 'bottom'] if ri == 0 else []) + (['bottom'] if ri == last else []))
                for par in cell.paragraphs:
                    fmt = par.paragraph_format
                    fmt.line_spacing, fmt.space_before, fmt.space_after = 1.0, Pt(3), Pt(3)
                    # Las tablas cortas no se parten y su nota queda en la misma página.
                    fmt.keep_with_next = ((ri < last or bool(footnote)) and len(grid.rows) <= 14) or (
                        bool(footnote) and ri >= last - 2)
                    for run in par.runs:
                        run.font.size = Pt(10)
                        if ri == 0:
                            run.bold = True
        if footnote:
            note(footnote)
        else:
            doc.add_paragraph().paragraph_format.line_spacing = 1.0

    def field(par, instruction, placeholder=''):
        node = OxmlElement('w:fldSimple')
        node.set(qn('w:instr'), instruction)
        if placeholder:
            run = OxmlElement('w:r')
            text = OxmlElement('w:t')
            text.text = placeholder
            run.append(text)
            node.append(run)
        par._p.append(node)

    def reference(author, text):
        """Los fragmentos entre asteriscos van en cursiva."""
        par = doc.add_paragraph()
        par.paragraph_format.left_indent = Cm(1.27)
        par.paragraph_format.first_line_indent = Cm(-1.27)
        par.add_run(author + ' ')
        for index, segment in enumerate(text.split('*')):
            for token in re.split(r'(https?://\S+)', segment):
                if token.startswith(('https://', 'http://')):
                    link = OxmlElement('w:hyperlink')
                    link.set(qn('r:id'), doc.part.relate_to(token, RT.HYPERLINK, is_external=True))
                    run = OxmlElement('w:r')
                    content = OxmlElement('w:t')
                    content.text = token
                    run.append(content)
                    link.append(run)
                    par._p.append(link)
                elif token:
                    run = par.add_run(token)
                    if index % 2:
                        run.italic = True

    # Portada
    for text in data['institution']:
        para(text, True, align=center, spacing=1.15)
    picture = doc.add_paragraph()
    picture.alignment = center
    picture.add_run().add_picture(str(SOURCE / 'escudo.png'), height=Cm(3.8))
    doc.add_paragraph(data['title'], 'Title')
    para(data['subtitle'], align=center, spacing=1.15)
    for heading, value in ((data.get('cover', 'INFORME FINAL DEL PROYECTO'), None), ('CURSO', data['course']),
                           ('DOCENTE', data['teacher']), ('INTEGRANTES DEL GRUPO ' + data['group'], None)):
        para(heading, True, align=center, spacing=1.15).paragraph_format.space_before = Pt(10)
        if value:
            para(value, align=center, spacing=1.15)
    for name, code in data['authors']:
        para(f'{name} - {code}', align=center, spacing=1.15)
    para(data['place'], align=center, spacing=1.15).paragraph_format.space_before = Pt(16)
    para(data['period'], align=center, spacing=1.15)

    for block in data['blocks']:
        kind = block['type']
        if kind == 'front':
            par = front_title(block['title'])
            if block.get('toc'):
                par.style = doc.styles['Heading 1']
                par.paragraph_format.page_break_before = True
        elif kind == 'chapter':
            # Un separador vacío antes del salto de página puede dejar una hoja en blanco.
            last = doc.paragraphs[-1]
            if not last.text and not last._p.xpath('.//w:drawing | .//m:oMath | .//w:fldSimple'):
                last._p.getparent().remove(last._p)
            doc.add_paragraph(block['title'], 'Heading 1').paragraph_format.page_break_before = True
        elif kind == 'heading':
            doc.add_paragraph(block['text'], f"Heading {block['level']}")
        elif kind == 'paragraph':
            para(block['text'], indent=1.27)
        elif kind == 'keywords':
            par = para('', indent=1.27)
            rich(par, 'Palabras clave: ', italic=True)
            rich(par, block['text'])
        elif kind == 'bullets':
            for item in block['items']:
                rich(doc.add_paragraph(style='List Bullet'), item)
        elif kind == 'numbered':
            # Numeración escrita para que cada lista empiece en 1.
            for number, item in enumerate(block['items'], start=1):
                par = doc.add_paragraph()
                par.paragraph_format.left_indent = Cm(1.27)
                par.paragraph_format.first_line_indent = Cm(-0.63)
                par.paragraph_format.tab_stops.add_tab_stop(Cm(1.27))
                rich(par, f'{number}.\t{item}')
        elif kind == 'equation':
            par = doc.add_paragraph()
            fmt = par.paragraph_format
            fmt.line_spacing, fmt.space_before, fmt.space_after = 1.15, Pt(6), Pt(10)
            fmt.tab_stops.add_tab_stop(Cm(7.6), center)
            fmt.tab_stops.add_tab_stop(Cm(15.9), right)
            par.add_run('\t')
            par._p.append(omml(block['tex']))
            par.add_run(f"\t({numbers['eq'][block['key']]})")
        elif kind == 'figure':
            label('Figura', block['title'])
            par = doc.add_paragraph()
            par.alignment = center
            par.paragraph_format.line_spacing = 1.0
            par.paragraph_format.keep_with_next = True
            shape = par.add_run().add_picture(str(SOURCE / 'figuras' / block['file']), width=Cm(block.get('width', 15.4)))
            shape._inline.docPr.set('descr', block['title'])
            note(block['note'])
        elif kind == 'table':
            table(block['title'], block['headers'], block['rows'], block['widths'], block.get('note'))
        elif kind == 'test_matrix':
            rows = [[f'{i:02}', item['name'].replace('1073741892', 'F11').replace('tecla 105', 'tecla I'),
                     'Aprobado' if item['status'] == 'pass' else 'Fallido']
                    for i, item in enumerate(tests['tests'], start=1)]
            table(block['title'], ['Caso', 'Comprobación', 'Resultado'], rows, [1.4, 11.9, 2.5], block.get('note'))
        elif kind == 'code':
            for line in block['text'].split('\n'):
                par = doc.add_paragraph()
                par.paragraph_format.line_spacing = 1.0
                par.paragraph_format.left_indent = Cm(0.6)
                run = par.add_run(line)
                run.font.name, run.font.size = 'Consolas', Pt(9.5)
            doc.add_paragraph().paragraph_format.line_spacing = 1.0
        elif kind == 'toc':
            front_title('Índice general')
            field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u', 'Actualizar campos para ver el índice')
        elif kind == 'lists':
            for title, name in (('Índice de figuras', 'Figura'), ('Índice de tablas', 'Tabla')):
                front_title(title, new_page=name == 'Figura')
                lists[name] = doc.add_paragraph()
        elif kind == 'references':
            for author, text in block['items']:
                reference(author, text)
        else:
            raise ValueError('Tipo de bloque desconocido: ' + kind)

    for name, entries in (('Figura', figures), ('Tabla', tables)):
        if name not in lists:
            continue
        anchor = lists[name]._p
        for number, text, bookmark in entries:
            par = doc.add_paragraph()
            fmt = par.paragraph_format
            fmt.line_spacing, fmt.space_after = 1.0, Pt(3)
            fmt.left_indent, fmt.first_line_indent = Cm(1.9), Cm(-1.9)
            fmt.tab_stops.add_tab_stop(Cm(15.9), right, 1)
            par.add_run(f'{name} {number}. {text}\t')
            field(par, f'PAGEREF {bookmark} \\h', '0')
            anchor.addprevious(par._p)

    doc.core_properties.title = data['title']
    doc.core_properties.author = 'Grupo ' + data['group']
    doc.core_properties.subject = data.get('subject', 'Informe final de Computación Visual')
    doc.core_properties.keywords = 'B-spline, OpenGL, geometría, simulador 3D'
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    if guide:
        print(str(target))
        print(json.dumps({'figures': len(figures), 'tables': len(tables)}))
        return
    state = {'app_hashes': current, 'source_hashes': source_hashes(), 'document': target.name,
             'tested_commit': data['tested_commit'], 'functional_cases': len(tests['tests']),
             'functional_passed': tests['passed'], 'figures': len(figures), 'tables': len(tables),
             'equations': len(numbers['eq'])}
    (target.parent / 'estado_documentacion.json').write_text(json.dumps(state, ensure_ascii=False, indent=2),
                                                            encoding='utf-8')
    print(str(target))
    print(json.dumps({k: state[k] for k in ('functional_cases', 'functional_passed', 'figures', 'tables', 'equations')}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=BASE.parents[1])
    parser.add_argument('--output', type=Path, default=BASE / NAME)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--instructivo', action='store_true', help='Genera el instructivo básico de uso')
    args = parser.parse_args()
    if args.instructivo:
        output = args.output if args.output != BASE / NAME else BASE / GUIDE
        build(args.project.resolve(), output.resolve(), guide=True)
        return
    project, target = args.project.resolve(), args.output.resolve()
    if args.check:
        manifest = target.parent / 'estado_documentacion.json'
        if not manifest.exists():
            raise SystemExit('Falta generar el informe y su estado de documentación.')
        stored = json.loads(manifest.read_text(encoding='utf-8'))
        actual = hashes(project)
        changed = sorted(k for k in actual.keys() | stored['app_hashes'].keys()
                         if actual.get(k) != stored['app_hashes'].get(k))
        source_changed = source_hashes() != stored['source_hashes']
        if changed or source_changed:
            print('Actualizar documentación. Código modificado: ' + ', '.join(changed))
            if source_changed:
                print('La fuente del informe también cambió.')
            raise SystemExit(1)
        print('El Word generado y sus evidencias corresponden a la versión registrada de la app.')
        return
    build(project, target)


if __name__ == '__main__':
    main()
