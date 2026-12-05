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
        """The 04:4xZ measurement: room 29 and fv True with a roster census (no fighter moves) must NOT
        be accepted - seven episodes were played on that screen and all came out invalid:not-live. The
        refusal now comes from the round rule (movement), not from a height."""
        TW.round_now = staticmethod(lambda iid=0, min_move=10.0: (
            None, None, "0 fighters moved >= 10 px (best 0.4; 5 records in the band)"))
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


class PickPairAtTheFightingHeight(unittest.TestCase):
    """Height beats distance (critic 472e3b6, 2026-12-05T07:2xZ): the four not-live rows of run
    `20261205-031005` carried `me` on a y=160 roster record (ids 102931/102934/102937/102940 at
    x 168-189, a new id every episode) with the fighters at y=192, and run `20261205-065611` put
    `me` on the y=96 HUD pair because those two records are only 33 px apart.

    Falsifier: with the pre-patch rule (closest cross-type pair, no height) each of these returns the
    roster/HUD pair.
    """

    # the census printed by the live run (`logs/soak_loop_20261205-065607.log`, g4)
    HUD_AND_FIGHTERS = [{"id": 104269, "type": 155, "x": 959.0, "y": 192.0},
                        {"id": 102833, "type": 155, "x": 1889.0, "y": 96.0},
                        {"id": 103820, "type": 155, "x": 778.0, "y": 160.0},
                        {"id": 103158, "type": 244, "x": 975.0, "y": 160.0},
                        {"id": 104158, "type": 244, "x": 1151.0, "y": 192.0},
                        {"id": 102698, "type": 244, "x": 1922.0, "y": 96.0},
                        {"id": 103977, "type": 244, "x": 513.0, "y": 128.0}]

    def test_the_fighters_beat_a_closer_hud_pair(self):
        me, them = TW._pick_pair(self.HUD_AND_FIGHTERS, measured_id=None, measured_type=244)
        self.assertEqual({me["id"], them["id"]}, {104158, 104269})
        self.assertEqual((me["y"], them["y"]), (192.0, 192.0))
        self.assertEqual(me["type"], 244, "measured_type still names which of the pair is ours")

    def test_a_measured_record_that_left_the_census_is_not_replaced_by_a_roster_record(self):
        """The 031005 shape: a select screen, no fighter at the fighting height, and the id the press
        test named is gone. Refuse - the row then says no probe started instead of describing a menu."""
        select = [{"id": 102931, "type": 155, "x": 186.0, "y": 160.0},
                  {"id": 102928, "type": 244, "x": 1200.0, "y": 160.0}]
        me, them = TW._pick_pair(select, measured_id=103346, measured_type=155)
        self.assertIsNone(me)
        self.assertIsNone(them)
        self.assertIn("left the census", TW._PICK_WHY)
        self.assertIn("off y=192", TW._PICK_WHY)

    def test_the_same_census_INSIDE_an_arena_is_the_fighter_pair(self):
        """Measured 2026-12-05T20:0xZ, cycle `soak_loop_20261205-200030`: the census held exactly two
        records, (103748, 155, x1440, y160) and (102639, 244, x1136, y192) - one per type - and the
        picker refused for the whole cycle (`measured id 102752 left the census and the best pair is
        32 px off y=192`), 6 of 7 rows `no_match`. Inside an arena that is wrong: this file's own
        `round_pick` docstring records fighters at y=160 in a fresh entry (2026-12-03T04:06Z, the
        opponent at y=160 while we stood at y=192). The height ORDERS the pair; it cannot veto it
        inside an arena."""
        arena = [{"id": 103748, "type": 155, "x": 1440.0, "y": 160.0},
                 {"id": 102639, "type": 244, "x": 1136.0, "y": 192.0}]
        me, them = TW._pick_pair(arena, measured_id=102752, measured_type=244, in_arena=True)
        self.assertEqual({me["id"], them["id"]}, {103748, 102639})
        self.assertEqual(me["type"], 244, "the measured type still names which of the pair is ours")
        self.assertIn("orders rather than vetoes", TW._PICK_WHY)

    def test_the_refusal_still_returns_BOTH_none(self):
        """The refusal branch must RETURN, not merely set `_PICK_WHY`: a patch on 2026-12-05T22:1xZ
        dropped the return, so every refusal in every room fell through to the pair branch and was
        reported as an acceptance with the refusal text overwritten - the assertion above caught it."""
        select = [{"id": 102931, "type": 155, "x": 186.0, "y": 160.0},
                  {"id": 102928, "type": 244, "x": 1200.0, "y": 160.0}]
        me, them = TW._pick_pair(select, measured_id=103346, measured_type=155, in_arena=False)
        self.assertIsNone(me, "a refusal must return None for me")
        self.assertIsNone(them, "a refusal must return None for them")
        self.assertIn("left the census", TW._PICK_WHY)

    def test_a_cross_type_pair_off_the_floor_still_arms_when_nothing_was_measured(self):
        """Height ORDERS, it never vetoes without a measurement (critic 2026-12-04T23:41Z): a READY
        screen with both fighters at y=128 is legitimate and must still be watched."""
        ready = [{"id": 103276, "type": 155, "x": 468.0, "y": 128.0},
                 {"id": 103158, "type": 244, "x": 301.0, "y": 128.0}]
        me, them = TW._pick_pair(ready, measured_id=None, measured_type=155)
        self.assertEqual({me["id"], them["id"]}, {103276, 103158})
        self.assertIn("press test", TW._PICK_WHY)

    def test_the_opponent_is_the_other_type_word_even_when_our_own_type_is_nearer(self):
        """Measured 2026-12-05T09:4xZ, run `20261205-093329` g0i1r3: our actor 104158 (244, y=192) and
        the nearest other record a 244 at (975,160), 82 px away, while the real opponent 103820 (155)
        stood 294 px away. The pair then held one type, `_by` collapsed to a single key and the log said
        `probe not started (pair is not one 155 and one 244)` - no travel, no reward.

        Falsifier: with the pre-patch rule (nearest of any type) `them` is 103158, same type as us.
        """
        census = [{"id": 104158, "type": 244, "x": 1025.0, "y": 192.0},
                  {"id": 103158, "type": 244, "x": 975.0, "y": 160.0},
                  {"id": 103820, "type": 155, "x": 763.0, "y": 160.0},
                  {"id": 103977, "type": 244, "x": 513.0, "y": 128.0}]
        me, them = TW._pick_pair(census, measured_id=104158, measured_type=244)
        self.assertEqual(me["id"], 104158)
        self.assertEqual(them["id"], 103820)
        self.assertEqual(them["type"], 155)
        # and the caller can now build the two-key mapping it needs
        self.assertEqual({me["type"], them["type"]}, {155, 244})

    def test_a_census_with_no_cross_type_partner_still_returns_our_record(self):
        """One type word only: `them` is the nearest other record, and the caller's own check refuses it."""
        same = [{"id": 1, "type": 244, "x": 10.0, "y": 192.0},
                {"id": 2, "type": 244, "x": 20.0, "y": 160.0}]
        me, them = TW._pick_pair(same, measured_id=1, measured_type=244)
        self.assertEqual(me["id"], 1)
        self.assertEqual(them["id"], 2)


class RoundPick(unittest.TestCase):
    """The two round guards, on the census measured 2026-12-03T06:2xZ (room 29)."""

    BEFORE = [{"id": 103460, "type": 155, "x": 1112.0, "y": 192.0},
              {"id": 103457, "type": 244, "x": 1058.0, "y": 192.0},
              {"id": 102833, "type": 155, "x": 1889.0, "y": 96.0},
              {"id": 103276, "type": 155, "x": 468.0, "y": 127.0},
              {"id": 103158, "type": 244, "x": 301.0, "y": 127.0},
              {"id": 102698, "type": 244, "x": 1922.0, "y": 96.0}]

    # The rule is MOVEMENT, not height (supervisor 2026-12-03T07:18Z): our actor 103457 at y=192 and
    # the opponent 103568 at y=160, both moving, are a round; a fixed y>=170 cut the opponent.
    LOGGED_BEFORE = [{"id": 103457, "type": 244, "x": 1156.0, "y": 192.0},
                     {"id": 103568, "type": 155, "x": 1338.0, "y": 160.0},
                     {"id": 102833, "type": 155, "x": 1889.0, "y": 96.0},
                     {"id": 102698, "type": 244, "x": 1922.0, "y": 96.0}]

    def _logged_after(self, dx_me=18.0, dx_them=44.0):
        out = [dict(r) for r in self.LOGGED_BEFORE]
        for r in out:
            if r["id"] == 103457:
                r["x"] += dx_me
            if r["id"] == 103568:
                r["x"] += dx_them
        return out

    def test_the_logged_rows_are_a_round_of_two_movers(self):
        """040624Z census: me=103457 (y=192) and the opponent 103568 (y=160) both moved."""
        me, them, why = TW.round_pick(self.LOGGED_BEFORE, self._logged_after())
        self.assertEqual(why, "ok")
        self.assertEqual({me["id"], them["id"]}, {103457, 103568})

    def test_one_mover_plus_a_nearby_second_record_is_a_round(self):
        """Measured 11:0xZ: our press moved 102639 by 29 px while the opponent stood still."""
        after = self._logged_after(dx_them=0.0)
        me, them, why = TW.round_pick(self.LOGGED_BEFORE, after)
        self.assertEqual(me["id"], 103457)
        self.assertEqual(them["id"], 103568)

    def test_a_three_pixel_wobble_is_not_a_fighter(self):
        after = self._logged_after(dx_me=3.0, dx_them=3.0)
        me, them, why = TW.round_pick(self.LOGGED_BEFORE, after)
        self.assertIsNone(me)
        self.assertIn("no fighter moved", why)

    def test_title_overlay_sprites_at_y_96_are_not_fighters(self):
        before = [{"id": 1, "type": 155, "x": 1889.0, "y": 96.0},
                  {"id": 2, "type": 244, "x": 1922.0, "y": 96.0}]
        after = [{"id": 1, "type": 155, "x": 1990.0, "y": 96.0},
                 {"id": 2, "type": 244, "x": 2020.0, "y": 96.0}]
        me, them, why = TW.round_pick(before, after)
        self.assertIsNone(me)

    def test_opponent_far_away_is_not_a_round(self):
        after = self._logged_after()
        for r in after:
            if r["id"] == 103568:
                r["x"] = 4000.0
        me, them, why = TW.round_pick(self.LOGGED_BEFORE, after)
        self.assertIsNone(me)
        self.assertIn("within", why)


class ProbeWatchOrder(unittest.TestCase):
    """Slot 4 must be OUR fighter's x and slot 5 the opponent's, whoever holds which type word."""

    MY = {"id": 104113, "type": 244, "addr": 0x18E9000}
    THEM = {"id": 103932, "type": 155, "addr": 0x190D600}

    def test_our_x_comes_first(self):
        a = TW._probe_watch_addrs(self.MY, self.THEM)
        self.assertEqual(len(a), 6)
        self.assertEqual(a[0], self.MY["addr"] + 0xB4)
        self.assertEqual(a[2], self.THEM["addr"] + 0xB4)
        self.assertEqual(a[4], self.MY["addr"] + 0xEC, "slot 4 is our x")
        self.assertEqual(a[5], self.THEM["addr"] + 0xEC, "slot 5 is the opponent's x")

    def test_our_anim_comes_first(self):
        a = TW._probe_watch_addrs(self.THEM, self.MY)      # roles swapped, order must follow the roles
        self.assertEqual(a[1], self.THEM["addr"] + 0xBC)
        self.assertEqual(a[3], self.MY["addr"] + 0xBC)
        self.assertEqual(a[4], self.THEM["addr"] + 0xEC)


class ControlGate(unittest.TestCase):
    """A fighter held against a wall moves 0 px and is still drivable (run 869386 row g0i0r1)."""

    def test_it_never_presses_in_a_menu(self):
        """D/A in a menu are sliders and language (rule 2): a non-arena room gets no press, ever."""
        pressed = []
        orig = (TW.read_room_now, TW.read_state)
        TW.read_room_now = lambda iid=0: 2          # rMainMenu
        try:
            import nidlinux
            old_key = nidlinux.key
            nidlinux.key = lambda *a, **k: pressed.append(a)
            try:
                mv, key = TW.control_gate(0)
            finally:
                nidlinux.key = old_key
        finally:
            TW.read_room_now, TW.read_state = orig
        self.assertIsNone(mv)
        self.assertIsNone(key)
        self.assertEqual(pressed, [], "control_gate must not press a key outside an arena")

    def test_a_blocked_fighter_answers_the_open_direction(self):
        """x=1889 (right wall) -> it presses 'a' and reports the movement it measured."""
        pressed = []
        states = [{"me_x": 1889.0, "me_y": 192.0}, {"me_x": 1872.0, "me_y": 192.0}]
        orig = (TW.read_room_now, TW.read_state)
        TW.read_room_now = lambda iid=0: 29
        TW.read_state = lambda iid=0: states.pop(0) if states else None
        try:
            import nidlinux
            old_key = nidlinux.key
            nidlinux.key = lambda iid, k, hold=0.0: pressed.append((k, hold))
            orig_sleep, TW.time.sleep = TW.time.sleep, lambda s: None
            try:
                mv, key = TW.control_gate(0)
            finally:
                nidlinux.key = old_key
                TW.time.sleep = orig_sleep
        finally:
            TW.read_room_now, TW.read_state = orig
        self.assertEqual(key, "a", "at x=1889 the open direction is left")
        self.assertAlmostEqual(mv, 17.0, places=3)
        self.assertEqual(pressed, [("a", 0.30)])


class MovingIds(unittest.TestCase):
    """The live round of 2026-12-03T08:5xZ: our fighter steps, the parked 155 drifts ~5 px/s."""

    def test_a_drifting_sprite_is_not_moving(self):
        prev = {102750: (1340.0, 1000.0)}
        recs = [{"id": 102750, "type": 155, "x": 1345.0, "y": 160.0}]
        self.assertEqual(TW.moving_ids(prev, recs, 1001.0), set())

    def test_a_stepping_fighter_is_moving(self):
        prev = {102639: (1075.0, 1000.0)}
        recs = [{"id": 102639, "type": 244, "x": 1090.0, "y": 192.0}]
        self.assertEqual(TW.moving_ids(prev, recs, 1001.0), {102639})

    def test_one_pixel_jitter_is_not_moving(self):
        prev = {7: (100.0, 1000.0)}
        recs = [{"id": 7, "type": 244, "x": 101.0, "y": 192.0}]
        self.assertEqual(TW.moving_ids(prev, recs, 1001.0), set())

    def test_first_read_marks_nothing(self):
        recs = [{"id": 7, "type": 244, "x": 100.0, "y": 192.0}]
        self.assertEqual(TW.moving_ids({}, recs, 1000.0), set())


class IdentConsistent(unittest.TestCase):
    """The identity rule: screen agreement, or a camera-locked sprite (2026-12-03T10:1xZ)."""

    def test_camera_locked_sprite_is_consistent(self):
        """Measured row: record +14.0 px, drawn yellow 0.0, predicted 6.9."""
        self.assertTrue(TW.ident_consistent(14.0, 0.0, 6.9, max_move=25.0))

    def test_screen_agreement_is_consistent(self):
        self.assertTrue(TW.ident_consistent(18.0, 8.9, 8.9, max_move=25.0))

    def test_sign_mismatch_is_not_consistent(self):
        self.assertFalse(TW.ident_consistent(18.0, -8.9, 8.9, max_move=25.0))

    def test_camera_clamped_sprite_moves_the_whole_step(self):
        """Measured 2026-12-04T17:4xZ: key_d_delta=18.0, drawn yellow 18.0, predicted 8.9.

        The sprite's screen move is a bracket [0, |kd|]: 0 when the camera fully follows, the whole
        step when it is clamped. The old single-scale test (0.494*kd +/-3) called this inconsistent
        and kept every row at invalid:actor-attribution.
        """
        self.assertTrue(TW.ident_consistent(18.0, 18.0, 8.9, max_move=25.0))

    def test_sprite_move_larger_than_the_record_is_not_consistent(self):
        """A screen scroll moves the sprite more than the record's own step."""
        self.assertFalse(TW.ident_consistent(18.0, 26.0, 8.9, max_move=25.0))

    def test_a_record_that_did_not_move_is_not_consistent(self):
        self.assertFalse(TW.ident_consistent(1.0, 0.0, 0.5, max_move=25.0))
        self.assertFalse(TW.ident_consistent(None, 0.0, None))

    def test_a_screen_scroll_is_not_a_fighter(self):
        self.assertFalse(TW.ident_consistent(300.0, 148.0, 148.2, max_move=25.0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
