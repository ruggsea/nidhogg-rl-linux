"""Geometry sensors: real-data smoke + synthetic, fully-known-grid fixtures.

Fixtures are fully synthetic (documented as such) and let the sensors be checked
against known walls/pits/floors. Real data is loaded only for the parser smoke
test, skipped cleanly when the file is missing.
"""
import math
import os
import unittest

from league import geometry

DATA_WIN = "/home/ruggsea/nf-p/game/data.win"


def _synthetic(width=1000, height=200, cell=10):
    # fully known fixture: open air ("void"), solid floor across the bottom two rows
    cols = max(1, math.ceil(width / cell))
    rows = max(1, math.ceil(height / cell))
    cells = [["void"] * cols for _ in range(rows)]
    for c in range(cols):
        cells[rows - 2][c] = "solid"
        cells[rows - 1][c] = "solid"
    return {
        "room_id": 26, "name": "rCastleTest", "width": width, "height": height,
        "world": "Castle", "layout": "solid_ground", "layout_confidence": "name_heuristic",
        "is_arena": True, "f4": 0, "f5": 0,
        "grid": {"cell_w": cell, "cell_h": cell, "cols": cols, "rows": rows, "cells": cells},
        "instances": None, "source": "synthetic",
    }


def _sensor(room, nx, ny, dir_val=+1):
    return geometry.room_sensor(room["room_id"], nx, ny, dir_val, rooms={room["room_id"]: room})


class SensorContract(unittest.TestCase):
    def test_unknown_room_and_bad_dir(self):
        s = geometry.room_sensor(9999, 0.5, 0.5, +1, rooms={})
        self.assertEqual(s["sensor_confidence"], "unknown")
        self.assertIsNone(s["floor_dist_down"])
        with self.assertRaises(ValueError):
            geometry.room_sensor(26, 0.5, 0.5, 0, rooms={})

    def test_fighter_outside_extent_is_unknown(self):
        room = _synthetic()
        s = _sensor(room, 1.5, 0.5, +1)
        self.assertEqual(s["sensor_confidence"], "unknown")
        self.assertIsNone(s["floor_dist_down"])
        self.assertEqual(s["room_name"], "rCastleTest")

    def test_floor_dist_down_at_fighter_position(self):
        room = _synthetic()  # fully known fixture: floor at bottom two rows
        s = _sensor(room, 0.5, 0.5, +1)
        self.assertAlmostEqual(s["floor_dist_down"], 80.0)   # y=100 -> floor top y=180
        self.assertAlmostEqual(s["ceiling_dist"], 100.0)    # extent fallback (no ceiling cells)
        self.assertEqual(s["sensor_confidence"], "real")

    def test_ceiling_dist_known_ceiling_cell(self):
        room = _synthetic()
        grid = room["grid"]
        for c in range(grid["cols"]):
            grid["cells"][2][c] = "ceiling"  # full-width ceiling at row 2
        s = _sensor(room, 0.5, 0.5, +1)
        self.assertAlmostEqual(s["ceiling_dist"], 70.0)  # y=100 -> ceiling cell bottom y=30
        self.assertEqual(s["sensor_confidence"], "real")

    def test_floor_extent_fallback_when_nothing_known(self):
        room = _synthetic()
        grid = room["grid"]
        grid["cells"] = [["unknown"] * grid["cols"] for _ in range(grid["rows"])]
        s = _sensor(room, 0.5, 0.5, +1)
        self.assertAlmostEqual(s["floor_dist_down"], 100.0)  # extent fallback
        self.assertAlmostEqual(s["ceiling_dist"], 100.0)
        self.assertEqual(s["sensor_confidence"], "heuristic")

    def test_mirror_invariance(self):
        room = _synthetic()
        pos_right = _sensor(room, 0.8, 0.5, +1)
        pos_left = _sensor(room, 0.8, 0.5, -1)
        self.assertAlmostEqual(pos_right["floor_dist_down"], pos_left["floor_dist_down"])
        self.assertAlmostEqual(pos_right["ceiling_dist"], pos_left["ceiling_dist"])
        self.assertAlmostEqual(pos_right["wall_dist_left"], pos_left["wall_dist_left"])
        self.assertAlmostEqual(pos_right["wall_dist_right"], pos_left["wall_dist_right"])
        self.assertNotAlmostEqual(pos_right["wall_dist_ahead"], pos_right["wall_dist_behind"])
        self.assertAlmostEqual(pos_right["wall_dist_ahead"], 200.0)   # right edge
        self.assertAlmostEqual(pos_right["wall_dist_behind"], 800.0)  # left edge
        self.assertAlmostEqual(pos_left["wall_dist_ahead"], 800.0)    # swapped
        self.assertAlmostEqual(pos_left["wall_dist_behind"], 200.0)

    def test_wall_ahead_correct_side(self):
        room = _synthetic()
        # interior wall column at x=350 (col 35), full height
        for r in range(room["grid"]["rows"]):
            room["grid"]["cells"][r][35] = "wall"
        s = _sensor(room, 0.25, 0.5, +1)  # fighter at x=250
        self.assertAlmostEqual(s["wall_dist_ahead"], 100.0)   # interior wall at x=350
        self.assertAlmostEqual(s["wall_dist_behind"], 250.0)  # left edge
        s = _sensor(room, 0.25, 0.5, -1)
        self.assertAlmostEqual(s["wall_dist_ahead"], 250.0)   # left edge
        self.assertAlmostEqual(s["wall_dist_behind"], 100.0)  # interior wall (now behind)
        self.assertAlmostEqual(s["wall_dist_left"], 250.0)    # left edge (no interior wall left)
        self.assertAlmostEqual(s["wall_dist_right"], 100.0)   # interior wall col 35

    def test_pit_below_fighter_removes_floor(self):
        room = _synthetic()
        cells = room["grid"]["cells"]
        # pit in the fighter's column (col 25), one row below the fighter row (row 10)
        cells[11][25] = "pit"
        s = _sensor(room, 0.25, 0.5, +1)
        self.assertIsNone(s["floor_dist_down"])
        self.assertIsNone(s["ground_elevation"])
        self.assertAlmostEqual(s["pit_dist_down"], 10.0)  # cell top y=110, fighter y=100
        self.assertAlmostEqual(s["wall_dist_ahead"], 750.0)  # no interior barrier ahead

    def test_pit_ahead_and_door_platform_flags(self):
        room = _synthetic()
        cells = room["grid"]["cells"]
        cells[10][34] = "pit"
        cells[10][36] = "door"
        cells[10][35] = "platform"
        s = _sensor(room, 0.25, 0.5, +1)  # fighter x=250, facing right
        self.assertAlmostEqual(s["pit_ahead"], 90.0)    # cell x=340 -> dist 90
        self.assertTrue(s["door_ahead"])
        self.assertTrue(s["platform_ahead"])
        s = _sensor(room, 0.25, 0.5, -1)  # facing left: no door/platform
        self.assertIsNone(s["pit_ahead"])
        self.assertFalse(s["door_ahead"])
        self.assertFalse(s["platform_ahead"])

class RealDataSmoke(unittest.TestCase):
    @unittest.skipIf(not os.path.exists(DATA_WIN), "data.win missing")
    def test_parser_smoke(self):
        rooms = geometry.parse_rooms(DATA_WIN)
        self.assertIn(29, rooms)
        self.assertEqual(rooms[29]["name"], "rCastleCenter")
        for rid in (47, 56, 64, 73):
            self.assertIn(rid, rooms)
        self.assertEqual(rooms[47]["world"], "Mines")
        self.assertEqual(rooms[56]["world"], "Sky")
        self.assertEqual(rooms[64]["world"], "Wilds")
        self.assertEqual(rooms[73]["world"], "Cemetery")
        for rid in (43, 53, 61, 70, 79):
            self.assertNotEqual(rooms[rid]["world"], "menu")
        r = rooms[29]
        self.assertEqual(r["is_arena"], True)
        self.assertEqual(r["instances"]["instance_count"], 8)
        self.assertEqual(r["instances"]["main_instance"][0], 1)
        # extent sensors work on the real room
        s = geometry.room_sensor(29, 0.5, 0.5, +1, rooms=rooms)
        self.assertAlmostEqual(s["floor_dist_down"], 120.0)
        self.assertAlmostEqual(s["wall_dist_right"], 960.0)
        self.assertEqual(s["sensor_confidence"], "heuristic")
        # real extent grid: no known pit/door content
        self.assertIsNone(s["pit_ahead"])
        self.assertIsNone(s["door_ahead"])
        self.assertIsNone(s["platform_ahead"])

    def test_no_sensors_need_i_o(self):
        # room_sensor must not touch the data file (uses cache or injected rooms)
        s = geometry.room_sensor(29, 0.5, 0.5, +1, rooms=geometry.cached_rooms())
        self.assertIn(s["sensor_confidence"], ("heuristic", "unknown"))


if __name__ == "__main__":
    unittest.main()
