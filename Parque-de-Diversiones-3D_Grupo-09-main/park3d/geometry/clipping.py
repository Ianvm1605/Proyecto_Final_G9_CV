"""Recorte de segmentos contra una ventana rectangular."""

from __future__ import annotations

Point2 = tuple[float, float]
INSIDE, LEFT, RIGHT, BOTTOM, TOP = 0, 1, 2, 4, 8


def _out_code(x: float, y: float, rect: tuple[float, float, float, float]) -> int:
    xmin, ymin, xmax, ymax = rect
    return (LEFT if x < xmin else RIGHT if x > xmax else 0) | (BOTTOM if y < ymin else TOP if y > ymax else 0)


def cohen_sutherland(
    start: Point2, end: Point2, rect: tuple[float, float, float, float]
) -> tuple[Point2, Point2] | None:
    """Recorta una línea contra una ventana rectangular (Unidad I)."""
    x0, y0, x1, y1 = *start, *end
    xmin, ymin, xmax, ymax = rect
    code0, code1 = _out_code(x0, y0, rect), _out_code(x1, y1, rect)
    while True:
        if not (code0 | code1):
            return (x0, y0), (x1, y1)
        if code0 & code1:
            return None
        outside = code0 or code1
        if outside & TOP:
            x, y = x0 + (x1 - x0) * (ymax - y0) / (y1 - y0), ymax
        elif outside & BOTTOM:
            x, y = x0 + (x1 - x0) * (ymin - y0) / (y1 - y0), ymin
        elif outside & RIGHT:
            x, y = xmax, y0 + (y1 - y0) * (xmax - x0) / (x1 - x0)
        else:
            x, y = xmin, y0 + (y1 - y0) * (xmin - x0) / (x1 - x0)
        if outside == code0:
            x0, y0, code0 = x, y, _out_code(x, y, rect)
        else:
            x1, y1, code1 = x, y, _out_code(x, y, rect)


def _signed_area(polygon: list[Point2]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2


def sutherland_hodgman(subject: list[Point2], window: list[Point2]) -> list[Point2]:
    """Recorta un polígono contra una ventana convexa, borde por borde (Unidad I).

    Para cada borde de la ventana se recorre el polígono: un vértice interior se
    conserva y cada cruce del borde aporta su punto de intersección.
    """
    if len(window) < 3:
        raise ValueError("La ventana de recorte necesita al menos tres vértices")
    orientation = 1.0 if _signed_area(window) > 0 else -1.0
    output = list(subject)
    for a, b in zip(window, window[1:] + window[:1]):
        if not output:
            break

        def inside(p: Point2) -> bool:
            return orientation * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) >= 0

        def cut(p: Point2, q: Point2) -> Point2:
            dx, dy = q[0] - p[0], q[1] - p[1]
            denominator = (b[0] - a[0]) * dy - (b[1] - a[1]) * dx
            t = ((b[0] - a[0]) * (a[1] - p[1]) - (b[1] - a[1]) * (a[0] - p[0])) / denominator
            return p[0] + t * dx, p[1] + t * dy

        current, output = output, []
        for p, q in zip(current, current[1:] + current[:1]):
            if inside(q):
                if not inside(p):
                    output.append(cut(p, q))
                output.append(q)
            elif inside(p):
                output.append(cut(p, q))
    return output


def polygon_area(polygon: list[Point2]) -> float:
    return abs(_signed_area(list(polygon)))
