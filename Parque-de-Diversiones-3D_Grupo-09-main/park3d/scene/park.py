"""Estado independiente del renderizado para el parque de diversiones."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from itertools import accumulate
from math import atan2, ceil, dist, hypot, pi, sqrt, tau

import json

from park3d.geometry.algorithms import sample_bspline
from park3d.scene.layout import TEMPLATES, ParkLayout, layout_issues, template
from park3d.scene.plan import (
    DEFAULT_FENCE, MIN_FENCE_POSTS, PLAN_LIMIT_X, PLAN_LIMIT_Z, ZONE_SCALE_RANGE, Zone, default_zones,
    fence_hull,
)
from park3d.rides.seats import (
    CANOPY_COLORS, CANOPY_LIMITS, CANOPY_PROFILE, CAROUSEL_HORSE_RANGE, CAROUSEL_HORSES, CAROUSEL_SECTOR_RANGE,
    CAROUSEL_SECTORS, CAROUSEL_SPEED, CAROUSEL_SPEED_RANGE, WHEEL_GONDOLA_RANGE, WHEEL_GONDOLAS, WHEEL_RADIUS, WHEEL_RADIUS_RANGE, WHEEL_SPEED, WHEEL_SPEED_RANGE,
)

Point3 = tuple[float, float, float]

TRACK_EDIT_LIMIT = 18.5
MIN_CONTROL_HEIGHT, MAX_CONTROL_HEIGHT = 1.30, 8.30
MIN_CONTROL_POINTS, MAX_CONTROL_POINTS = 6, 40
# Coordenadas X, Z y altura de cada punto de control de la B-spline periódica.
DEFAULT_TRACK = (
    (-12.7, -1.5, 1.65), (-13.3, -5.4, 1.84), (-13.8, -10.5, 4.80),
    (-10.5, -15.2, 8.00), (-5.7, -16.1, 7.60), (-0.3, -14.6, 2.05),
    (3.6, -12.4, 2.30), (7.1, -13.1, 5.90), (12.0, -15.3, 6.20),
    (16.1, -13.4, 4.40), (17.6, -9.1, 3.20), (17.0, -4.7, 5.00),
    (13.5, -1.9, 4.10), (9.4, -0.4, 2.65), (6.2, 2.0, 1.70),
    (5.85, 4.85, 2.65), (6.5, 7.65, 5.40), (6.3, 10.5, 6.25),
    (3.15, 11.0, 5.55), (-0.2, 9.0, 4.40), (-4.1, 9.6, 2.25),
    (-7.0, 9.4, 2.10), (-10.7, 8.7, 4.00), (-11.2, 5.0, 4.70),
    (-11.5, 1.6, 1.72),
)

# Física del tren (unidades del parque = metros).
GRAVITY = 9.81            # m/s²
LIFT_SPEED = 2.4          # velocidad constante de la cadena de subida
STATION_SPEED = 1.5       # velocidad al pasar por el andén
MIN_SPEED = 1.2           # si la energía no alcanza, las ruedas impulsoras mantienen este mínimo
FRICTION = 0.010          # coeficiente de rozamiento equivalente (rodadura + aire)
BRAKE_DECELERATION = 2.6  # m/s² de los frenos antes del andén
LAUNCH_ACCELERATION = 1.2  # m/s² al salir del andén hacia la cadena
DEFAULT_TIME_SCALE = 1.0
MIN_TIME_SCALE, MAX_TIME_SCALE = 0.25, 3.0


def _segment_distance(point, start, end) -> float:
    (px, pz), (ax, az), (bx, bz) = point, start, end
    dx, dz = bx - ax, bz - az
    length = dx * dx + dz * dz
    t = 0.0 if length < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / length))
    return hypot(px - (ax + t * dx), pz - (az + t * dz))


@dataclass
class ParkModel:
    """Reúne el plano, la B-spline y el estado animado de las atracciones."""

    control_points: list[tuple[float, float]] = field(
        default_factory=lambda: [(x, z) for x, z, _ in DEFAULT_TRACK]
    )
    fence_posts: list[tuple[float, float]] = field(default_factory=lambda: list(DEFAULT_FENCE))
    zones: list[Zone] = field(default_factory=default_zones)
    ride_progress: float = 0.95
    time_scale: float = DEFAULT_TIME_SCALE
    wheel_angle: float = 0.0
    wheel_radius: float = WHEEL_RADIUS
    wheel_gondolas: int = WHEEL_GONDOLAS
    wheel_speed: float = WHEEL_SPEED
    carousel_angle: float = 0.0
    carousel_horses: int = CAROUSEL_HORSES
    carousel_speed: float = CAROUSEL_SPEED
    carousel_sectors: int = CAROUSEL_SECTORS
    canopy_profile: list[tuple[float, float]] = field(default_factory=lambda: list(CANOPY_PROFILE))
    canopy_colors: list[tuple[float, float, float]] = field(default_factory=lambda: list(CANOPY_COLORS))
    layout: ParkLayout = field(default_factory=lambda: template(0))
    template_index: int = 0
    paused: bool = False
    fountain_phase: float = 0.0
    elapsed: float = 0.0
    track_heights: list[float] | None = None

    def __post_init__(self) -> None:
        if self.track_heights is None:
            course = [(x, z) for x, z, _ in DEFAULT_TRACK]
            self.track_heights = [y for _, _, y in DEFAULT_TRACK] if self.control_points == course else [2.50] * len(self.control_points)
        elif len(self.track_heights) != len(self.control_points):
            raise ValueError("Cada punto de control debe tener una altura.")
        self.rebuild_track()

    # ------------------------------------------------------------------ trazado
    def rebuild_track(self) -> None:
        count = len(self.control_points)
        per_segment = max(20, ceil(240 / count))
        samples = count * per_segment
        self.track_2d = sample_bspline(self.control_points, samples=samples, closed=True)
        height_spline = sample_bspline([(height, 0.0) for height in self.track_heights], samples=samples, closed=True)
        self.track_3d = [(x, y, z) for (x, z), (y, _) in zip(self.track_2d, height_spline)]
        self.track_distances = list(accumulate(
            (dist(a, b) for a, b in zip(self.track_3d, self.track_3d[1:])), initial=0.0
        ))
        self.track_length = self.track_distances[-1]
        # El andén queda entre los dos últimos puntos de control (parámetro (n − 1.25) / n).
        self.station_index = round((count - 1.25) * per_segment) % samples
        self.station_progress = self.track_distances[self.station_index] / max(1e-9, self.track_length)
        self._compute_speeds()

    def _compute_speeds(self) -> None:
        """Velocidad en cada muestra por conservación de la energía con rozamiento.

        Cadena:   desde el andén hasta el punto más alto, a velocidad constante.
        Caída:    v² = v₀² + 2g(h₀ − h) − 2μg·s   (s = distancia recorrida desde la cima).
        Frenos:   antes del andén, v ≤ √(v_andén² + 2a·d)   (d = distancia al andén).
        """
        samples = len(self.track_3d) - 1
        heights = [point[1] for point in self.track_3d[:samples]]
        steps = [self.track_distances[i + 1] - self.track_distances[i] for i in range(samples)]
        station = self.station_index
        peak = max(range(samples), key=heights.__getitem__)
        speeds = [0.0] * samples

        index, travelled = station, 0.0
        while index != peak:
            speeds[index] = min(LIFT_SPEED, sqrt(STATION_SPEED ** 2 + 2 * LAUNCH_ACCELERATION * travelled))
            travelled += steps[index]
            index = (index + 1) % samples
        self.lift_range = (station, peak)
        self.lift_progress = (self.station_progress, self.track_distances[peak] / max(1e-9, self.track_length))

        self.stall_indices: list[int] = []
        start_speed, start_height, travelled = LIFT_SPEED, heights[peak], 0.0
        stalled = False
        index = peak
        while True:
            squared = (start_speed ** 2 + 2 * GRAVITY * (start_height - heights[index])
                       - 2 * FRICTION * GRAVITY * travelled)
            if squared < MIN_SPEED ** 2:
                if not stalled:
                    self.stall_indices.append(index)
                stalled = True
                start_speed, start_height, travelled = MIN_SPEED, heights[index], 0.0
                squared = MIN_SPEED ** 2
            else:
                stalled = False
            speeds[index] = sqrt(squared)
            travelled += steps[index]
            index = (index + 1) % samples
            if index == station:
                break

        distance = 0.0
        index = (station - 1) % samples
        while index != station:
            distance += steps[index]
            cap = sqrt(STATION_SPEED ** 2 + 2 * BRAKE_DECELERATION * distance)
            if speeds[index] <= cap:
                break
            speeds[index] = cap
            index = (index - 1) % samples
        speeds[station] = STATION_SPEED
        self.track_speeds = [*speeds, speeds[0]]

    @property
    def hull(self) -> list[tuple[float, float]]:
        return fence_hull(self.fence_posts)

    # ------------------------------------------------------------------ animación
    def tick(self, seconds: float) -> None:
        if self.paused:
            return
        seconds *= self.time_scale
        if self.track_length > 1e-9:
            advance = self.speed_at(self.ride_progress) * seconds / self.track_length
            self.ride_progress = (self.ride_progress + advance) % 1.0
        self.wheel_angle = (self.wheel_angle + self.wheel_speed * seconds) % 360
        self.carousel_angle = (self.carousel_angle + self.carousel_speed * seconds) % 360
        self.fountain_phase = (self.fountain_phase + 1.5 * seconds) % 1.0
        self.elapsed += seconds

    def _sample_at(self, progress: float) -> tuple[int, int, float]:
        distance = (progress % 1.0) * self.track_length
        end = bisect_right(self.track_distances, distance, hi=len(self.track_distances) - 1)
        start = end - 1
        step = self.track_distances[end] - self.track_distances[start]
        return start, end, (distance - self.track_distances[start]) / step if step > 0 else 0.0

    def track_position(self, progress: float) -> Point3:
        """Interpola por longitud de arco para recorrer distancias comparables."""
        if self.track_length < 1e-9:
            return self.track_3d[0]
        start, end, fraction = self._sample_at(progress)
        x0, y0, z0 = self.track_3d[start]
        x1, y1, z1 = self.track_3d[end]
        return x0 + fraction * (x1 - x0), y0 + fraction * (y1 - y0), z0 + fraction * (z1 - z0)

    def speed_at(self, progress: float) -> float:
        if self.track_length < 1e-9:
            return 0.0
        start, end, fraction = self._sample_at(progress)
        return self.track_speeds[start] + fraction * (self.track_speeds[end] - self.track_speeds[start])

    @property
    def current_speed(self) -> float:
        return self.speed_at(self.ride_progress)

    @property
    def max_speed(self) -> float:
        return max(self.track_speeds)

    def track_direction(self, progress: float) -> tuple[float, float]:
        span = min(0.015, 0.43 / max(1e-9, self.track_length))
        ahead = self.track_position(progress + span)
        behind = self.track_position(progress - span)
        dx, dy, dz = (a - b for a, b in zip(ahead, behind))
        return atan2(dx, dz), atan2(dy, hypot(dx, dz))

    def track_bank(self, progress: float | None = None) -> float:
        """Inclina el riel hacia el interior según la variación local de rumbo."""
        if progress is None:
            progress = self.ride_progress
        span = min(0.02, 0.76 / max(1e-9, self.track_length))
        before, _ = self.track_direction(progress - span)
        after, _ = self.track_direction(progress + span)
        turn = (after - before + pi) % tau - pi
        return max(-0.28, min(0.28, -0.80 * turn))

    def coaster_pose(self, progress: float | None = None) -> tuple[Point3, float, float]:
        if progress is None:
            progress = self.ride_progress
        x, y, z = self.track_position(progress)
        yaw, pitch = self.track_direction(progress)
        return (x, y + 0.20, z), yaw, pitch

    def wagon_pose(self) -> tuple[Point3, float]:
        point, yaw, _ = self.coaster_pose()
        return point, yaw

    # ------------------------------------------------------------------ edición
    def move_control_point(self, index: int, point: tuple[float, float]) -> None:
        x, z = point
        self.control_points[index] = (max(-TRACK_EDIT_LIMIT, min(TRACK_EDIT_LIMIT, x)),
                                      max(-TRACK_EDIT_LIMIT, min(TRACK_EDIT_LIMIT, z)))
        self.rebuild_track()

    def move_control_height(self, index: int, height: float) -> None:
        self.track_heights[index] = max(MIN_CONTROL_HEIGHT, min(MAX_CONTROL_HEIGHT, height))
        self.rebuild_track()

    def nearest_control_edge(self, point: tuple[float, float]) -> tuple[int, float]:
        """Lado del polígono de control más cercano: (índice del primer punto, distancia)."""
        count = len(self.control_points)
        return min(((i, _segment_distance(point, self.control_points[i], self.control_points[(i + 1) % count]))
                    for i in range(count)), key=lambda item: item[1])

    def insert_control_point(self, point: tuple[float, float]) -> int | None:
        """Inserta un punto en el lado más cercano; su altura es el promedio de los vecinos."""
        if len(self.control_points) >= MAX_CONTROL_POINTS:
            return None
        edge, _ = self.nearest_control_edge(point)
        after = (edge + 1) % len(self.control_points)
        height = (self.track_heights[edge] + self.track_heights[after]) / 2
        x, z = point
        clamped = (max(-TRACK_EDIT_LIMIT, min(TRACK_EDIT_LIMIT, x)), max(-TRACK_EDIT_LIMIT, min(TRACK_EDIT_LIMIT, z)))
        self.control_points.insert(edge + 1, clamped)
        self.track_heights.insert(edge + 1, height)
        self.rebuild_track()
        return edge + 1

    def remove_control_point(self, index: int) -> bool:
        if len(self.control_points) <= MIN_CONTROL_POINTS:
            return False
        del self.control_points[index]
        del self.track_heights[index]
        self.rebuild_track()
        return True

    def reset_track(self) -> None:
        self.control_points = [(x, z) for x, z, _ in DEFAULT_TRACK]
        self.track_heights = [y for _, _, y in DEFAULT_TRACK]
        self.rebuild_track()

    # ------------------------------------------------------------------ rueda
    def set_wheel(self, radius: float | None = None, gondolas: int | None = None,
                  speed: float | None = None) -> None:
        if radius is not None:
            self.wheel_radius = round(max(WHEEL_RADIUS_RANGE[0], min(WHEEL_RADIUS_RANGE[1], radius)), 2)
        if gondolas is not None:
            self.wheel_gondolas = max(WHEEL_GONDOLA_RANGE[0], min(WHEEL_GONDOLA_RANGE[1], gondolas))
        if speed is not None:
            self.wheel_speed = max(WHEEL_SPEED_RANGE[0], min(WHEEL_SPEED_RANGE[1], speed))

    def reset_wheel(self) -> None:
        self.wheel_radius, self.wheel_gondolas, self.wheel_speed = WHEEL_RADIUS, WHEEL_GONDOLAS, WHEEL_SPEED

    # ------------------------------------------------------------------ carrusel
    def set_carousel(self, horses: int | None = None, speed: float | None = None,
                     sectors: int | None = None) -> None:
        if horses is not None:
            self.carousel_horses = max(CAROUSEL_HORSE_RANGE[0], min(CAROUSEL_HORSE_RANGE[1], horses))
        if speed is not None:
            self.carousel_speed = max(CAROUSEL_SPEED_RANGE[0], min(CAROUSEL_SPEED_RANGE[1], speed))
        if sectors is not None:
            self.carousel_sectors = max(CAROUSEL_SECTOR_RANGE[0], min(CAROUSEL_SECTOR_RANGE[1], sectors))

    def move_canopy_point(self, index: int, point: tuple[float, float]) -> None:
        r_min, r_max, y_min, y_max = CANOPY_LIMITS[index]
        r, y = point
        self.canopy_profile[index] = (round(max(r_min, min(r_max, r)), 3), round(max(y_min, min(y_max, y)), 3))

    def shift_canopy_hue(self, index: int, degrees: float) -> None:
        hue, saturation, value = self.canopy_colors[index]
        self.canopy_colors[index] = ((hue + degrees) % 360, saturation, value)

    def reset_carousel(self) -> None:
        self.carousel_horses, self.carousel_speed = CAROUSEL_HORSES, CAROUSEL_SPEED
        self.carousel_sectors = CAROUSEL_SECTORS
        self.canopy_profile = list(CANOPY_PROFILE)
        self.canopy_colors = list(CANOPY_COLORS)

    # ------------------------------------------------------------------ plano
    @staticmethod
    def _inside_plan(point: tuple[float, float]) -> tuple[float, float]:
        x, z = point
        return (round(max(PLAN_LIMIT_X[0], min(PLAN_LIMIT_X[1], x)), 2),
                round(max(PLAN_LIMIT_Z[0], min(PLAN_LIMIT_Z[1], z)), 2))

    def move_fence_post(self, index: int, point: tuple[float, float]) -> None:
        self.fence_posts[index] = self._inside_plan(point)

    def add_fence_post(self, point: tuple[float, float]) -> int:
        self.fence_posts.append(self._inside_plan(point))
        return len(self.fence_posts) - 1

    def remove_fence_post(self, index: int) -> bool:
        if len(self.fence_posts) <= MIN_FENCE_POSTS:
            return False
        del self.fence_posts[index]
        return True

    def move_zone(self, index: int, point: tuple[float, float]) -> None:
        self.zones[index].x, self.zones[index].z = self._inside_plan(point)

    def rotate_zone(self, index: int, degrees: float) -> None:
        self.zones[index].angle = (self.zones[index].angle + degrees) % 360

    def scale_zone(self, index: int, factor: float) -> None:
        zone = self.zones[index]
        zone.scale = round(max(ZONE_SCALE_RANGE[0], min(ZONE_SCALE_RANGE[1], zone.scale * factor)), 3)

    def reset_plan(self) -> None:
        self.fence_posts = list(DEFAULT_FENCE)
        for zone in self.zones:
            zone.reset()

    def plan_key(self) -> tuple:
        return (tuple(self.hull), tuple(zone.key() for zone in self.zones))

    # ------------------------------------------------------------------ diseño editable
    @property
    def wheel_base(self) -> tuple[float, float]:
        return self.layout.wheel

    @property
    def carousel_center(self) -> tuple[float, float, float]:
        return self.layout.carousel[0], 0.0, self.layout.carousel[1]

    @property
    def coaster_center(self) -> tuple[float, float]:
        xs, zs = zip(*self.control_points)
        return sum(xs) / len(xs), sum(zs) / len(zs)

    def layout_issues(self) -> dict:
        return layout_issues(self.layout, self.hull, self.track_2d)

    def move_item(self, kind: str, index: int, point: tuple[float, float]) -> None:
        """Mueve un elemento del diseño; la montaña rusa se traslada entera con sus controles."""
        layout = self.layout
        if kind == "coaster":
            cx, cz = self.coaster_center
            xs, zs = zip(*self.control_points)
            dx = max(-TRACK_EDIT_LIMIT - min(xs), min(TRACK_EDIT_LIMIT - max(xs), point[0] - cx))
            dz = max(-TRACK_EDIT_LIMIT - min(zs), min(TRACK_EDIT_LIMIT - max(zs), point[1] - cz))
            self.control_points = [(round(x + dx, 3), round(z + dz, 3)) for x, z in self.control_points]
            self.rebuild_track()
        elif kind == "wheel":
            layout.wheel = layout.clamp(point)
        elif kind == "carousel":
            layout.carousel = layout.clamp(point)
        elif kind == "kiosk":
            layout.kiosks[index].x, layout.kiosks[index].z = layout.clamp(point)
        elif kind == "prop":
            layout.props[index].x, layout.props[index].z = layout.clamp(point)
        elif kind == "path_point":
            path, control = divmod(index, 4)
            layout.paths[path].controls[control] = layout.clamp(point)

    def rotate_item(self, kind: str, index: int, degrees: float) -> None:
        if kind == "kiosk":
            self.layout.kiosks[index].angle = (self.layout.kiosks[index].angle + degrees) % 360
        elif kind == "prop":
            self.layout.props[index].angle = (self.layout.props[index].angle + degrees) % 360

    def remove_item(self, kind: str, index: int) -> bool:
        """Quita casetas, mobiliario o senderos; las atracciones no se pueden quitar."""
        if kind == "kiosk":
            del self.layout.kiosks[index]
        elif kind == "prop":
            del self.layout.props[index]
        elif kind == "path_point":
            del self.layout.paths[index // 4]
        else:
            return False
        return True

    def apply_template(self, index: int) -> None:
        self.template_index = index % len(TEMPLATES)
        self.layout = template(self.template_index)

    def layout_data(self) -> dict:
        """Diseño completo: elementos, trazado de la montaña rusa y postes del cerco."""
        data = self.layout.to_dict()
        data["track"] = [[x, z, y] for (x, z), y in zip(self.control_points, self.track_heights)]
        data["fence"] = [list(post) for post in self.fence_posts]
        return data

    def save_layout(self, path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.layout_data(), ensure_ascii=False, indent=1), encoding="utf-8")

    def load_layout(self, path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self.layout = ParkLayout.from_dict(data)
        if len(data.get("track", [])) >= MIN_CONTROL_POINTS:
            self.control_points = [(x, z) for x, z, _ in data["track"]]
            self.track_heights = [max(MIN_CONTROL_HEIGHT, min(MAX_CONTROL_HEIGHT, y)) for _, _, y in data["track"]]
            self.rebuild_track()
        if len(data.get("fence", [])) >= MIN_FENCE_POSTS:
            self.fence_posts = [tuple(post) for post in data["fence"]]
