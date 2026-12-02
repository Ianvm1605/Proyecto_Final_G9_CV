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
CAROUSEL_HORSE_RANGE = (4, 12)
CAROUSEL_SPEED = 24.0             # grados por segundo
CAROUSEL_SPEED_RANGE = (6.0, 48.0)
CAROUSEL_SECTORS = 12             # gajos de la lona
CAROUSEL_SECTOR_RANGE = (6, 20)
CAROUSEL_RING = 1.4               # radio del círculo de caballos y barras
# Perfil del techo (radio, altura): Bézier cúbica de la punta (sobre el eje) al borde.
CANOPY_PROFILE = ((0.0, 3.47), (0.80, 3.42), (1.50, 2.90), (2.16, 2.80))
CANOPY_LIMITS = ((0.0, 0.0, 3.0, 4.3),      # P0: sobre el eje, solo cambia su altura
                 (0.1, 2.6, 2.5, 4.3),
                 (0.1, 2.6, 2.5, 4.3),
                 (1.7, 2.6, 2.5, 3.6))      # P3: el borde debe cubrir a los caballos
CANOPY_VALANCE = 0.14             # faldón vertical bajo el borde
# Colores de la lona en HSV (tono en grados, saturación, valor).
CANOPY_COLORS = ((1.0, 0.736, 0.36), (41.5, 0.286, 0.91))


def wheel_center(radius: float = WHEEL_RADIUS, base: tuple[float, float] = WHEEL_BASE) -> tuple[float, float, float]:
    """Centro del eje: la base (x, z) viene del diseño del parque; la altura, del radio."""
    return base[0], radius + WHEEL_HUB_CLEARANCE, base[1]


WHEEL_CENTER = wheel_center()


def wheel_theta(angle: float, index: int, count: int) -> float:
    """Ángulo (grados) del rayo de la cabina: giro del rotor + reparto uniforme."""
    return angle + index * 360.0 / count


def spoke_matrix(angle: float, index: int, radius: float = WHEEL_RADIUS,
                 count: int = WHEEL_GONDOLAS, base: tuple[float, float] = WHEEL_BASE) -> Matrix4:
    """Rayo: M = T(centro) · Rz(θ). El rayo gira con el rotor."""
    return multiply4(translation3(*wheel_center(radius, base)), rotation_z(wheel_theta(angle, index, count)))


def gondola_matrix(angle: float, index: int, radius: float = WHEEL_RADIUS,
                   count: int = WHEEL_GONDOLAS, base: tuple[float, float] = WHEEL_BASE) -> Matrix4:
    """Cabina: M = T(centro) · Rz(θ) · T(r, 0, d) · Rz(−θ).

    Hereda la posición del extremo del rayo, pero la última rotación anula el
    giro: la parte 3 × 3 de M es la identidad y la cabina cuelga siempre vertical.
    """
    theta = wheel_theta(angle, index, count)
    hang = multiply4(translation3(radius, 0.0, WHEEL_GONDOLA_OFFSET), rotation_z(-theta))
    return multiply4(spoke_matrix(angle, index, radius, count, base), hang)


def gl_matrix(matrix: Matrix4) -> list[float]:
    """OpenGL guarda las matrices por columnas."""
    return [matrix[row][column] for column in range(4) for row in range(4)]


def wheel_gondola_anchor(angle: float, index: int = 0, radius: float = WHEEL_RADIUS,
                         count: int = WHEEL_GONDOLAS,
                         base: tuple[float, float] = WHEEL_BASE) -> tuple[float, float, float]:
    """El punto de suspensión: el origen local de la cabina transformado por su matriz."""
    return transform_point((0.0, 0.0, 0.0), gondola_matrix(angle, index, radius, count, base))


def carousel_horse_frame(angle: float, index: int = 0, count: int = CAROUSEL_HORSES,
                         center: tuple[float, float, float] = CAROUSEL_CENTER
                         ) -> tuple[tuple[float, float, float], float]:
    """La base del caballo da vueltas y oscila sobre su eje vertical."""
    phase = index * tau / count
    rotation = radians(angle) - phase
    x, y, z = center
    anchor = (x + CAROUSEL_RING * cos(rotation), y + 1.19 + 0.17 * sin(radians(angle * 3) + phase),
              z - CAROUSEL_RING * sin(rotation))
    return anchor, rotation
