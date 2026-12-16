"""Pruebas del constructor del parque (no requieren OpenGL).

Uso: python -m unittest discover tests
"""
import json
import tempfile
import unittest
from pathlib import Path

from park3d.scene.layout import (
    CATALOG, COLUMNS, ENTRANCE_CELL, ROWS, Layout, cell_center, footprint_cells, world_to_cell,
)
from park3d.scene.layout import example_layout
from park3d.scene.park import TRACK_LIMIT_X, TRACK_LIMIT_Z, ParkModel


class GridTests(unittest.TestCase):
    def test_cell_roundtrip(self):
        for cell in ((0, 0), (COLUMNS - 1, ROWS - 1), (17, 9)):
            self.assertEqual(world_to_cell(cell_center(cell)), cell)

    def test_rotation_swaps_footprint(self):
        self.assertEqual(len(footprint_cells("wheel", (0, 0), 0)), 32)
        self.assertEqual(max(c for c, _ in footprint_cells("wheel", (0, 0), 1)), 3)
        self.assertEqual(max(r for _, r in footprint_cells("wheel", (0, 0), 1)), 7)


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.layout = Layout()

    def test_starts_with_fixed_entrance(self):
        entrance = self.layout.first("entrance")
        self.assertEqual(entrance.cell, ENTRANCE_CELL)
        self.assertFalse(self.layout.remove(entrance.ident))
        self.assertFalse(self.layout.move(entrance.ident, (0, 0)))
        self.assertFalse(self.layout.rotate(entrance.ident))

    def test_no_overlap(self):
        kiosk = self.layout.add("kiosk", (5, 5))
        self.assertIsNotNone(kiosk)
        self.assertIsNone(self.layout.add("tree", (6, 6)))
        self.assertEqual(self.layout.check("tree", (6, 6)), "Choca con otro objeto.")
        self.assertIsNotNone(self.layout.add("tree", (8, 5)))

    def test_bounds(self):
        self.assertIsNone(self.layout.add("kiosk", (-1, 0)))
        self.assertIsNone(self.layout.add("kiosk", (COLUMNS - 2, 0)))
        self.assertIsNotNone(self.layout.add("kiosk", (COLUMNS - 3, 0)))

    def test_unique_rides(self):
        self.assertIsNotNone(self.layout.add("carousel", (0, 0)))
        self.assertIsNone(self.layout.add("carousel", (20, 0)))
        self.assertIn("Ya existe", self.layout.check("carousel", (20, 0)))

    def test_move_keeps_occupancy_consistent(self):
        bench = self.layout.add("bench", (0, 0))
        self.assertTrue(self.layout.move(bench.ident, (10, 10)))
        self.assertIsNone(self.layout.item_at((0, 0)))
        self.assertIs(self.layout.item_at((11, 10)), bench)
        # Moverlo sobre sí mismo desplazado una celda debe permitirse.
        self.assertTrue(self.layout.move(bench.ident, (11, 10)))
        self.assertEqual(sum(1 for owner in self.layout.occupancy.values() if owner == bench.ident), 2)

    def test_failed_move_changes_nothing(self):
        a = self.layout.add("kiosk", (0, 0))
        self.layout.add("kiosk", (5, 0))
        revision = self.layout.revision
        self.assertFalse(self.layout.move(a.ident, (4, 0)))
        self.assertEqual(a.cell, (0, 0))
        self.assertEqual(self.layout.revision, revision)

    def test_rotate_and_blocked_rotation(self):
        wheel = self.layout.add("wheel", (10, 10))
        self.assertTrue(self.layout.rotate(wheel.ident))
        self.assertEqual(wheel.size, (4, 8))
        self.assertEqual(len(wheel.cells()), 32)
        for _ in range(3):
            self.assertTrue(self.layout.rotate(wheel.ident))
        self.assertEqual((wheel.rotation, wheel.cell), (0, (10, 10)))
        self.assertIsNotNone(self.layout.add("tree", (13, 15)))   # libre ahora, ocupada al girar
        self.assertFalse(self.layout.rotate(wheel.ident))
        self.assertEqual(wheel.rotation, 0)

    def test_occupancy_matches_items(self):
        for kind, cell in (("coaster", (0, 0)), ("wheel", (20, 0)), ("path", (19, 15)), ("lamp", (30, 20))):
            self.assertIsNotNone(self.layout.add(kind, cell), kind)
        expected = {cell: item.ident for item in self.layout.items for cell in item.cells()}
        self.assertEqual(self.layout.occupancy, expected)
        for item in list(self.layout.items):
            self.layout.remove(item.ident)
        self.assertEqual(len(self.layout.items), 1)
        self.assertEqual(len(self.layout.occupancy), len(self.layout.first("entrance").cells()))

    def test_matrix_places_local_origin_at_center(self):
        carousel = self.layout.add("carousel", (4, 4), rotation=1)
        x, z = carousel.to_world((0.0, 0.0))
        self.assertAlmostEqual(x, carousel.center()[0])
        self.assertAlmostEqual(z, carousel.center()[1])
        # Un cuarto de vuelta lleva el eje local X al eje Z.
        dx, dz = carousel.to_world((1.0, 0.0))
        self.assertAlmostEqual(dx - x, 0.0)
        self.assertAlmostEqual(dz - z, 1.0)

    def test_fence_surrounds_everything(self):
        self.layout.add("kiosk", (0, 0))
        self.layout.add("tree", (COLUMNS - 1, 5))
        hull = self.layout.fence_hull()
        xs, zs = [x for x, _ in hull], [z for _, z in hull]
        for item in self.layout.items:
            for x, z in item.corners():
                self.assertTrue(min(xs) < x < max(xs) and min(zs) < z < max(zs))

    def test_every_catalog_item_fits_somewhere(self):
        for kind, item_type in CATALOG.items():
            if item_type.fixed:
                continue
            layout = Layout()
            if kind == "visitor":
                layout.add("path", (0, 0))
            self.assertIsNotNone(layout.add(kind, (0, 0)), kind)


class SaveTests(unittest.TestCase):
    def test_roundtrip(self):
        park = ParkModel()
        park.layout.add("carousel", (2, 2))
        park.layout.add("tree", (12, 3))
        park.set_wheel(radius=3.0, gondolas=9)
        park.move_control_height(2, 6.0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sub" / "parque.json"
            park.save(path)
            other = ParkModel()
            self.assertEqual(other.load(path), 0)
        self.assertEqual(other.layout.key(), park.layout.key())
        self.assertEqual((other.wheel_radius, other.wheel_gondolas), (3.0, 9))
        self.assertAlmostEqual(other.track_heights[2], 6.0)

    def test_corrupt_file_leaves_park_untouched(self):
        park = ParkModel()
        park.layout.add("kiosk", (0, 0))
        before = (park.layout.key(), list(park.control_points), park.wheel_radius)
        for bad in ({}, {"version": 99}, {"version": 1, "layout": {"items": []}},
                    {**park.to_dict(), "coaster": [[0, 0, 2]] * 3},
                    {**park.to_dict(), "wheel": {"radius": "nan", "gondolas": 8, "speed": 5}},
                    {**park.to_dict(), "wheel": {"radius": 10**400, "gondolas": 8, "speed": 5}},
                    {**park.to_dict(), "layout": None}):
            with self.assertRaises(ValueError):
                park.load_dict(bad)
        self.assertEqual((park.layout.key(), list(park.control_points), park.wheel_radius), before)

    def test_invalid_items_are_skipped_and_values_clamped(self):
        data = ParkModel().to_dict()
        data["layout"].pop("visitors")  # partidas anteriores sin la lista opcional de visitantes
        data["layout"]["items"] = [
            {"kind": "kiosk", "column": 0, "row": 0},
            {"kind": "kiosk", "column": 1, "row": 1},            # se superpone
            {"kind": "castillo", "column": 9, "row": 9},         # no existe
            {"kind": "entrance", "column": 9, "row": 9},         # fija
            {"kind": "tree", "column": "x", "row": 1},           # dato inválido
            {"kind": "tree", "column": 500, "row": 1},           # fuera del terreno
            {"kind": "tree", "column": float("inf"), "row": 1}, # no se puede convertir a una celda
        ]
        data["wheel"]["radius"] = 99
        park = ParkModel()
        self.assertEqual(park.load_dict(data), 6)
        self.assertEqual(park.layout.count("kiosk"), 1)
        self.assertEqual(park.wheel_radius, 3.4)
        json.dumps(park.to_dict())


class PlacedRideTests(unittest.TestCase):
    def test_example_park(self):
        layout = example_layout()
        self.assertTrue(all(layout.has(kind) for kind in ("coaster", "wheel", "carousel", "entrance")))
        expected = {cell: item.ident for item in layout.items for cell in item.cells()}
        self.assertEqual(layout.occupancy, expected)

    def test_default_track_fits_lot_and_completes(self):
        park = ParkModel()
        self.assertEqual(park.stall_indices, [])
        half_x, half_z = CATALOG["coaster"].width / 2, CATALOG["coaster"].depth / 2
        for x, _, z in park.track_3d:
            self.assertLess(abs(x), half_x - 1.0)
            self.assertLess(abs(z), half_z - 1.0)

    def test_track_points_are_clamped_to_lot(self):
        park = ParkModel()
        park.move_control_point(0, (50.0, -50.0))
        self.assertEqual(park.control_points[0], (TRACK_LIMIT_X, -TRACK_LIMIT_Z))
        index = park.insert_control_point((-99.0, 99.0))
        self.assertEqual(park.control_points[index], (-TRACK_LIMIT_X, TRACK_LIMIT_Z))
        # La B-spline queda dentro de la envolvente convexa de sus puntos de control.
        for x, _, z in park.track_3d:
            self.assertLessEqual(abs(x), TRACK_LIMIT_X + 1e-9)
            self.assertLessEqual(abs(z), TRACK_LIMIT_Z + 1e-9)

    def test_ride_to_world_follows_item(self):
        park = ParkModel()
        park.layout = Layout()
        wheel = park.layout.add("wheel", (10, 10))
        cx, cz = wheel.center()
        self.assertEqual(park.ride_to_world(1, (0.0, 2.0, 0.0)), (cx, 2.0, cz))
        self.assertTrue(park.layout.rotate(wheel.ident))
        x, y, z = park.ride_to_world(1, (1.0, 3.0, 0.0))
        cx, cz = wheel.center()
        self.assertAlmostEqual(x, cx)
        self.assertAlmostEqual(z, cz + 1.0)
        self.assertEqual(y, 3.0)

    def test_unplaced_ride(self):
        park = ParkModel()
        park.layout.remove(park.ride_item("carousel").ident)
        self.assertFalse(park.ride_placed(2))
        self.assertEqual(park.ride_frame(2), (0.0, 0.0, 0.0))
        self.assertEqual(park.ride_to_world(2, (1.0, 2.0, 3.0)), (1.0, 2.0, 3.0))

    def test_fence_opens_at_gate(self):
        hull = ParkModel().hull
        self.assertTrue(any(abs(z - 13.04) < 1e-9 for _, z in hull))


if __name__ == "__main__":
    unittest.main()
