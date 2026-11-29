"""Superficies de Bézier por producto tensorial."""

from __future__ import annotations

from math import comb, sqrt
from typing import Sequence

Point3 = tuple[float, float, float]
ControlNet = Sequence[Sequence[Point3]]


def _bernstein(degree: int, index: int, t: float) -> float:
    return comb(degree, index) * (1 - t) ** (degree - index) * t**index


def _degrees(net: ControlNet) -> tuple[int, int]:
    rows, columns = len(net) - 1, len(net[0]) - 1
    if rows < 1 or columns < 1 or any(len(row) != columns + 1 for row in net):
        raise ValueError("La red de control debe ser rectangular y de al menos 2 × 2")
    return rows, columns


def bezier_patch_point(net: ControlNet, u: float, v: float) -> Point3:
    """Evalúa S(u, v) = Σ Σ B_i(u) B_j(v) P_ij con u, v en [0, 1]."""
    m, n = _degrees(net)
    x = y = z = 0.0
    for i, row in enumerate(net):
        bu = _bernstein(m, i, u)
        for j, (px, py, pz) in enumerate(row):
            weight = bu * _bernstein(n, j, v)
            x, y, z = x + weight * px, y + weight * py, z + weight * pz
    return x, y, z


def bezier_patch_tangents(net: ControlNet, u: float, v: float) -> tuple[Point3, Point3]:
    """Derivadas parciales ∂S/∂u y ∂S/∂v a partir de las diferencias de la red."""
    m, n = _degrees(net)
    su = [0.0, 0.0, 0.0]
    sv = [0.0, 0.0, 0.0]
    for i in range(m + 1):
        for j in range(n + 1):
            if i < m:
                weight = m * _bernstein(m - 1, i, u) * _bernstein(n, j, v)
                for axis in range(3):
                    su[axis] += weight * (net[i + 1][j][axis] - net[i][j][axis])
            if j < n:
                weight = n * _bernstein(m, i, u) * _bernstein(n - 1, j, v)
                for axis in range(3):
                    sv[axis] += weight * (net[i][j + 1][axis] - net[i][j][axis])
    return tuple(su), tuple(sv)


def bezier_patch_normal(net: ControlNet, u: float, v: float) -> Point3:
    """Normal unitaria ∂S/∂u × ∂S/∂v; si es degenerada devuelve el eje Y."""
    (ax, ay, az), (bx, by, bz) = bezier_patch_tangents(net, u, v)
    nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    length = sqrt(nx * nx + ny * ny + nz * nz)
    if length < 1e-12:
        return 0.0, 1.0, 0.0
    return nx / length, ny / length, nz / length


def sample_patch(net: ControlNet, steps_u: int, steps_v: int) -> list[list[tuple[Point3, Point3]]]:
    """Malla de (punto, normal) con (steps_u + 1) × (steps_v + 1) muestras."""
    if steps_u < 1 or steps_v < 1:
        raise ValueError("Se necesita al menos un intervalo en cada dirección")
    return [[(bezier_patch_point(net, i / steps_u, j / steps_v), bezier_patch_normal(net, i / steps_u, j / steps_v))
             for j in range(steps_v + 1)] for i in range(steps_u + 1)]
