"""Posiciones de asiento compartidas entre la cámara y las mallas móviles."""

from math import cos, radians, sin, tau

from park3d.geometry.transforms3d import Matrix4, multiply4, rotation_z, transform_point, translation3

WHEEL_BASE = (7.0, -7.0)          # posición X, Z de la rueda en el parque
WHEEL_RADIUS = 2.62
WHEEL_GONDOLAS = 12
WHEEL_SPEED = 10.0                # grados por segundo
WHEEL_HUB_CLEARANCE = 1.03        # altura del eje = radio + holgura (las cabinas no tocan el suelo)
WHEEL_RADIUS_RANGE = (1.8, 3.4)
WHEEL_GONDOLA_RANGE = (6, 16)
WHEEL_SPEED_RANGE = (2.0, 24.0)
WHEEL_GONDOLA_OFFSET = 0.32       # las cabinas cuelgan del extremo delantero del eje de cada rayo
CAROUSEL_CENTER = (-7.1, 0.0, 5.5)
CAROUSEL_HORSES = 8


def wheel_center(radius: float = WHEEL_RADIUS) -> tuple[float, float, float]:
    return WHEEL_BASE[0], radius + WHEEL_HUB_CLEARANCE, WHEEL_BASE[1]


WHEEL_CENTER = wheel_center()


def wheel_theta(angle: float, index: int, count: int) -> float:
    """Ángulo (grados) del rayo de la cabina: giro del rotor + reparto uniforme."""
    return angle + index * 360.0 / count


def spoke_matrix(angle: float, index: int, radius: float = WHEEL_RADIUS,
                 count: int = WHEEL_GONDOLAS) -> Matrix4:
    """Rayo: M = T(centro) · Rz(θ). El rayo gira con el rotor."""
    return multiply4(translation3(*wheel_center(radius)), rotation_z(wheel_theta(angle, index, count)))


def gondola_matrix(angle: float, index: int, radius: float = WHEEL_RADIUS,
                   count: int = WHEEL_GONDOLAS) -> Matrix4:
    """Cabina: M = T(centro) · Rz(θ) · T(r, 0, d) · Rz(−θ).

    Hereda la posición del extremo del rayo, pero la última rotación anula el
    giro: la parte 3 × 3 de M es la identidad y la cabina cuelga siempre vertical.
    """
    theta = wheel_theta(angle, index, count)
    hang = multiply4(translation3(radius, 0.0, WHEEL_GONDOLA_OFFSET), rotation_z(-theta))
    return multiply4(spoke_matrix(angle, index, radius, count), hang)


def gl_matrix(matrix: Matrix4) -> list[float]:
    """OpenGL guarda las matrices por columnas."""
    return [matrix[row][column] for column in range(4) for row in range(4)]


def wheel_gondola_anchor(angle: float, index: int = 0, radius: float = WHEEL_RADIUS,
                         count: int = WHEEL_GONDOLAS) -> tuple[float, float, float]:
    """El punto de suspensión: el origen local de la cabina transformado por su matriz."""
    return transform_point((0.0, 0.0, 0.0), gondola_matrix(angle, index, radius, count))


def carousel_horse_frame(angle: float, index: int = 0) -> tuple[tuple[float, float, float], float]:
    """La base del caballo da vueltas y oscila sobre su eje vertical."""
    phase = index * tau / CAROUSEL_HORSES
    rotation = radians(angle) - phase
    x, y, z = CAROUSEL_CENTER
    anchor = (x + 1.4 * cos(rotation), y + 1.19 + 0.17 * sin(radians(angle * 3) + phase),
              z - 1.4 * sin(rotation))
    return anchor, rotation
