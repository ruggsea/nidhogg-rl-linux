"""Unit tests for the acquire path's live-match acceptance (supervisor 2026-12-02T03:2xZ).

Measured defect: `_acquire_episode` bound the fighter pair through `room_sequence_proof.enter_bound`
-> `sm.bind` -> `find_players_by_input`, which on this build returns non-records (type word
4294967295, ids in the billions), so a plainly live match (fv=True room=29 wall=None yel=0, judged by
entry_health.snapshot) was refused and the next acquisition relaunched it - every RELAUNCH in
logs/train_win_20261203T0205*.log, zero episodes.

Run:  ~/nf-p/venv/bin/python3 tools/train_acquire_test.py     (from ~/nf-p/code_pau)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidlinux                                                    # noqa: E402
import train_win as TW                                             # noqa: E402
from tools import entry_health as eh                               # noqa: E402


class _Mgr:
    iid = 0
    proc = None
    started_at = None
    bound_inst = 1

    def __init__(self):
        type(self).proc = None


class _RspNone:
    called = 0

    def enter_bound(self, iid=0, relaunch=True, verbose=True):
        type(self).called += 1
        return None, None, []


class _RspPid:
    def enter_bound(self, iid=0, relaunch=True, verbose=True):
        return 9999, "bound", []


class AcquireLiveAccept(unittest.TestCase):
    def setUp(self):
        self._rsp, self._gp = TW._rsp, nidlinux._game_pid
        self._drv = eh.drivable_now
        eh.drivable_now = staticmethod(lambda iid=0: False)
        self._flr = eh.fighter_on_floor
        eh.fighter_on_floor = staticmethod(lambda iid=0: True)
        self._round = TW.round_now
        TW.round_now = staticmethod(lambda iid=0, min_move=10.0: (
            {"id": 103457, "type": 244, "x": 1058.0, "y": 192.0, "addr": 0x1901400},
            {"id": 103460, "type": 155, "x": 1112.0, "y": 192.0, "addr": 0x1901200}, "ok"))
        _RspNone.called = 0
        TW._rsp = _RspNone()
        nidlinux._game_pid = staticmethod(lambda iid=0: 4242)
        eh.read_xy = lambda iid=0: (1058.0, 1112.0)
        self.mgr = _Mgr()

    def tearDown(self):
        TW._rsp, nidlinux._game_pid = self._rsp, self._gp
        eh.drivable_now = self._drv
        eh.fighter_on_floor = self._flr
        TW.round_now = self._round

    def test_live_arena_without_bind_is_accepted(self):
        """fv False, room 29: the exact state the relaunch fired on. Must accept, not refuse."""
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": False, "room": 29,
                                          "wall": None, "yel": 0, "ready": False}
        self.assertEqual(TW._acquire_episode(self.mgr), 4242)
        self.assertIsNotNone(self.mgr.proc)
        self.assertIsNone(self.mgr.bound_inst)

    def test_fv_true_without_room_is_refused(self):
        """fv is a documented false positive on this build (the select screen read fv=True with a
        roster census), so fv alone is no longer an accept."""
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": True, "room": None,
                                          "wall": None, "yel": 0, "ready": True}
        self.assertIsNone(TW._acquire_episode(self.mgr))

    def test_room_with_a_fighter_on_the_floor_is_accepted(self):
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": False, "room": 29,
                                          "wall": None, "yel": 0, "ready": False}
        self.assertEqual(TW._acquire_episode(self.mgr), 4242)
        self.assertEqual(_RspNone.called, 0)

    def test_already_live_is_never_entered_or_relaunched(self):
        """Room 29 and a drivable fighter: enter_bound must not run, so its second attempt cannot
        call relaunch (room_sequence_proof.py:79) - the relaunch at 2026-12-03T02:4xZ."""
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": False, "room": 29,
                                          "wall": None, "yel": 0, "ready": False}
        eh.drivable_now = staticmethod(lambda iid=0: True)
        self.assertEqual(TW._acquire_episode(self.mgr), 4242)
        self.assertEqual(_RspNone.called, 0)

    def test_menu_census_inside_an_arena_room_is_refused(self):
        """The 04:4xZ measurement: room 29 and fv True with a roster census (no fighter on the floor)
        must NOT be accepted - seven episodes were played on that screen and all came out
        invalid:not-live."""
        eh.fighter_on_floor = staticmethod(lambda iid=0: False)
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": True, "room": 29,
                                          "wall": 159.5, "yel": 0, "ready": True}
        self.assertIsNone(TW._acquire_episode(self.mgr))

    def test_menu_room_is_refused(self):
        """room 20 is rMatchStats and fv False: not a live match, so still no episode."""
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": False, "room": 20,
                                          "wall": None, "yel": 0, "ready": False}
        self.assertIsNone(TW._acquire_episode(self.mgr))

    def test_bound_pid_is_unchanged(self):
        """The existing route must keep working: a bound pid still wins and is returned as-is."""
        TW._rsp = _RspPid()
        eh.snapshot = lambda tag, iid=0: {"tag": tag, "fv": False, "room": None,
                                          "wall": None, "yel": 0, "ready": False}
        self.assertEqual(TW._acquire_episode(self.mgr), 9999)




class PickPair(unittest.TestCase):
    """The pair rule on the census measured 2026-12-03T04:1xZ, where the type word does not name us.

    Pressing `d` moved record 106118 (type 244, x 1122 -> 1190, y=192) by +68 px; the arrow keys moved
    106229 (type 155, y=160). The row's `me` was the arrows-driven record under the type-word rule.
    """

    RECS = [{"id": 106229, "type": 155, "x": 1323.0, "y": 160.0},
            {"id": 106121, "type": 155, "x": 1025.0, "y": 192.0},
            {"id": 105937, "type": 155, "x": 1097.0, "y": 136.0},
            {"id": 105934, "type": 244, "x": 885.0, "y": 136.0},
            {"id": 106118, "type": 244, "x": 1239.0, "y": 192.0}]

    def test_measured_id_wins_over_the_type_word(self):
        me, them = TW._pick_pair(self.RECS, measured_id=106118, measured_type=244)
        self.assertEqual(me["id"], 106118)

    def test_opponent_is_the_nearest_floor_record_not_a_roster_sprite(self):
        me, them = TW._pick_pair(self.RECS, measured_id=106118, measured_type=244)
        self.assertEqual(them["id"], 106121)          # (1025,192), not 105937 at (1097,136)

    def test_two_records_of_the_same_type_word(self):
        recs = [{"id": 1, "type": 244, "x": 800.0, "y": 192.0},
                {"id": 2, "type": 244, "x": 900.0, "y": 192.0}]
        me, them = TW._pick_pair(recs, measured_id=1, measured_type=244)
        self.assertEqual((me["id"], them["id"]), (1, 2))

    def test_type_word_still_used_when_nothing_was_measured(self):
        me, them = TW._pick_pair(self.RECS, measured_id=None, measured_type=155)
        self.assertEqual(me["type"], 155)

    def test_unknown_measured_id_falls_back(self):
        me, them = TW._pick_pair(self.RECS, measured_id=999999, measured_type=244)
        self.assertEqual(me["type"], 244)


class PickPairOnTheLoggedCensus(unittest.TestCase):
    """The census rows the supervisor read out of logs/train_win_20261203T040624Z.log.

    Identity was measured (actor=244 id 103457, on the floor at y=192, x 1156->1201) with the opponent
    103568 (type 155, y=160) moving 1338->1382, while the probe watched 155 id 102833 (a parked sprite
    at x=1889, y=96) and 244 id 102698 (absent from the census). Expected pair: me=103457, them=103568.
    """

    def test_logged_rows(self):
        recs = [{"id": 103457, "type": 244, "x": 1201.0, "y": 192.0},
                {"id": 103568, "type": 155, "x": 1382.0, "y": 160.0}]
        me, them = TW._pick_pair(recs, measured_id=103457, measured_type=244,
                                 moving_ids={103457, 103568})
        self.assertEqual((me["id"], them["id"]), (103457, 103568))

    def test_logged_rows_with_a_nearer_roster_sprite(self):
        """A sprite nearer in x than the opponent must not become `them` when we are on the floor."""
        recs = [{"id": 103457, "type": 244, "x": 1201.0, "y": 192.0},
                {"id": 103568, "type": 155, "x": 1382.0, "y": 160.0},
                {"id": 999001, "type": 155, "x": 1210.0, "y": 136.0}]
        me, them = TW._pick_pair(recs, measured_id=103457, measured_type=244,
                                 moving_ids={103457, 103568})     # the sprite is not moving
        self.assertEqual(them["id"], 103568)


class RoundPick(unittest.TestCase):
    """The two round guards, on the census measured 2026-12-03T06:2xZ (room 29)."""

    BEFORE = [{"id": 103460, "type": 155, "x": 1112.0, "y": 192.0},
              {"id": 103457, "type": 244, "x": 1058.0, "y": 192.0},
              {"id": 102833, "type": 155, "x": 1889.0, "y": 96.0},
              {"id": 103276, "type": 155, "x": 468.0, "y": 127.0},
              {"id": 103158, "type": 244, "x": 301.0, "y": 127.0},
              {"id": 102698, "type": 244, "x": 1922.0, "y": 96.0}]

    def _after(self, dx_me=18.0, dx_them=0.0):
        out = [dict(r) for r in self.BEFORE]
        for r in out:
            if r["id"] == 103457:
                r["x"] += dx_me
            if r["id"] == 103460:
                r["x"] += dx_them
        return out

    def test_a_real_round_names_the_record_our_press_moved(self):
        me, them, why = TW.round_pick(self.BEFORE, self._after(18.0))
        self.assertEqual((me["id"], them["id"], why), (103457, 103460, "ok"))

    def test_overlay_sprites_are_not_fighters(self):
        me, them, why = TW.round_pick(self.BEFORE, self._after(18.0))
        self.assertGreaterEqual(me["y"], 170.0)
        self.assertGreaterEqual(them["y"], 170.0)

    def test_one_fighter_on_the_floor_is_not_a_round(self):
        before = [self.BEFORE[1], self.BEFORE[2], self.BEFORE[3]]
        me, them, why = TW.round_pick(before, before)
        self.assertIsNone(me)
        self.assertIn("need 2", why)

    def test_a_three_pixel_wobble_is_not_a_drive(self):
        me, them, why = TW.round_pick(self.BEFORE, self._after(3.0))
        self.assertIsNone(me)
        self.assertIn("moved nothing", why)

    def test_opponent_far_away_is_not_a_round(self):
        after = self._after(18.0)
        for r in after:
            if r["id"] == 103460:
                r["x"] = 3000.0
        me, them, why = TW.round_pick(self.BEFORE, after)
        self.assertIsNone(me)
        self.assertIn("within", why)


if __name__ == "__main__":
    unittest.main(verbosity=2)
