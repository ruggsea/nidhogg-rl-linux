"""Offline unit tests for code_pau/league/reset.py (5 starting states, guards, 5/5 planted faults)."""
import os
import unittest
import numpy as np

from league import reset


def _make_frame(kind, pause_y=92, yellow_x=90, orange_x=230, bar_y=87):
    fr = np.full((200, 320, 3), 90, dtype=np.uint8)
    if kind == "arena":
        pass
    elif kind == "pause_box":
        fr[75:145, 70:250, :] = 10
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
        x1, x2 = (1063.0, 936.7) if self.flip_spawn else (936.7, 1063.0)
        t_map = expected_type_of or {1: 155, 2: 244}
        return {
            1: {"ok": True, "alive": True, "rec": {"x": x1, "y": 192.0, "type": t_map[1], "facing": 1.0, "id": 100001}},
            2: {"ok": True, "alive": True, "rec": {"x": x2, "y": 192.0, "type": t_map[2], "facing": -1.0, "id": 100002}},
        }


class ResetTest(unittest.TestCase):
    def test_line_cap(self):
        p = os.path.join(os.path.dirname(reset.__file__), "reset.py")
        with open(p) as fh:
            self.assertLessEqual(len(fh.read().splitlines()), 300)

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


if __name__ == "__main__":
    unittest.main()
