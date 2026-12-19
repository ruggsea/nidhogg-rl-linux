"""Offline unit tests for code_pau/league/reset.py (5 starting states, guards, 5/5 planted faults)."""
import io, contextlib, json, glob
import os
import unittest
from unittest import mock
import numpy as np

from league import reset
from league.testkit import assert_line_cap


def _make_frame(kind, pause_y=92, yellow_x=90, orange_x=230, bar_y=87):
    fr = np.full((200, 320, 3), 90, dtype=np.uint8)
    if kind == "arena":
        pass
    elif kind == "pause_box":
        fr[55:145, 70:250, :] = 8
        if pause_y is not None:
            fr[pause_y - 4:pause_y + 4, 80:240, :] = 140
    elif kind == "menu_box":
        fr[75:145, 70:250, :] = 10
        if bar_y is not None:
            fr[bar_y - 4:bar_y + 4, 80:240, :] = 140
    elif kind == "stats":
        fr[50:120, 65:255, :] = [245, 240, 20]
    elif kind == "ready":
        fr[:, :, :] = 40
        fr[10:115, 152:168, :] = 190      # central light-grey wall
        fr[70:110, yellow_x - 6:yellow_x + 6, :] = [250, 250, 20]
        fr[70:110, orange_x - 6:orange_x + 6, :] = [250, 155, 60]
    elif kind == "stage_select":
        fr[:, :, :] = 70
    return fr


class MockResetEnv:
    """Deterministic state-machine mock for all 5 S1 starting states."""

    def __init__(self, start_state, flip_spawn=False, start_stale_log=True, col_of=None, menu_bar_y=115, freeze_menu=False):
        self.t = 100.0
        self.keys = []
        self.flip_spawn = flip_spawn
        self.col_of = col_of or {1: "yellow", 2: "orange"}
        self.pause_y = 92
        self.pause_stage = 0
        self.menu_bar_y = menu_bar_y
        self.freeze_menu = freeze_menu
        self.entered_training = False
        self.yellow_x = 120
        self.orange_x = 200
        self._pending_log = []
        self.monotone = True

        if start_state == "match_stats":
            self.room, self.screen, self._log_room = 20, "stats", "rMatchStats"
        elif start_state == "castle_center":
            self.room, self.screen = 29, "arena"
            self._log_room = "rCastleCenter" if start_stale_log else "rLevelSelect"
        elif start_state == "off_center":
            self.room, self.screen, self._log_room = 30, "arena", "rCastleRightA"
        elif start_state == "pause_menu":
            self.room, self.screen, self._log_room = 29, "pause_box", "rCastleCenter"
        elif start_state == "main_menu":
            self.room, self.screen, self._log_room = 2, "menu_box", None
        elif start_state == "multi_menu":
            self.room, self.screen, self._log_room = 3, "menu_box", None
        elif start_state == "lobby":
            self.room, self.screen, self._log_room = 4, "ready", "rOnlineLobby"
        elif start_state == "level_select":
            self.room, self.screen, self._log_room = 17, "stage_select", "rLevelSelect"
        else:
            raise ValueError(start_state)

    def now(self): return self.t
    def sleep(self, sec): self.t += sec
    def read_room(self): return self.room
    def last_log_room(self): return self._log_room
    def log_monotone(self): return self.monotone

    def poll_log(self):
        out = list(self._pending_log)
        self._pending_log.clear()
        return out

    def _emit_log(self, name):
        self._log_room = name
        self._pending_log.append({"room": name, "t": int(self.t), "wall_t": self.t})

    def read_frame(self):
        return _make_frame(self.screen, pause_y=self.pause_y, yellow_x=self.yellow_x,
                           orange_x=self.orange_x, bar_y=self.menu_bar_y)

    def press_key(self, keysym, hold_s=0.12):
        self.keys.append(keysym)
        self.t += hold_s
        if self.screen == "arena" and keysym == "Escape":
            self.screen, self.pause_y, self.pause_stage = "pause_box", 92, 0
        elif self.screen == "pause_box":
            if keysym == "Down" and self.pause_y is not None:
                self.pause_y = min(132, self.pause_y + 22)
            elif keysym == "Up" and self.pause_y is not None:
                self.pause_y = max(92, self.pause_y - 22)
            elif keysym == "Return":
                if self.pause_stage == 0:
                    self.pause_stage = 1
                else:
                    self.room, self.screen = 20, "stats"
                    self._emit_log("rMatchStats")
        elif self.room in (2, 3):
            if keysym == "Up" and not self.freeze_menu and self.menu_bar_y is not None:
                self.menu_bar_y = 87
            elif keysym == "Down" and not self.freeze_menu and self.menu_bar_y is not None:
                self.menu_bar_y = 115
            elif keysym == "Return":
                if self.menu_bar_y is None or self.menu_bar_y > 99:
                    self.entered_training = True
                    self.room, self.screen = 21, "stage_select"
                elif self.room == 2:
                    self.room, self.menu_bar_y = 3, 115
                else:
                    self.room, self.screen = 4, "ready"
                    self._emit_log("rOnlineLobby")
        elif self.room == 20 and keysym == "Return":
            self.room, self.screen = 4, "ready"
            self._emit_log("rOnlineLobby")
        elif self.room == 4:
            step = int(round(hold_s * 120))
            if keysym in ("d", "a"):
                delta = step if keysym == "d" else -step
                if self.col_of[1] == "yellow": self.yellow_x += delta
                else: self.orange_x += delta
            elif keysym in ("Right", "Left"):
                delta = step if keysym == "Right" else -step
                if self.col_of[2] == "orange": self.orange_x += delta
                else: self.yellow_x += delta
            if abs(self.yellow_x - 53) <= 12 and abs(self.orange_x - 266) <= 12:
                self.room, self.screen = 17, "stage_select"
                self._emit_log("rLevelSelect")
        elif self.room == 17 and keysym == "Return":
            self.room, self.screen = 29, "arena"
            self._emit_log("rCastleCenter")

    def read_fighters(self, expected_type_of=None):
        x1, x2 = (1023.0, 897.0) if self.flip_spawn else (897.0, 1023.0)
        t_map = expected_type_of or {1: 155, 2: 244}
        return {
            1: {"ok": True, "alive": True, "rec": {"x": x1, "y": 192.0, "type": t_map[1], "facing": 1.0, "id": 100001}},
            2: {"ok": True, "alive": True, "rec": {"x": x2, "y": 192.0, "type": t_map[2], "facing": -1.0, "id": 100002}},
        }


class ResetTest(unittest.TestCase):
    def test_line_cap(self):
        assert_line_cap(self, reset)

    def test_five_starting_states_and_escape_once_rule(self):
        type_of = {1: 155, 2: 244}
        cases = [
            ("match_stats", False, 0),
            ("castle_center", False, 1),
            ("off_center", True, 1),
            ("pause_menu", False, 0),
            ("lobby", True, 0),
            ("level_select", False, 0),
        ]
        for state, flip, max_esc in cases:
            env = MockResetEnv(state, flip_spawn=flip)
            sess = reset.ResetSession(env, expected_type_of=type_of)
            res = sess.reset_round(timeout_s=20.0)
            self.assertTrue(res["ok"], state)
            self.assertEqual(env.keys.count("Escape"), max_esc, f"state={state} keys={env.keys}")
            self.assertEqual(res["dir_of"], {1: -1, 2: 1} if flip else {1: 1, 2: -1})
            self.assertEqual(res["end_room_of"], {1: 26, 2: 32} if flip else {1: 32, 2: 26})

    def test_stale_rCastleCenter_log_before_reset_start_is_not_post_reset_evidence(self):
        class LiveStampEnv(MockResetEnv):
            def poll_log(self):
                out = [{**r, "wall_t": self.t} for r in self._pending_log]
                self._pending_log.clear()
                if out: self._log_room = out[-1]["room"]
                return out
        env = LiveStampEnv("castle_center")
        env._pending_log = [{"room": "rCastleCenter", "t": 90, "wall_t": 90.0}]
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        res = sess.reset_round(timeout_s=15.0)
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(env.keys.count("Escape"), 1)
        f = {
            1: {"alive": True, "rec": {"x": 897.0, "y": 192.0, "type": 155, "id": 100001}},
            2: {"alive": True, "rec": {"x": 1023.0, "y": 192.0, "type": 244, "id": 100002}},
        }
        ok, reasons, _ = reset.verify_reset(100.0, [{"room": "rCastleCenter", "wall_t": 99.9, "t": 90}], 29, f, {1: 155, 2: 244})
        self.assertFalse(ok)
        self.assertIn("missing_post_reset_rCastleCenter_log", reasons)

    def test_five_of_five_planted_faults_rejected(self):
        type_of = {1: 155, 2: 244}
        for state in ("match_stats", "castle_center", "off_center", "pause_menu", "lobby"):
            env = MockResetEnv(state)
            sess = reset.ResetSession(env, expected_type_of=type_of)
            with self.assertRaises(reset.ResetViolation, msg=state):
                sess.reset_round(timeout_s=8.0, fault="wrong_menu_key")

        for fault in ("stale_log_line", "missing_presence", "bad_spawn_x", "changed_type_ids"):
            env = MockResetEnv("level_select")
            sess = reset.ResetSession(env, expected_type_of=type_of)
            with self.assertRaises(reset.ResetError, msg=fault):
                sess.reset_round(timeout_s=3.0, fault=fault)

    def test_two_consecutive_failures_trigger_fail_stop(self):
        env = MockResetEnv("level_select")
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        with self.assertRaises(reset.ResetError):
            sess.reset_round(timeout_s=2.0, fault="bad_spawn_x")
        self.assertEqual(sess.consecutive_failures, 1)
        with self.assertRaises(reset.ResetFailStop):
            sess.reset_round(timeout_s=2.0, fault="bad_spawn_x")
        self.assertEqual(sess.consecutive_failures, 2)

    def test_arena_false_box_frame_does_not_block_reset(self):
        env = MockResetEnv("castle_center")
        false = np.full((200, 320, 3), 200, dtype=np.uint8)
        false[20:70, 50:270, :] = 0
        self.assertIsNotNone(reset.menu_box(false))
        self.assertFalse(reset.pause_menu_open(false))
        orig = env.read_frame
        env.read_frame = lambda: false if env.screen == "arena" else orig()
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        res = sess.reset_round(timeout_s=20.0)
        self.assertTrue(res["ok"])
        self.assertEqual(env.keys.count("Escape"), 1)

    def test_pause_highlight_none_never_presses_return(self):
        env = MockResetEnv("pause_menu")
        env.pause_y = None
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        with self.assertRaises(reset.ResetError):
            sess.reset_round(timeout_s=1.0)
        self.assertNotIn("Return", env.keys)

    def test_swapped_col_of_and_required_expected_type_of(self):
        with self.assertRaises(ValueError):
            reset.ResetSession(MockResetEnv("lobby"), expected_type_of=None)
        with self.assertRaises(ValueError):
            reset.LiveResetEnv.read_fighters(object(), None)
        swapped = {1: "orange", 2: "yellow"}
        env = MockResetEnv("lobby", col_of=swapped)
        sess = reset.ResetSession(env, expected_type_of={1: 244, 2: 155}, col_of=swapped)
        res = sess.reset_round(timeout_s=15.0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["type_of"], {1: 244, 2: 155})

    def test_read_fighters_local_near_and_fallback(self):
        a = {"addr": 0x1000, "id": 10, "type": 155, "x": 1023.0, "y": 192.0}
        b = {"addr": 0x2000, "id": 11, "type": 244, "x": 897.0, "y": 192.0}
        stale_b = {"addr": 0x2000, "id": 12, "type": 244, "x": 45.0, "y": 128.0}
        live_a = {"addr": 0x3000, "id": 20, "type": 155, "x": 1023.0, "y": 192.0}
        live_b = {"addr": 0x4000, "id": 21, "type": 244, "x": 897.0, "y": 192.0}
        class _FT:
            def __init__(self, pid, recs, alive_ids=None): self.recs, self.alive_ids, self.p = recs, alive_ids, {}
            def pin(self, sl, addr, rid, typ):
                self.p[sl] = next((r for r in self.recs if r["addr"] == addr), {"addr": addr, "id": rid, "type": typ, "x": 0.0, "y": 0.0})
            def read(self): return {sl: {"rec": r, "alive": self.alive_ids is None or r["id"] in self.alive_ids} for sl, r in self.p.items()}
        fake = reset.LiveResetEnv.__new__(reset.LiveResetEnv)
        fake.pid, fake.fs, fake._near_addr, fake.col_of = 1, None, 0x1000, {1: "yellow", 2: "orange"}
        with mock.patch("tools.identity.find_type_near", side_effect=lambda pid, near, t: [a if t == 155 else b]), mock.patch("tools.identity.census", side_effect=AssertionError("census")), mock.patch.object(reset.fsm, "Fighters", lambda pid: _FT(pid, [a, b])):
            self.assertEqual(set(fake.read_fighters({1: 155, 2: 244})), {1, 2})
            self.assertEqual(fake._last_recs_n, 2)
        with mock.patch("tools.identity.find_type_near", return_value=[a]), mock.patch("tools.identity.census", return_value=[a, b]) as cen, mock.patch.object(reset.fsm, "Fighters", lambda pid: _FT(pid, [a, b])):
            self.assertEqual(set(fake.read_fighters({1: 155, 2: 244})), {1, 2})
            self.assertEqual(cen.call_count, 1)
        # near scan returns both types but the cached one is a dead/stale record far from the live pair: fall back to census
        fake._near_addr = 0x1000
        with mock.patch("tools.identity.find_type_near", side_effect=lambda pid, near, t: [a if t == 155 else stale_b]), mock.patch("tools.identity.census", return_value=[live_a, live_b, stale_b]) as cen, mock.patch.object(reset.fsm, "Fighters", lambda pid: _FT(pid, [a, stale_b, live_a, live_b], alive_ids={20, 21})):
            out = fake.read_fighters({1: 155, 2: 244})
            self.assertEqual(out[2]["rec"]["id"], 21)
            self.assertTrue(out[1]["alive"] and out[2]["alive"])
            self.assertEqual(cen.call_count, 1)
            self.assertEqual(fake._last_recs_n, 3)
        # S3 v3 failure: near scan returns live type155 + stale type244 that is momentarily still
        # alive (dw1=LIVE_DW1) but at end-room coords x50/y128 (or wrong y); near pair fails spawn
        # geometry -> census picks the live pair.
        for xy in ({"x": 50.0, "y": 128.0}, {"x": 897.0, "y": 128.0}):
            stale_alive = {"addr": 0x2000, "id": 12, "type": 244, **xy}
            with mock.patch("tools.identity.find_type_near", side_effect=lambda pid, near, t: [live_a if t == 155 else stale_alive]), mock.patch("tools.identity.census", return_value=[live_a, live_b, stale_alive]) as cen, mock.patch.object(reset.fsm, "Fighters", lambda pid: _FT(pid, [live_a, live_b, stale_alive])):
                out = fake.read_fighters({1: 155, 2: 244})
                self.assertEqual(out[1]["rec"]["id"], 20)
                self.assertEqual(out[2]["rec"]["id"], 21)
                self.assertEqual(cen.call_count, 1)
                self.assertEqual(fake._last_recs_n, 3)

    def test_main_and_multi_menu_local_versus_vs_training(self):
        type_of = {1: 155, 2: 244}
        for start in ("main_menu", "multi_menu"):
            env = MockResetEnv(start, menu_bar_y=115)
            sess = reset.ResetSession(env, expected_type_of=type_of)
            res = sess.reset_round(timeout_s=20.0)
            self.assertTrue(res["ok"], start)
            self.assertFalse(env.entered_training, start)
            self.assertEqual(env.keys.count("Escape"), 0)

        # Stuck on TRAINING / bar=None must never press Return in rMainMenu/rMultiMenu.
        for bar_y in (115, None):
            env = MockResetEnv("main_menu", menu_bar_y=bar_y, freeze_menu=True)
            sess = reset.ResetSession(env, expected_type_of=type_of)
            with self.assertRaises(reset.ResetError):
                sess.reset_round(timeout_s=1.0)
            self.assertNotIn("Return", env.keys)
            self.assertFalse(env.entered_training)

    def test_recs_in_bindings_and_waits_for_log_flush_before_return(self):
        env = MockResetEnv("match_stats")
        env._log_room = "rCastleCenter"  # simulate online.log flush lagging behind ROOM_OFF=20
        orig_poll = env.poll_log
        polls = [0]

        def delayed_poll():
            polls[0] += 1
            if polls[0] == 3:
                env._emit_log("rMatchStats")
            return orig_poll()

        env.poll_log = delayed_poll
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        res = sess.reset_round(timeout_s=15.0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["recs"], {1: {"addr": 0, "id": 100001, "type": 155},
                                       2: {"addr": 0, "id": 100002, "type": 244}})

    def test_dark_castle_pause_menu_confirm_dialog_and_winner_banner(self):
        # Dark maroon rCastleCenter background ([34, 3, 3]) + pure black centered pause box [0, 0, 0]
        fr_pause = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_pause[55:144, 80:240, :] = 0
        fr_pause[62:76:3, 130:190:2, :] = 255
        fr_pause[90:97, 85:235, :] = 30
        box = reset.menu_box(fr_pause)
        self.assertIsNotNone(box)
        self.assertEqual(box[:2], (55, 143))
        self.assertAlmostEqual(reset.pause_highlight_y(fr_pause), 93.0, places=1)
        self.assertFalse(reset.forfeit_confirm_open(fr_pause))
        self.assertTrue(reset.pause_menu_open(fr_pause))

        # Semi-transparent reddish bricks [35, 8, 8] at y=109..120 must NOT fake FORFEIT highlight
        fr_brick = fr_pause.copy()
        fr_brick[109:120, 85:112, :] = [35, 8, 8]
        self.assertAlmostEqual(reset.pause_highlight_y(fr_brick), 93.0, places=1)

        # Confirm dialog ('YELLOW FORFEITS? [Esc] NO / [Enter] YES') has no highlight bar, has YES text
        fr_confirm = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_confirm[50:149, 98:221, :] = 0
        fr_confirm[125:138, 170:215, :] = 255
        self.assertIsNotNone(reset.menu_box(fr_confirm))
        self.assertTrue(reset.forfeit_confirm_open(fr_confirm))
        self.assertTrue(reset.pause_menu_open(fr_confirm))
        # Live rCastleRightA confirm: dark box 50..126, YES strip below it (bot=126)
        fr_cshort = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_cshort[50:127, 98:221, :] = 0
        fr_cshort[120:128, 170:215, :] = 45  # dim live YES text (bright frames are 255)
        self.assertIsNotNone(reset.menu_box(fr_cshort))
        self.assertTrue(reset.forfeit_confirm_open(fr_cshort))
        self.assertTrue(reset.pause_menu_open(fr_cshort))
        # Dark band with bright sides: menu_box fires, but no highlight/confirm -> not a pause menu
        fr_false = np.full((200, 320, 3), 200, dtype=np.uint8)
        fr_false[20:70, 50:270, :] = 0
        self.assertIsNotNone(reset.menu_box(fr_false))
        self.assertFalse(reset.pause_menu_open(fr_false))
        # S2 live false positives: grey transition wipe (highlight-like grey, no menu box)
        fr_wipe = np.full((200, 320, 3), 150, dtype=np.uint8)
        fr_wipe[85:142, 85:112, :] = 100
        fr_wipe[85:142, 205:235, :] = 100
        self.assertIsNone(reset.menu_box(fr_wipe))
        self.assertIsNotNone(reset.pause_highlight_y(fr_wipe))
        self.assertFalse(reset.pause_menu_open(fr_wipe))
        # S2 live false positive: dark arena band + bright YES-like patch (menu_box 73..136, not a 75+ row dialog)
        fr_arena = np.full((200, 320, 3), 200, dtype=np.uint8)
        fr_arena[73:137, 50:270, :] = 0
        fr_arena[125:138, 170:215, :] = 255
        self.assertIsNotNone(reset.menu_box(fr_arena))
        self.assertFalse(reset.forfeit_confirm_open(fr_arena))
        self.assertFalse(reset.pause_menu_open(fr_arena))
        # Live pause menu in dark rCastleRightA: highlighted last row (QUIT) is a grey band
        # below the dark box, so menu_box sees 55..126 with highlight at ~135 (still pause).
        fr_dark_pause = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_dark_pause[55:119, 80:240, :] = 8
        fr_dark_pause[89:98, 82:238, :] = 10
        fr_dark_pause[128:145, 80:224, :] = 45  # permanent QUIT footer strip, not the highlight
        self.assertIsNotNone(reset.menu_box(fr_dark_pause))
        self.assertTrue(reset.pause_menu_open(fr_dark_pause))
        self.assertAlmostEqual(reset.pause_highlight_y(fr_dark_pause), 93.5, delta=2.0)

        # Winner banner on black background must NOT false-trigger menu_box or duplicate Escape
        fr_winner = np.zeros((200, 320, 3), dtype=np.uint8)
        fr_winner[55:110, 90:230, :] = [245, 160, 40]
        self.assertIsNone(reset.menu_box(fr_winner))
        self.assertFalse(reset.forfeit_confirm_open(fr_winner))
        self.assertFalse(reset.pause_menu_open(fr_winner))

        # Unpaused arena with brick wall on left (10..70) and dark background across 102..310 must NOT trigger menu_box
        fr_pillar = np.zeros((200, 320, 3), dtype=np.uint8)
        fr_pillar[:, :90, :] = [200, 200, 200]
        fr_pillar[140:, :, :] = [200, 200, 200]
        self.assertIsNone(reset.menu_box(fr_pillar))
        fr_hall = np.full((200, 320, 3), 200, dtype=np.uint8)
        fr_hall[73:137, 105:, :] = 0
        self.assertIsNone(reset.menu_box(fr_hall))

    def _title_frame(self):
        fr = np.zeros((200, 320, 3), dtype=np.uint8)
        fr[10:50, 60:260, :] = 220
        fr[150:200, :, :] = 100
        return fr

    def test_title_attract_detector_positive_and_negative_controls(self):
        fr_title = self._title_frame()
        self.assertTrue(reset.title_attract_screen(fr_title))
        self.assertIsNone(reset.menu_box(fr_title))
        self.assertIsNone(reset.wall_x(fr_title))
        arena = np.full((200, 320, 3), 90, dtype=np.uint8)
        self.assertFalse(reset.title_attract_screen(arena))
        wipe = np.full((200, 320, 3), 150, dtype=np.uint8)
        wipe[110:145, :, :] = 140
        self.assertFalse(reset.title_attract_screen(wipe))
        fr_pause = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_pause[55:144, 80:240, :] = 0
        fr_pause[62:76:3, 130:190:2, :] = 255
        fr_pause[90:97, 85:235, :] = 30
        self.assertFalse(reset.title_attract_screen(fr_pause))
        fr_confirm = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_confirm[50:149, 98:221, :] = 0
        fr_confirm[125:138, 170:215, :] = 255
        self.assertFalse(reset.title_attract_screen(fr_confirm))

    def test_reset_round_recovers_from_title_attract_screen_with_fake_log(self):
        class _TitleEnv:
            pid = 4242
            def __init__(self):
                self.t, self.room, self.title, self.keys, self.polls, self.log_t = 100.0, 29, True, [], 0, 100.0
            def now(self): return self.t
            def sleep(self, sec): self.t += sec
            def read_room(self): return self.room
            def read_frame(self): return test_title_frame if self.title else np.full((200, 320, 3), 90, dtype=np.uint8)
            def poll_log(self):
                self.polls += 1
                if self.polls == 1: return []
                if self.title: return [{"room": "rCastleCenter", "wall_t": self.log_t}] if self.polls == 2 else []
                return [{"room": "rCastleCenter", "wall_t": self.t}] if self.t > 100.0 else []
            def last_log_room(self): return "rCastleCenter"
            def log_monotone(self): return True
            def read_fighters(self, expected_type_of):
                if self.title: return {}
                return {1: {"alive": True, "rec": {"x": 897.0, "y": 192.0, "type": 155, "id": 100001}},
                        2: {"alive": True, "rec": {"x": 1023.0, "y": 192.0, "type": 244, "id": 100002}}}
            def press_key(self, keysym, hold_s=0.12):
                self.keys.append(keysym); self.t += hold_s
                if keysym == "Return" and self.title:
                    self.title = False; self.room = 29; self.log_t = self.t
        test_title_frame = self._title_frame()
        env = _TitleEnv()
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        res = sess.reset_round(timeout_s=8.0)
        self.assertTrue(res["ok"])
        self.assertEqual(env.keys, ["Return"])
        self.assertEqual(sess.title_recoveries, 1)
        self.assertTrue(os.path.exists("/tmp/nid_reset_title_4242_1.png"))

    def test_reset_round_title_recovery_is_bounded_and_negative_control_silent(self):
        class _StuckTitleEnv:
            pid = 4343
            def __init__(self):
                self.t, self.room, self.keys, self.pending, self.polls = 100.0, 29, [], [{"room": "rCastleCenter", "wall_t": 100.0}], 0
            def now(self): return self.t
            def sleep(self, sec): self.t += sec
            def read_room(self): return self.room
            def read_frame(self): return test_title_frame
            def poll_log(self):
                self.polls += 1
                out, self.pending = self.pending, []
                return out if self.polls == 1 else [{"room": "rCastleCenter", "wall_t": self.t}]
            def last_log_room(self): return "rCastleCenter"
            def log_monotone(self): return True
            def read_fighters(self, expected_type_of): return {}
            def press_key(self, keysym, hold_s=0.12):
                self.keys.append(keysym); self.t += hold_s
                if keysym == "Return":
                    self.pending.append({"room": "rCastleCenter", "wall_t": self.t})
        test_title_frame = self._title_frame()
        env = _StuckTitleEnv()
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        with self.assertRaises(reset.ResetError) as cm:
            sess.reset_round(timeout_s=12.0)
        self.assertIn("title recovery exhausted", str(cm.exception))
        self.assertEqual(env.keys, ["Return", "Return"])

        class _ArenaEmptyEnv(_StuckTitleEnv):
            def __init__(self):
                super().__init__(); self.frame = np.full((200, 320, 3), 90, dtype=np.uint8)
            def read_frame(self): return self.frame
        arena_env = _ArenaEmptyEnv()
        sess2 = reset.ResetSession(arena_env, expected_type_of={1: 155, 2: 244})
        with self.assertRaises(reset.ResetError):
            sess2.reset_round(timeout_s=0.3)
        self.assertEqual(arena_env.keys, [])

    def test_title_recovery_blocked_when_live_fighter_records_present(self):
        class _Env:
            pid, _last_recs_n = 4444, 2
            def __init__(self): self.t, self.room, self.keys, self.pending, self.polls = 100.0, 29, [], [{"room": "rCastleCenter", "wall_t": 100.0}], 0
            def now(self): return self.t
            def sleep(self, sec): self.t += sec
            def read_room(self): return self.room
            def read_frame(self): return np.zeros((200, 320, 3), dtype=np.uint8) + np.pad(np.full((60, 200, 3), 220, dtype=np.uint8), ((10, 130), (60, 60), (0, 0)))
            def poll_log(self):
                self.polls += 1; out, self.pending = self.pending, []
                return out if self.polls == 1 else [{"room": "rCastleCenter", "wall_t": self.t}]
            def last_log_room(self): return "rCastleCenter"
            def log_monotone(self): return True
            def read_fighters(self, expected_type_of): return {}
            def press_key(self, k, hold_s=0.12): self.keys.append(k); self.t += hold_s
        env = _Env()
        self.assertTrue(reset.title_attract_screen(env.read_frame()))
        with self.assertRaises(reset.ResetError):
            reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=6.0)
        self.assertEqual(env.keys, [])

    def test_confirm_and_pause_share_menu_geometry(self):
        fr = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr[50:120, 98:221, :] = 0
        fr[120:128, 170:215, :] = 45
        self.assertTrue(reset.forfeit_confirm_open(fr))
        self.assertTrue(reset.pause_menu_open(fr))

    def test_fighter_screen_x_median_ignores_stray_pixels_on_other_side(self):
        import numpy as np
        fr = np.zeros((200, 320, 3), dtype=np.uint8)
        fr[100:130, 298:312] = (255, 150, 60)
        fr[100:112, 68:74] = (255, 150, 60)
        self.assertTrue(abs(reset.fighter_screen_x(fr, "orange") - 304.5) <= 4.0)

    def test_nav_waits_for_highlight_row_change_before_next_key(self):
        class _StaleNavEnv(MockResetEnv):
            def __init__(self):
                super().__init__("pause_menu"); self.old_y, self.stale = None, 0
            def press_key(self, keysym, hold_s=0.12):
                if keysym == "Down" and self.pause_y == 92:
                    self.old_y = self.pause_y; super().press_key(keysym, hold_s); self.stale = 3
                else:
                    super().press_key(keysym, hold_s)
            def read_frame(self):
                if self.stale > 0:
                    self.stale -= 1
                    return _make_frame(self.screen, pause_y=self.old_y, yellow_x=self.yellow_x, orange_x=self.orange_x, bar_y=self.menu_bar_y)
                return super().read_frame()
        env = _StaleNavEnv()
        res = reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=15.0)
        self.assertTrue(res["ok"])
        self.assertEqual(env.keys.count("Down"), 1)
        self.assertEqual(env.keys.count("Up"), 0)

    def test_fail_fast_writes_debug_png_and_diagnostics(self):
        env = MockResetEnv("castle_center")
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
        out = io.StringIO(); t_start = env.t
        with contextlib.redirect_stdout(out):
            with self.assertRaises(reset.ResetError):
                sess.reset_round(timeout_s=30.0, fault="bad_spawn_x")
        self.assertLess(env.t - t_start, 20.0)
        line = [l for l in out.getvalue().splitlines() if l.startswith("RESET_FAIL ")][-1]
        info = json.loads(line[len("RESET_FAIL "):])
        self.assertIn("spawn_x_out_of_band", " ".join(info["reasons"]))
        self.assertTrue(os.path.exists(info["png"]))
        os.unlink(info["png"])

    def test_arena_go_arrow_floor_not_misread_as_pause_confirm(self):
        from PIL import Image
        import numpy as np
        fr = np.array(Image.open(os.path.join(os.path.dirname(__file__), "fixtures", "arena_go_arrow_no_pause.png")).convert("RGB"))
        self.assertFalse(reset.pause_menu_open(fr))
        self.assertFalse(reset.forfeit_confirm_open(fr))
        self.assertIsNone(reset.pause_highlight_y(fr))

    def test_real_pause_fixtures_single_highlight_runs(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        cases = {"state10.png": (93.5, True), "state11.png": (113.5, True), "q_esc_back.png": (93.5, True),
                 "q_down1.png": (103.5, True), "q_down2.png": (113.5, True), "q2_down1.png": (103.5, True),
                 "q2_down2.png": (113.5, True), "q2_down3.png": (123.5, True), "q2_down4.png": (133.5, True),
                 "q_submenu.png": (None, False), "pz_before.png": (106.0, False), "pz_after.png": (106.0, False)}
        for name, (ym, paused) in cases.items():
            fr = np.array(Image.open(os.path.join(base, name)).convert("RGB"))
            self.assertAlmostEqual(reset.pause_highlight_y(fr) or -1.0, ym if ym is not None else -1.0, places=1, msg=name)
            self.assertEqual(reset.pause_menu_open(fr), paused, name)
        for name in ("q2_down2.png", "state11.png"):
            fr = np.array(Image.open(os.path.join(base, name)).convert("RGB"))
            self.assertTrue(109.0 <= reset.pause_highlight_y(fr) <= 118.0)
        fr = np.array(Image.open(os.path.join(base, "q_submenu.png")).convert("RGB"))
        self.assertIsNone(reset.menu_box(fr))
        self.assertFalse(reset.forfeit_confirm_open(fr))

    def test_real_pause_in_dark_end_room_is_detected_and_reset_proceeds(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        fr0 = np.array(Image.open(os.path.join(base, "pause_castle_left_end.png")).convert("RGB"))
        fr1 = np.array(Image.open(os.path.join(base, "state11.png")).convert("RGB"))
        box = reset.menu_box(fr0)
        self.assertTrue(reset._menu_geo(box), box)
        self.assertTrue(reset.pause_menu_open(fr0))
        self.assertAlmostEqual(reset.pause_highlight_y(fr0), 93.5, places=1)
        self.assertFalse(reset.forfeit_confirm_open(fr0))
        confirm = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        confirm[50:149, 98:221, :] = 0
        confirm[125:138, 170:215, :] = 255

        class _Env(MockResetEnv):
            def __init__(self):
                super().__init__("off_center")
                self.room, self.screen, self._log_room = 26, "real_pause93", "rCastleLeftEnd"
            def read_frame(self):
                if self.screen == "real_pause93": return fr0
                if self.screen == "real_target": return fr1
                if self.screen == "real_confirm": return confirm
                return super().read_frame()
            def press_key(self, keysym, hold_s=0.12):
                if self.screen == "real_pause93" and keysym == "Down":
                    self.keys.append(keysym); self.t += hold_s; self.screen = "real_target"; return
                if self.screen == "real_target" and keysym == "Return":
                    self.keys.append(keysym); self.t += hold_s; self.screen = "real_confirm"; return
                if self.screen == "real_confirm" and keysym == "Return":
                    self.keys.append(keysym); self.t += hold_s; self.room, self.screen = 20, "stats"; self._emit_log("rMatchStats"); return
                super().press_key(keysym, hold_s)

        env = _Env()
        res = reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res["ok"])
        self.assertNotIn("Escape", env.keys)
        self.assertIn("Down", env.keys)

    def test_live_arena_frames_never_authorize_title_return(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        for name in ("now8.png", "dbg_stage.png", "critic_now2.png"):
            fr = np.array(Image.open(os.path.join(base, name)).convert("RGB"))
            self.assertTrue(reset.title_attract_screen(fr), name)
            self.assertFalse(reset.title_recovery_ready(fr, 2), name)
            self.assertTrue(reset.title_recovery_ready(fr, 0), name)
            class _Live:
                pid = 4555
                _last_recs_n = 2
                def __init__(self): self.t, self.keys, self.p, self.polls = 100.0, [], [{"room": "rCastleCenter", "wall_t": 100.0}], 0
                def now(self): return self.t
                def sleep(self, sec): self.t += sec
                def read_room(self): return 29
                def read_frame(self): return fr
                def poll_log(self):
                    self.polls += 1; out, self.p = self.p, []
                    return out if self.polls == 1 else [{"room": "rCastleCenter", "wall_t": self.t}]
                def last_log_room(self): return "rCastleCenter"
                def log_monotone(self): return True
                def read_fighters(self, expected_type_of): return {}
                def press_key(self, k, hold_s=0.12): self.keys.append(k); self.t += hold_s
            env = _Live()
            with self.assertRaises(reset.ResetError):
                reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=1.0)
            self.assertEqual(env.keys, [], name)

    def test_verify_reset_allows_side_linked_type_swap_and_rejects_dup_types(self):
        f = {
            1: {"alive": True, "rec": {"x": 897.0, "y": 192.0, "type": 244, "id": 100001}},
            2: {"alive": True, "rec": {"x": 1023.0, "y": 192.0, "type": 155, "id": 100002}},
        }
        evs = [{"room": "rCastleCenter", "wall_t": 10.0, "t": 10}]
        ok, reasons, bind = reset.verify_reset(5.0, evs, 29, f, expected_type_of={1: 155, 2: 244})
        self.assertTrue(ok, reasons)
        self.assertEqual(bind["type_of"], {1: 244, 2: 155})
        dup = {1: f[1], 2: {"alive": True, "rec": {"x": 1023.0, "y": 192.0, "type": 244, "id": 100002}}}
        ok2, reasons2, _ = reset.verify_reset(5.0, evs, 29, dup, expected_type_of={1: 155, 2: 244})
        self.assertFalse(ok2)
        self.assertIn("type_mismatch", reasons2)

    def test_real_fade_dimmed_pause_in_room28_is_detected_and_recovers(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        dim = lambda f, s=0.15: np.clip(np.round(f.astype(np.float32) * s), 0, 255).astype(np.uint8)
        fr0 = np.array(Image.open(os.path.join(base, "reset_fail_s3v6_52.png")).convert("RGB"))
        fr1 = dim(np.array(Image.open(os.path.join(base, "state11.png")).convert("RGB")))
        fr_conf_dim = np.array(Image.open(os.path.join(base, "reset_fail_confirm_dim.png")).convert("RGB"))

        self.assertTrue(reset._menu_geo(reset.menu_box(fr0)), reset.menu_box(fr0))
        self.assertAlmostEqual(reset.pause_highlight_y(fr0) or -1.0, 93.5, places=1)
        self.assertTrue(reset.pause_menu_open(fr0))
        self.assertFalse(reset.forfeit_confirm_open(fr0))
        self.assertIsNone(reset.pause_highlight_y(fr_conf_dim))
        self.assertTrue(reset.forfeit_confirm_open(fr_conf_dim))
        self.assertTrue(reset.pause_menu_open(fr_conf_dim))

        class _FadePauseEnv(MockResetEnv):
            def __init__(self):
                super().__init__("off_center")
                self.room, self.screen, self._log_room = 28, "dim_pause93", "rCastleLeftA"
            def read_frame(self):
                if self.screen == "dim_pause93": return fr0
                if self.screen == "dim_target": return fr1
                if self.screen == "dim_confirm": return fr_conf_dim
                return super().read_frame()
            def press_key(self, keysym, hold_s=0.12):
                if self.screen == "dim_pause93" and keysym == "Down":
                    self.keys.append(keysym); self.t += hold_s; self.screen = "dim_target"; return
                if self.screen == "dim_target" and keysym == "Return":
                    self.keys.append(keysym); self.t += hold_s; self.screen = "dim_confirm"; return
                if self.screen == "dim_confirm" and keysym == "Return":
                    self.keys.append(keysym); self.t += hold_s; self.room, self.screen = 20, "stats"; self._emit_log("rMatchStats"); return
                super().press_key(keysym, hold_s)

        env = _FadePauseEnv()
        res = reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res["ok"])
        self.assertNotIn("Escape", env.keys)
        self.assertIn("Down", env.keys)

    def test_synthetic_fade_dimmed_positives_and_negatives(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        dim = lambda f, s=0.15: np.clip(np.round(f.astype(np.float32) * s), 0, 255).astype(np.uint8)
        for name, ym in (("pause_castle_left_end.png", 93.5), ("state10.png", 93.5), ("state11.png", 113.5), ("q2_down4.png", 133.5)):
            fr = np.array(Image.open(os.path.join(base, name)).convert("RGB"))
            if name == "q2_down4.png":
                self.assertAlmostEqual(reset.pause_highlight_y(fr) or -1.0, 133.5, places=1)
                self.assertTrue(reset.pause_menu_open(fr))
            dfr = dim(fr)
            self.assertTrue(reset.pause_menu_open(dfr), name)
            self.assertFalse(reset.forfeit_confirm_open(dfr), name)
            self.assertAlmostEqual(reset.pause_highlight_y(dfr) or -1.0, ym, places=1, msg=name)
        confirm = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        confirm[50:149, 98:221, :] = 0
        confirm[125:138, 170:215, :] = 255
        dconf = dim(confirm)
        self.assertTrue(reset.forfeit_confirm_open(dconf))
        self.assertTrue(reset.pause_menu_open(dconf))
        for name in ("arena_go_arrow_no_pause.png", "q_submenu.png", "pz_before.png", "pz_after.png"):
            dfr = dim(np.array(Image.open(os.path.join(base, name)).convert("RGB")))
            self.assertFalse(reset.pause_menu_open(dfr), name)
            self.assertFalse(reset.forfeit_confirm_open(dfr), name)

    def test_pre_escape_fade_settle_waits_briefly_and_caps_at_0_8s(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        arena_bright = np.array(Image.open(os.path.join(base, "arena_go_arrow_no_pause.png")).convert("RGB"))
        arena_dim = np.clip(np.round(arena_bright.astype(np.float32) * 0.15), 0, 255).astype(np.uint8)

        class _FadeSettleEnv(MockResetEnv):
            def __init__(self, clear_after):
                super().__init__("off_center")
                self.room, self._log_room, self.clear_after, self.esc_t = 28, "rCastleLeftA", clear_after, None
            def read_frame(self):
                if self.screen == "arena":
                    return arena_bright if (self.t - 100.0) >= self.clear_after else arena_dim
                return super().read_frame()
            def press_key(self, keysym, hold_s=0.12):
                if keysym == "Escape" and self.esc_t is None:
                    self.esc_t = self.t - 100.0
                super().press_key(keysym, hold_s)

        env_brief = _FadeSettleEnv(clear_after=0.25)
        res_brief = reset.ResetSession(env_brief, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res_brief["ok"])
        self.assertEqual(env_brief.keys.count("Escape"), 1)
        self.assertGreaterEqual(env_brief.esc_t, 0.25)
        self.assertLess(env_brief.esc_t, 0.50)

        env_stuck = _FadeSettleEnv(clear_after=99.0)
        res_stuck = reset.ResetSession(env_stuck, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res_stuck["ok"])
        self.assertEqual(env_stuck.keys.count("Escape"), 1)
        self.assertGreaterEqual(env_stuck.esc_t, 0.80)
        self.assertLessEqual(env_stuck.esc_t, 0.95)

    def test_post_reset_missing_fighters_with_slow_census_reports_presence_not_escape_6s(self):
        class _SlowCensusAfterResetEnv(MockResetEnv):
            def read_fighters(self, expected_type_of):
                self._last_recs_n = 4
                self.t += 7.0
                return {}

        env = _SlowCensusAfterResetEnv("off_center")
        with self.assertRaises(reset.ResetError) as cm:
            reset.ResetSession(env, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=30.0)
        self.assertIn("fighter_presence_not_1_1", str(cm.exception))
        self.assertNotIn("escape_used_but_not_paused_6s", str(cm.exception))


    def test_pre_escape_solid_black_wipe_waits_and_never_presses_escape_on_black(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        arena_bright = np.array(Image.open(os.path.join(base, "arena_go_arrow_no_pause.png")).convert("RGB"))
        black = np.zeros((200, 320, 3), dtype=np.uint8)

        class _BlackWipeEnv(MockResetEnv):
            def __init__(self, clear_after):
                super().__init__("off_center")
                self.room, self._log_room, self.clear_after, self.esc_times = 30, "rCastleRightA", clear_after, []
            def read_frame(self):
                if self.screen == "arena":
                    return arena_bright if (self.t - 100.0) >= self.clear_after else black
                return super().read_frame()
            def press_key(self, keysym, hold_s=0.12):
                if keysym == "Escape":
                    self.esc_times.append(self.t - 100.0)
                super().press_key(keysym, hold_s)

        env_clear = _BlackWipeEnv(clear_after=1.2)
        res = reset.ResetSession(env_clear, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res["ok"])
        self.assertEqual(len(env_clear.esc_times), 1)
        self.assertGreaterEqual(env_clear.esc_times[0], 1.2)

        env_stuck = _BlackWipeEnv(clear_after=99.0)
        with self.assertRaises(reset.ResetError) as cm:
            reset.ResetSession(env_stuck, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertIn("no_progress_4s", str(cm.exception))
        self.assertEqual(len(env_stuck.esc_times), 0)

    def test_escape_into_black_wipe_unpauses_once_and_recovers(self):
        from PIL import Image
        base = os.path.join(os.path.dirname(reset.__file__), "fixtures")
        arena_bright = np.array(Image.open(os.path.join(base, "arena_go_arrow_no_pause.png")).convert("RGB"))
        black = np.zeros((200, 320, 3), dtype=np.uint8)

        class _RaceBlackEnv(MockResetEnv):
            def __init__(self, stay_black_after_unpause):
                super().__init__("off_center")
                self.room, self._log_room = 29, "rCastleCenter"
                self.paused_black, self.unpaused_at, self.black_start = False, None, None
                self.stay_black_after_unpause, self.esc_times = stay_black_after_unpause, []
            def read_frame(self):
                if self.screen == "arena":
                    if self.paused_black:
                        return black
                    if self.unpaused_at is not None and (self.t - self.unpaused_at) < self.stay_black_after_unpause:
                        return black
                    return arena_bright
                return super().read_frame()
            def press_key(self, keysym, hold_s=0.12):
                if keysym == "Escape" and self.screen == "arena":
                    self.keys.append(keysym); self.esc_times.append(self.t - 100.0); self.t += hold_s
                    if len(self.esc_times) == 1:
                        self.room, self._log_room, self.paused_black, self.black_start = 30, "rCastleRightA", True, self.t
                    elif self.paused_black:
                        self.paused_black, self.unpaused_at = False, self.t
                    else:
                        self.screen = "pause_box"
                    return
                super().press_key(keysym, hold_s)

        env_rec = _RaceBlackEnv(stay_black_after_unpause=0.25)
        res = reset.ResetSession(env_rec, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertTrue(res["ok"])
        self.assertEqual(len(env_rec.esc_times), 3)
        self.assertGreaterEqual(env_rec.esc_times[1] - (env_rec.black_start - 100.0), 1.2)
        self.assertGreaterEqual(env_rec.esc_times[2] - (env_rec.unpaused_at - 100.0), 0.25)

        env_perm = _RaceBlackEnv(stay_black_after_unpause=99.0)
        with self.assertRaises(reset.ResetError) as cm:
            reset.ResetSession(env_perm, expected_type_of={1: 155, 2: 244}).reset_round(timeout_s=20.0)
        self.assertIn("no_progress_4s", str(cm.exception))
        self.assertEqual(len(env_perm.esc_times), 2)

    def test_black_unpause_rejects_bright_and_paused_frames(self):
        class _BrightUnpausedEnv(MockResetEnv):
            def press_key(self, keysym, hold_s=0.12):
                self.keys.append(keysym); self.t += hold_s
        for label, env in (("bright_unpaused", _BrightUnpausedEnv("off_center")), ("pause_menu", MockResetEnv("pause_menu"))):
            sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244})
            with self.assertRaises(reset.ResetViolation, msg=label):
                sess.reset_round(timeout_s=8.0, fault="bad_black_unpause")

if __name__ == "__main__":
    unittest.main()
