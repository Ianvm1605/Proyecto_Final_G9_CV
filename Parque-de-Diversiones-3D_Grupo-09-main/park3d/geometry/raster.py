"""Algoritmos de rasterización de líneas y circunferencias."""

from __future__ import annotations

from math import ceil, floor


def basic_line(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Rasteriza por evaluación directa de la ecuación en el eje dominante."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    steps = max(abs(dx), abs(dy))
    if not steps:
        return [start]
    return [(round(x + dx * i / steps), round(y + dy * i / steps)) for i in range(steps + 1)]


def dda_line(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Rasteriza una línea sumando incrementos constantes en ambos ejes."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    steps = max(abs(dx), abs(dy))
    if not steps:
        return [start]
    step_x, step_y = dx / steps, dy / steps
    pixels = []
    for _ in range(steps):
        pixels.append((round(x), round(y)))
        x, y = x + step_x, y + step_y
    return [*pixels, end]


def bresenham_line(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Devuelve los píxeles de una recta mediante Bresenham (semana 3)."""
    x0, y0 = start
    x1, y1 = end
    points: list[tuple[int, int]] = []
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    error = dx + dy
    while True:
        points.append((x0, y0))
        if (x0, y0) == (x1, y1):
            return points
        twice_error = 2 * error
        if twice_error >= dy:
            error += dy
            x0 += sx
        if twice_error <= dx:
            error += dx
            y0 += sy


def coverage_line(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int, float]]:
    """Estima cobertura repartiendo la intensidad entre los dos píxeles vecinos."""
    x0, y0 = start
    x1, y1 = end
    steep = abs(y1 - y0) > abs(x1 - x0)
    if steep:
        x0, y0, x1, y1 = y0, x0, y1, x1
    if x0 > x1:
        x0, y0, x1, y1 = x1, y1, x0, y0
    if x0 == x1:
        return [(*start, 1.0)]
    slope = (y1 - y0) / (x1 - x0)
    result = []
    for x in range(x0, x1 + 1):
        value = y0 + (x - x0) * slope
        y = floor(value)
        for neighbor, coverage in ((y, y + 1 - value), (y + 1, value - y)):
            if coverage > 0:
                result.append((neighbor, x, coverage) if steep else (x, neighbor, coverage))
    return result


def _circle_octants(center: tuple[int, int], x: int, y: int) -> set[tuple[int, int]]:
    cx, cy = center
    return {
        (cx + x, cy + y), (cx + y, cy + x), (cx - y, cy + x), (cx - x, cy + y),
        (cx - x, cy - y), (cx - y, cy - x), (cx + y, cy - x), (cx + x, cy - y),
    }


def bresenham_circle(center: tuple[int, int], radius: int) -> list[tuple[int, int]]:
    """Rasteriza una circunferencia con el error discriminante entero de Bresenham."""
    if radius < 0:
        raise ValueError("El radio no puede ser negativo")
    x, y, error = 0, radius, 3 - 2 * radius
    pixels: set[tuple[int, int]] = set()
    while x <= y:
        pixels.update(_circle_octants(center, x, y))
        if error < 0:
            error += 4 * x + 6
        else:
            error += 4 * (x - y) + 10
            y -= 1
        x += 1
    return sorted(pixels)


def midpoint_circle(center: tuple[int, int], radius: int) -> list[tuple[int, int]]:
    """Rasteriza una circunferencia evaluando el punto medio entre dos candidatos."""
    if radius < 0:
        raise ValueError("El radio no puede ser negativo")
    x, y, decision = 0, radius, 1.25 - radius
    pixels: set[tuple[int, int]] = set()
    while x <= y:
        pixels.update(_circle_octants(center, x, y))
        if decision < 0:
            decision += 2 * x + 3
        else:
            decision += 2 * (x - y) + 5
            y -= 1
        x += 1
    return sorted(pixels)


def scanline_fill(polygon: list[tuple[float, float]]) -> list[tuple[int, int]]:
    """Rellena un polígono por líneas de barrido con la regla par-impar.

    En cada fila entera y se intersecan las aristas que la cruzan (intervalo
    semiabierto en y, para no contar dos veces un vértice), se ordenan las
    abscisas y se rellenan los píxeles entre cada par de cortes.
    """
    if len(polygon) < 3:
        return []
    edges = [(a, b) for a, b in zip(polygon, polygon[1:] + polygon[:1]) if a[1] != b[1]]
    low = floor(min(y for _, y in polygon))
    high = floor(max(y for _, y in polygon))
    pixels: list[tuple[int, int]] = []
    for y in range(low, high + 1):
        crossings = sorted(
            a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            for a, b in edges if min(a[1], b[1]) <= y < max(a[1], b[1])
        )
        for left, right in zip(crossings[::2], crossings[1::2]):
            pixels.extend((x, y) for x in range(ceil(left), floor(right) + 1))
    return pixels
