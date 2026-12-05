"""Relleno scan-line de los canteros del parque."""

from __future__ import annotations

from park3d.geometry.raster import scanline_fill

Point2 = tuple[float, float]

TILE = 0.5                 # tamaño de celda del relleno scan-line (m)


def fill_tiles(polygon: list[Point2]) -> list[Point2]:
    """Relleno scan-line en una cuadrícula de TILE metros: centro de cada baldosa."""
    if len(polygon) < 3:
        return []
    cells = scanline_fill([(x / TILE, z / TILE) for x, z in polygon])
    return [(x * TILE, z * TILE) for x, z in cells]
