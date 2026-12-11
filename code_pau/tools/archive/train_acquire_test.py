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




class _FakeIdentity:
    """Stands in for `tools.identity.players`: the walk the engine would return for this process."""

    def __init__(self, players=None, why="type 0x16e9a00 (seed 0x18f2200)"):
        self.players = list(players or [])
        self.why = why
        self.calls = []

    def __call__(self, gp, seeds, max_seeds=6):
        self.calls.append((gp, list(seeds)))
        return list(self.players), self.why


class PairFromIdentity(unittest.TestCase):
    """STEP 3 (2026-12-06): the pair comes from `nidstate.instances_of_type` / `instance_chain`, read
    through `tools.identity`, and the census no longer decides it.

    What is gone with the census picker: the type word as a discriminator, the fighting height, the
    nearest cross-type pair, and the fallback `measured_type or 155`. What stays: OUR side is named by
    the press test (`measured_id`, else a `measured_type` that matches exactly one of the two), and
    when nothing names it the pair is refused outright rather than guessed at.

    The census measured 2026-12-03T04:1xZ is kept below as the *census*: pressing `d` moved 106118
    (244, y=192, +68 px) while the arrows moved 106229 (155, y=160). The walk's answer no longer
    depends on any of those coordinates.
    """

    CENSUS = [{"id": 106118, "type": 244, "x": 1239.0, "y": 192.0, "addr": 0x18f2200},
              {"id": 106121, "type": 155, "x": 1025.0, "y": 192.0, "addr": 0x18f2400},
              {"id": 106229, "type": 155, "x": 1323.0, "y": 160.0, "addr": 0x18f2600},
              {"id": 105937, "type": 155, "x": 1097.0, "y": 136.0, "addr": 0x18f2800}]
    WALK = [{"rec": 0x18f2200, "id": 106118, "x": 1239.0, "y": 192.0},
            {"rec": 0x18f2400, "id": 106121, "x": 1025.0, "y": 192.0}]

    def setUp(self):
        self._real = TW._ident.players
        self.fake = _FakeIdentity(self.WALK)
        TW._ident.players = self.fake

    def tearDown(self):
        TW._ident.players = self._real

    def test_the_measured_id_names_our_side(self):
        me, them = TW._pair_from_identity(4242, self.CENSUS, measured_id=106118, measured_type=244)
        self.assertEqual((me["id"], them["id"]), (106118, 106121))
        self.assertIn("engine instance list", TW._PICK_WHY)
        self.assertIn("me=id 106118", TW._PICK_WHY)

    def test_the_walk_decides_even_when_the_census_geometry_disagrees(self):
        """A nearer record OUTSIDE the walk (a sprite 30 px away, the opponent 294 px) cannot become
        `them`: the walk holds the two players. This is the 2026-12-05T09:4xZ defect (a pair holding
        one type word, so the probe refused to start) and the 07:2xZ one (the y=96 HUD pair 33 px
        apart) in one case - the coordinates are not consulted any more."""
        census = list(self.CENSUS) + [{"id": 999001, "type": 155, "x": 1210.0, "y": 136.0,
                                       "addr": 0x18f2a00}]
        me, them = TW._pair_from_identity(4242, census, measured_id=106118, measured_type=244)
        self.assertEqual((me["id"], them["id"]), (106118, 106121))

    def test_two_players_of_ONE_type_word_are_the_pair(self):
        """The live log today prints `me=obj155 ... them=obj155`: both fighters share a type word. The
        old picker's cross-type demand turned that into `probe not started (pair is not one 155 and one
        244)`; the walk has the two players either way."""
        census = [{"id": 7, "type": 155, "x": 100.0, "y": 192.0, "addr": 0x18f2200},
                  {"id": 8, "type": 155, "x": 900.0, "y": 160.0, "addr": 0x18f2400}]
        self.fake.players = [{"rec": 0x18f2200, "id": 7, "x": 100.0, "y": 192.0},
                             {"rec": 0x18f2400, "id": 8, "x": 900.0, "y": 160.0}]
        me, them = TW._pair_from_identity(4242, census, measured_id=7, measured_type=155)
        self.assertEqual((me["id"], them["id"]), (7, 8))
        self.assertEqual({me["type"], them["type"]}, {155})

    def test_the_measured_type_orientates_when_the_measured_id_is_gone(self):
        """A new round reallocates the records: the press test's id is gone but its type word still
        matches exactly one of the two."""
        me, them = TW._pair_from_identity(4242, self.CENSUS, measured_id=999999, measured_type=244)
        self.assertEqual(me["id"], 106118)
        self.assertEqual(them["id"], 106121)

    def test_nothing_naming_our_side_is_refused_NOT_guessed(self):
        """Both records are 244 and the measured id is gone: the old code fell through to
        `measured_type or 155` and wrote the opponent's travel into `me_*` (see `ident_measure`). Now
        it refuses, loudly, and returns BOTH None (the 2026-12-05T22:1xZ lesson: a patch that dropped
        the return turned every refusal into an acceptance)."""
        census = [{"id": 7, "type": 244, "x": 100.0, "y": 192.0, "addr": 0x18f2200},
                  {"id": 8, "type": 244, "x": 900.0, "y": 160.0, "addr": 0x18f2400}]
        self.fake.players = [{"rec": 0x18f2200, "id": 7, "x": 100.0, "y": 192.0},
                             {"rec": 0x18f2400, "id": 8, "x": 900.0, "y": 160.0}]
        me, them = TW._pair_from_identity(4242, census, measured_id=999999, measured_type=244)
        self.assertIsNone(me, "a refusal must return None for me")
        self.assertIsNone(them, "a refusal must return None for them")
        self.assertIn("not guessed", TW._PICK_WHY)

    def test_one_instance_is_refused(self):
        self.fake.players = self.WALK[:1]
        me, them = TW._pair_from_identity(4242, self.CENSUS, measured_id=106118, measured_type=244)
        self.assertIsNone(me)
        self.assertIsNone(them)

    def test_three_instances_is_refused(self):
        self.fake.players = self.WALK + [{"rec": 0x18f2600, "id": 106229, "x": 1323.0, "y": 160.0}]
        me, them = TW._pair_from_identity(4242, self.CENSUS, measured_id=106118, measured_type=244)
        self.assertIsNone(me)
        self.assertIsNone(them)

    def test_the_measured_record_is_the_first_seed(self):
        """`type_of_record` costs a full memory dump, so the seed order matters: the record the press
        test measured is tried first, then the rest of the census."""
        TW._pair_from_identity(4242, self.CENSUS, measured_id=106229, measured_type=155)
        self.assertEqual(self.fake.calls[0][1][0], 0x18f2600)
        self.assertNotIn(0x18f2600, self.fake.calls[0][1][1:])

    def test_no_game_pid_is_refused(self):
        me, them = TW._pair_from_identity(None, self.CENSUS, measured_id=106118, measured_type=244)
        self.assertIsNone(me)
        self.assertIn("no game pid", TW._PICK_WHY)
        self.assertEqual(self.fake.calls, [], "the walk is not attempted without a process")

    def test_an_empty_census_is_refused(self):
        me, them = TW._pair_from_identity(4242, [], measured_id=None, measured_type=None)
        self.assertIsNone(me)
        self.assertIn("census is empty", TW._PICK_WHY)

    def test_the_row_records_which_pair_was_drawn(self):
        """The pairing must stay auditable in the record, not only in the log: the row carries
        `pair_why` beside `me_id`/`them_id`."""
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "train_win.py")).read()
        self.assertIn('"pair_why": _PICK_WHY,', src)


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
