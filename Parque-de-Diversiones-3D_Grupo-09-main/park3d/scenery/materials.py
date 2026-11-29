"""Paleta y texturas de los materiales del suelo y la mampostería."""

from __future__ import annotations

from random import Random

from OpenGL.GL import (
    GL_LINEAR, GL_LINEAR_MIPMAP_LINEAR, GL_REPEAT, GL_RGB, GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER,
    GL_TEXTURE_MIN_FILTER, GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_UNSIGNED_BYTE, glBindTexture, glColor3f,
    glEnable, glGenTextures, glTexParameteri,
)
from OpenGL.GLU import gluBuild2DMipmaps

GRASS = (0.49, 0.60, 0.35)
PATH = (0.86, 0.78, 0.67)
IVORY = (0.82, 0.74, 0.59)
IRON = (0.16, 0.24, 0.24)
WOOD = (0.55, 0.35, 0.22)
COPPER = (0.80, 0.52, 0.25)
LETTERING = (0.97, 0.89, 0.70, 1)


class MaterialsMixin:
    """Paleta y texturas de los materiales del suelo y la mampostería."""

    @staticmethod
    def _land_texture(material: str) -> int:
        size = 256 if material == "grass" else 128
        rng = Random(2017)
        grass_cells = [[rng.uniform(-11, 11) for _ in range(16)] for _ in range(16)] if material == "grass" else []
        pixels = bytearray()
        for v in range(size):
            for u in range(size):
                grain = rng.randrange(-20, 21)
                if material == "grass":
                    col, du = divmod(u, 16)
                    row, dv = divmod(v, 16)
                    a, b = du / 16, dv / 16
                    first, second = grass_cells[row], grass_cells[(row + 1) % 16]
                    mottling = ((1 - b) * (first[col] * (1 - a) + first[(col + 1) % 16] * a)
                                + b * (second[col] * (1 - a) + second[(col + 1) % 16] * a))
                    tone = mottling + grain * 0.77
                    rgb = (131 + tone, 151 + tone, 102 + tone)
                else:
                    brick = material == "brick"
                    width, height = (32, 16) if brick else (64, 32)
                    col, x = divmod(u + (v // height % 2) * width // 2, width)
                    row, y = divmod(v, height)
                    tone = (col * 23 + row * 19) % 22
                    if x < 2 or y < 2:
                        base = (159, 145, 129) if brick else (132, 124, 111)
                    elif x <= 3 or y <= 3:
                        base = (185, 146, 113) if brick else (214, 202, 183)
                    else:
                        base = (143 + tone, 104 + tone, 84 + tone) if brick else (179 + tone, 165 + tone, 145 + tone)
                    rgb = tuple(channel + grain * 0.42 for channel in base)
                pixels.extend(max(0, min(255, round(channel))) for channel in rgb)
        texture = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, texture)
        gluBuild2DMipmaps(GL_TEXTURE_2D, GL_RGB, size, size, GL_RGB, GL_UNSIGNED_BYTE, bytes(pixels))
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        return texture

    def _ground_material(self, material: str, color: tuple[float, float, float]) -> None:
        if self.show_texture:
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, self.landscape_materials[material])
        glColor3f(*color)
