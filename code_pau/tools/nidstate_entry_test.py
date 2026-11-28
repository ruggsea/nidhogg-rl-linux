#!/usr/bin/env python3
"""No-game unit tests for the multiplayer entry gate (LIMITATIONS 42-43).

Imports the real code_pau/nidstate.py and stubs only its measurement primitives, so the
functions under test (`in_match`, `live_match`, `enter_match_v2`) are the code that runs
on the farm. No game, no display, no spy.

    .venv/bin/python code_pau/tools/nidstate_entry_test.py
Exit 0 = all pass. The live end-to-end check is tools/entry_swap_check.py.
"""
import os
import sys
import unittest

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)

import numpy as np  # noqa: E402
import nidstate as s  # noqa: E402


class _FakeTime:
    """time() advances 1 s per call, sleep() is free, so the spawn poll is instant."""

    def __init__(self):
        self.t = 0.0

    def time(self):
        self.t += 1.0
        return self.t

    def sleep(self, _s):
        pass


class InMatchBothPlayers(unittest.TestCase):
    """L42: one responding record is not a live match."""

    def setUp(self):
        s.menu_geometry = lambda i, name="": None
        s._wall_x = lambda i, name="": None

    def test_p2_none_rejected(self):
        s.find_players_by_input = lambda i, hold=0.8: {"P1": 1, "P2": None}
        self.assertFalse(s.in_match(0))

    def test_no_players_rejected(self):
        s.find_players_by_input = lambda i, hold=0.8: None
        self.assertFalse(s.in_match(0))

    def test_both_players_accepted(self):
        s.find_players_by_input = lambda i, hold=0.8: {"P1": 1, "P2": 2}
        self.assertTrue(s.in_match(0))


class LiveMatchRoomGate(unittest.TestCase):
    """L43: a menu room is not an arena even with both players drivable."""

    def setUp(self):
        s.in_match = lambda i, name="": True

    def test_arena_room_accepted(self):
        s.room_index = lambda i: 29
        self.assertTrue(s.live_match(0))

    def test_menu_room_rejected(self):
        s.room_index = lambda i: 4
        self.assertFalse(s.live_match(0))

    def test_unknown_room_rejected(self):
        s.room_index = lambda i: None
        self.assertFalse(s.live_match(0))

    def test_not_in_match_rejected(self):
        s.in_match = lambda i, name="": False
        s.room_index = lambda i: 29
        self.assertFalse(s.live_match(0))


class EnterMatchV2RoomGate(unittest.TestCase):
    """enter_match_v2 must not return True on a menu room (episode-19 rooms_seen=[4])."""

    def setUp(self):
        s.time = _FakeTime()
        s.menu_geometry = lambda i, name="": None
        # None for the in_match wall probe, a value for the v2 park wall.
        s._wall_x = lambda i, name="": 100.0 if name == "v2w" else None
        s.find_players_by_input = lambda i, hold=0.8: {"P1": 1, "P2": 2}
        s.enter_ready = lambda i, tries=8, wait=1.0: True
        s.on_stage_select = lambda i, name="": True
        s.frame = lambda i, name="": np.zeros((200, 320, 4), dtype=np.uint8)
        s._walk_to_x = lambda i, which, target, **kw: True
        s.n.key = lambda i, k, hold=0.0: None

    def test_menu_room_rejected(self):
        s.room_index = lambda i: 4
        self.assertFalse(s.enter_match_v2(0, verbose=False))

    def test_arena_room_accepted(self):
        s.room_index = lambda i: 29
        self.assertTrue(s.enter_match_v2(0, verbose=False))


if __name__ == "__main__":
    unittest.main(verbosity=2)