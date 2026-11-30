"""Montaña rusa: riel, soportes, estación y vagones."""

from __future__ import annotations

from math import cos, degrees, hypot, sin
from typing import TYPE_CHECKING

from OpenGL.GL import glDeleteLists, glPopMatrix, glPushMatrix, glRotatef, glTranslatef

from park3d.rides.common import CANOPY, GOLD, IVORY, RUBBER, STEEL, SUPPORT, TERRACOTTA

if TYPE_CHECKING:
    from park3d.scene.park import ParkModel, Point3


class CoasterMixin:
    """Montaña rusa: riel, soportes, estación y vagones."""

    def _track_structure(self, park: ParkModel) -> None:
        track = park.track_3d[:-1]
        rails: list[list[Point3]] = [[], []]
        spine = []
        bridge_sections = []
        for i, (x, y, z) in enumerate(track):
            progress = park.track_distances[i] / park.track_length
            heading, pitch = park.track_direction(progress)
            bank = park.track_bank(progress)
            sy, cy = sin(heading), cos(heading)
            sp, cp = sin(pitch), cos(pitch)
            sb, cb = sin(bank), cos(bank)
            # Ejes locales después de aplicar el rumbo, la pendiente y el peralte.
            right = (cy * cb - sy * sp * sb, cp * sb, -sy * cb - cy * sp * sb)
            up = (-cy * sb - sy * sp * cb, cp * cb, sy * sb - cy * sp * cb)
            center = (x, y, z)
            for offset, points in zip((-0.34, 0.34), rails):
                points.append(tuple(value + offset * axis for value, axis in zip(center, right)))
            spine.append(tuple(value - 0.26 * axis for value, axis in zip(center, up)))
            if i % 5 == 0 and abs(x) < 2.45 and 8.0 < z < 10.8:
                bridge_sections.append((x, y, z, heading))
        for rail in rails:
            self._closed_ride_pipe(rail, 0.062, TERRACOTTA)
        self._closed_ride_pipe(spine, 0.103, (0.42, 0.15, 0.105))

        ties = max(1, round(park.track_length / 0.42))
        for i in range(ties):
            progress = i / ties
            x, y, z = park.track_position(progress)
            heading, pitch = park.track_direction(progress)
            glPushMatrix()
            glTranslatef(x, y, z)
            glRotatef(degrees(heading), 0, 1, 0)
            glRotatef(-degrees(pitch), 1, 0, 0)
            glRotatef(degrees(park.track_bank(progress)), 0, 0, 1)
            self.box(0, -0.09, 0, 0.43, 0.038, 0.048, STEEL)
            self.tube((-0.31, -0.10, 0), (0, -0.255, 0), 0.034, TERRACOTTA, 5)
            self.tube((0.31, -0.10, 0), (0, -0.255, 0), 0.034, TERRACOTTA, 5)
            glPopMatrix()

        frames = max(1, round(park.track_length / 2.4))
        for i in range(frames):
            progress = (i + 0.27) / frames
            x, y, z = park.track_position(progress)
            if abs(x) < 1.8 and 8.0 < z < 10.8:
                continue
            heading, _ = park.track_direction(progress)
            glPushMatrix()
            glTranslatef(x, 0, z)
            glRotatef(degrees(heading), 0, 1, 0)
            top = y - 0.36
            base = 0.52 + 0.061 * top
            self.box(0, top, 0, 0.49, 0.065, 0.11, SUPPORT)
            for side in (-1, 1):
                self.box(side * base, 0.055, 0, 0.16, 0.055, 0.17, (0.55, 0.54, 0.48))
                self.tube((side * base, 0.13, 0), (side * 0.35, top, 0), 0.083, SUPPORT, 6)
                self.tube((side * base, 0.26, 0), (-side * 0.40, top * 0.73, 0), 0.032, STEEL, 5)
            glPopMatrix()

        self._coaster_bridge(bridge_sections)
        self._coaster_platform(park)

    def _coaster_bridge(self, sections) -> None:
        """Un truss corto cruza sobre la bóveda sin columnas en el sendero."""
        for (x, y, z, heading), (nx, ny, nz, next_heading) in zip(sections, sections[1:]):
            if hypot(nx - x, nz - z) > 1:
                continue
            for side in (-0.43, 0.43):
                a = (x + cos(heading) * side, y - 0.29, z - sin(heading) * side)
                b = (nx + cos(next_heading) * side, ny - 0.29, nz - sin(next_heading) * side)
                below_a = (a[0], a[1] - 0.38, a[2])
                below_b = (b[0], b[1] - 0.38, b[2])
                for start, end in ((a, b), (below_a, below_b), (a, below_b), (a, below_a)):
                    self.tube(start, end, 0.038, SUPPORT, 6)
            self.tube((x - cos(heading) * 0.43, y - 0.67, z + sin(heading) * 0.43),
                      (x + cos(heading) * 0.43, y - 0.67, z - sin(heading) * 0.43), 0.038, SUPPORT, 6)

    def _coaster_platform(self, park: ParkModel) -> None:
        """Andén y escalera del tramo bajo junto al acceso del parque."""
        x, y, z = park.track_position(park.station_progress)
        heading, _ = park.track_direction(park.station_progress)
        deck = y + 0.07
        timber = (0.37, 0.24, 0.15)
        oak = (0.62, 0.43, 0.253)
        glPushMatrix()
        glTranslatef(x, 0, z)
        glRotatef(degrees(heading), 0, 1, 0)
        self.box(-1.09, deck - 0.07, 0, 0.55, 0.07, 1.23, timber)
        for i in range(13):
            self.box(-1.09, deck - 0.004, -1.15 + i * 0.191, 0.548, 0.013, 0.091, oak)
        self.box(-0.559, deck + 0.006, 0, 0.026, 0.024, 1.19, GOLD)
        for rz in (-1.12, 0, 1.12):
            for rx in (-1.58, -0.63):
                self.box(rx, deck * 0.47, rz, 0.054, deck * 0.47, 0.065, timber)
                self.box(rx, 0.045, rz, 0.11, 0.045, 0.104, STEEL)
        for rz in (-1.2, -0.4, 0.4, 1.2):
            self.box(-1.59, deck + 0.37, rz, 0.041, 0.37, 0.049, timber)
        for level in (deck + 0.40, deck + 0.72):
            self.box(-1.59, level, 0, 0.032, 0.033, 1.21, oak)
        steps = max(1, round(deck / 0.15))
        for i in range(steps):
            tread = deck * (steps - i - 0.5) / steps
            self.box(-1.09, tread * 0.5, -1.26 - i * 0.21, 0.43, tread * 0.5, 0.11, oak)
        for side in (-1.52, -0.66):
            tip = -1.25 - (steps - 1) * 0.21
            self.tube((side, deck + 0.63, -1.20), (side, 0.73, tip), 0.034, timber, 6)
            self.box(side, 0.37, tip, 0.025, 0.37, 0.026, timber)
        for sz in (-1.10, 1.10):
            for sx in (-1.6, -0.67):
                self.box(sx, deck + 0.86, sz, 0.049, 0.86, 0.051, timber)
        for side in (-1, 1):
            glPushMatrix()
            glTranslatef(-1.135 + side * 0.35, deck + 1.76, 0)
            glRotatef(-side * 16, 0, 0, 1)
            self.box(0, 0, 0, 0.39, 0.045, 1.30, CANOPY)
            glPopMatrix()
        self.box(-1.135, deck + 1.86, 0, 0.038, 0.035, 1.32, GOLD)
        glPopMatrix()

    def _coaster_car(self, lead: bool) -> None:
        body = TERRACOTTA if lead else (0.17, 0.36, 0.37)
        self.box(0, 0.012, 0, 0.40, 0.085, 0.47, RUBBER)
        self.box(0, 0.12, 0, 0.40, 0.066, 0.49, body)
        self.box(0, 0.225, 0.40, 0.40, 0.115, 0.10, body)
        self.box(0, 0.31, 0.41, 0.35, 0.042, 0.12, GOLD)
        self.box(0, 0.20, -0.42, 0.39, 0.08, 0.069, body)
        self.box(0, 0.065, -0.54, 0.078, 0.037, 0.09, STEEL)
        for x in (-0.397, 0.397):
            self.box(x, 0.21, -0.04, 0.037, 0.09, 0.37, body)
            self.box(x * 1.075, 0.20, -0.035, 0.011, 0.022, 0.27, GOLD)
            for z in (-0.295, 0.295):
                self.tube((x - 0.055, -0.12, z), (x + 0.055, -0.12, z), 0.088, RUBBER, 10)
                self._ride_sphere(x, -0.12, z, (0.067, 0.040, 0.041), STEEL)
        for x in (-0.18, 0.18):
            self.box(x, 0.215, -0.11, 0.125, 0.036, 0.17, RUBBER)
            self.box(x, 0.335, -0.27, 0.129, 0.137, 0.052, RUBBER)
            self.box(x, 0.481, -0.27, 0.091, 0.047, 0.062, IVORY)
            self.tube((x - 0.10, 0.31, 0.15), (x + 0.10, 0.31, 0.15), 0.023, STEEL, 6)
        if lead:
            self.box(0, 0.165, 0.499, 0.32, 0.028, 0.017, GOLD)
            for x in (-0.25, 0.25):
                self._ride_sphere(x, 0.23, 0.51, (0.069, 0.047, 0.025), IVORY)

    def draw_coaster(self, park: ParkModel, draft: bool = False) -> None:
        if park.track_length < 1e-6:
            return
        if draft:
            # Mientras se arrastra un punto se dibuja solo el eje del riel; la estructura
            # completa (durmientes, soportes y andén) se recompila al soltar.
            self._closed_ride_pipe(park.track_3d[:-1], 0.14, TERRACOTTA, sides=6)
        elif getattr(self, "_coaster_track", None) is not park.track_3d:
            display_lists = getattr(self, "_ride_lists", {})
            old = display_lists.pop("coaster_track", None)
            if old:
                glDeleteLists(old, 1)
            self._coaster_track = park.track_3d
        if not draft:
            self._ride_list("coaster_track", lambda: self._track_structure(park))

        for i in range(3):
            progress = park.ride_progress - i * 1.12 / park.track_length
            point, heading, pitch = park.coaster_pose(progress)
            glPushMatrix()
            glTranslatef(*point)
            glRotatef(degrees(heading), 0, 1, 0)
            glRotatef(-degrees(pitch), 1, 0, 0)
            glRotatef(degrees(park.track_bank(progress)), 0, 0, 1)
            self._ride_list("lead_car" if i == 0 else "trailer", lambda: self._coaster_car(i == 0))
            glPopMatrix()
