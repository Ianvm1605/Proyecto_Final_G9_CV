"""Tema visual de la interfaz: paleta, tipografía y medidas compartidas.

Paleta clara: fondo gris azulado, tarjetas blancas, barra azul marino,
acentos azules y naranja suave para la acción principal y lo activo.
"""

from __future__ import annotations


def _hex(value: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    value = value.lstrip("#")
    return (*(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)), alpha)


# Superficies
BG = _hex("#EEF2F7")             # fondo de las páginas
SURFACE = _hex("#FFFFFF")        # tarjetas y paneles
SURFACE_ALT = _hex("#F5F8FC")    # pozos: tableros, celdas, campos
BORDER = _hex("#DCE4EE")
BORDER_STRONG = _hex("#C3D0DF")
HEADER = _hex("#10294A")         # barra superior
HEADER_ACTIVE = _hex("#1D3D66")

# Texto
TEXT = _hex("#14273E")
TEXT_MUTED = _hex("#5A6B80")
TEXT_FAINT = _hex("#8C9BAD")
ON_DARK = _hex("#FFFFFF")
ON_DARK_MUTED = _hex("#AFC1D8")

# Acentos
BLUE = _hex("#2E6DB4")
BLUE_DARK = _hex("#1F4F86")
BLUE_SOFT = _hex("#E3EEFA")
ORANGE = _hex("#F0975A")
ORANGE_DARK = _hex("#C86A2C")
ORANGE_SOFT = _hex("#FDEFE4")
CORAL = _hex("#E0674A")
RED = _hex("#D64545")
NAVY = _hex("#10294A")           # contornos de marcadores sobre fondos claros

# Colores de las atracciones (iconos y detalles)
RIDE_COLORS = (_hex("#E0674A"), _hex("#2E6DB4"), _hex("#E0A040"))

# Pastillas sobre la vista 3D
OVERLAY = _hex("#10294A", 0.84)

# Tipografía: Bahnschrift para títulos y cifras, Segoe UI para el texto.
# Ambas vienen con Windows 10 y 11; si faltan se usa la fuente por defecto.
DISPLAY_FONT = ("bahnschrift",)
BODY_FONT = ("segoeui",)
STRONG_FONT = ("segoeuisemibold", "segoeui")

RADIUS = 8          # esquinas de tarjetas
BUTTON_RADIUS = 6
