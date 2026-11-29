"""Reúne las atracciones del parque en un solo mixin para el renderizador."""

from __future__ import annotations

from park3d.rides.common import RideMeshMixin
from park3d.rides.coaster import CoasterMixin
from park3d.rides.wheel import WheelMixin
from park3d.rides.carousel import CarouselMixin
from park3d.rides.common import (  # noqa: F401
    CANOPY, GLASS, GOLD, GONDOLA_COLORS, IVORY, RIM, RUBBER, STEEL, SUPPORT, TERRACOTTA,
)

__all__ = [
    'AttractionsMixin', 'CoasterMixin', 'WheelMixin', 'CarouselMixin', 'RideMeshMixin', 'CANOPY',
    'GLASS', 'GOLD', 'GONDOLA_COLORS', 'IVORY', 'RIM', 'RUBBER', 'STEEL', 'SUPPORT', 'TERRACOTTA',
]


class AttractionsMixin(CoasterMixin, WheelMixin, CarouselMixin, RideMeshMixin):
    """Reúne las atracciones del parque en un solo mixin para el renderizador."""
