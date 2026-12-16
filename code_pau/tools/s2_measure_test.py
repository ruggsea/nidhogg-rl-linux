"""Offline unit tests for tools/s2_measure.py."""
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import numpy as np

from tools import s2_measure as s2m


def _synthetic_raw(force_timeout_one=False):
    matches, details = [], []
    for i in range(50):
        ls = 1 if i % 2 == 0 else 2
        timeout = force_timeout_one and i == 0
        ev_slot = "none" if timeout else (ls if i % 3 else 3 - ls)
        outcome = "timeout" if timeout else ("win" if ev_slot == ls else "loss")
        matches.append({
            "episode_id": i + 1, "opp_id": "scripted_anchor" if i % 4 == 0 else ("s2_anchor" if i % 8 == 1 else "s2_frozen"),
            "is_anchor": i % 4 == 0 or i % 8 == 1, "learner_slot": ls, "outcome": outcome,
            "kills_ours": 0 if timeout else 1, "kills_theirs": 0, "room_transitions": 0 if timeout else 3,
            "net_rooms": 0 if timeout else 3, "duration_s": 35.0 if not timeout else 90.0,
            "steps": 500, "read_drops": 0, "return_total": 1.0, "disc_room_sum": 0.0,
            "mean_loss": None, "room_seq": [29] if timeout else [29, 30, 31, 32],
        })
        details.append({
            "match_idx": i, "blind_file": f"blind_m{i:02d}.json", "blind_winner_slot": ev_slot,
            "event_source": "online.log", "log_rooms": ["rCastleCenter"] if timeout else ["rCastleCenter", "rCastleRightA", "rCastleRightB", "rCastleRightEnd", "rMatchStats"],
            "log_winner_slot": ev_slot, "mem_rooms": [29] if timeout else [29, 30, 31, 32, 20],
            "mem_winner_slot": ev_slot, "last_rm": 29 if timeout else 20, "agreed": True,
            "streams": {"1": 500, "2": 500}, "streams_non_empty": True, "streams_identical": False,
            "end_room_slot": {"32": 1, "26": 2},
        })
    return {
        "pid": 1, "n_matches": 50, "matches": matches, "details": details,
        "checks": {"start_live_ok": 50, "start_live_n": 50, "end_live_ok": 50 if not force_timeout_one else 49,
                   "end_live_n": 50 if not force_timeout_one else 49, "steps_audited": 25000,
                   "false_live": 0, "paused_steps": 0, "non_arena_steps": 50},
        "false_live_examples": [],
        "control": {"start_live": True, "paused": True, "live_paused_plain": True, "live_paused": False,
                    "rm_pause": 29, "rm_end": 20, "live_end": False,
                    "log_rooms": ["rCastleCenter", "rMatchStats"], "mem_rooms": [29, 20],
                    "event_winner": "none", "mem_winner": "none", "outcome": "aborted", "passed": True},
        "pool": {"anchor_share": 0.25, "members": ["scripted_anchor", "s2_anchor", "s2_frozen"],
                 "opp_counts": {"scripted_anchor": 13, "s2_anchor": 6, "s2_frozen": 31}},
    }


class S2MeasureTest(unittest.TestCase):
    def test_clean_passes_and_all_planted_faults_exit_2_via_cli(self):
        raw = _synthetic_raw()
        summary = s2m.verify_s2(raw)
        self.assertTrue(summary["PASS"])
        self.assertEqual(summary["total_matches"], 50)
        self.assertEqual(summary["blind_event_agreement"], "50/50")
        self.assertEqual(summary["both_slots_driven"], "50/50")
        self.assertTrue(summary["control_forfeit_ok"])

        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "s2_raw.json"), "w") as fh:
                json.dump(raw, fh)
            script = os.path.join(os.path.dirname(s2m.__file__), "s2_measure.py")
            ok_proc = subprocess.run([sys.executable, script, "run", "--out", td, "--reuse"],
                                     capture_output=True, text=True)
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            for flt in s2m.REQUIRED_FAULTS:
                p = subprocess.run([sys.executable, script, "run", "--out", td, "--reuse", "--fault", flt],
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, 2, f"fault={flt} rc={p.returncode} out={p.stdout}")
                self.assertIn("PLANTED FAULT CAUGHT:", p.stdout)
            with open(os.path.join(td, "s2_summary.json")) as fh:
                disk = json.load(fh)
            self.assertEqual(disk["gates"], summary["gates"])
            self.assertTrue(disk["action_streams"]["ok"])
            self.assertEqual(disk["pool"]["anchor_share"], 0.25)
            self.assertEqual(disk["live_checks"]["false_live"], 0)
            self.assertTrue(disk["control_forfeit_ok"])

    def test_summary_carries_all_s2_gate_numbers(self):
        s = s2m.verify_s2(_synthetic_raw())
        self.assertEqual(s["total_matches"], 50)
        self.assertEqual(s["valid_outcomes"], 50)
        self.assertEqual(s["aborted_matches"], 0)
        self.assertEqual(s["learner_slot_counts"], {"1": 25, "2": 25, "both_slots_ok": True})
        self.assertEqual(s["blind_event_agreement"], "50/50")
        self.assertEqual(s["live_checks"]["false_live"], 0)
        self.assertTrue(s["live_checks_ok"])
        self.assertTrue(s["control_forfeit_ok"])
        self.assertTrue(s["pool_ok"])
        self.assertEqual(s["pool"]["anchor_share"], 0.25)
        self.assertEqual(s["anchor_matches"], 20)
        self.assertEqual(s["anchor_fraction"], 0.4)
        a = s["action_streams"]
        self.assertEqual(a["slot1_total_actions"], 25000)
        self.assertEqual(a["slot2_total_actions"], 25000)
        self.assertEqual(a["slot1_min_per_match"], 500)
        self.assertEqual(a["slot2_min_per_match"], 500)
        self.assertEqual(a["slot1_non_empty_matches"], 50)
        self.assertEqual(a["slot2_non_empty_matches"], 50)
        self.assertEqual(a["identical_stream_matches"], 0)
        self.assertTrue(a["ok"])
        self.assertEqual(set(s["gates"]), {"matches_50_of_50", "both_slots_dispatched",
                                           "action_streams_both_non_empty_and_distinct", "anchors_25pct_pool",
                                           "blind_event_agreement_50_of_50", "false_live_zero",
                                           "forfeit_control_aborted"})
        self.assertTrue(all(s["gates"].values()))
        self.assertTrue(s["PASS"])
        self.assertEqual(s["loop_diagnostics"]["steps_total"], 25000)
        self.assertEqual(s["loop_diagnostics"]["steps_mean"], 500.0)
        self.assertEqual(s["loop_diagnostics"]["read_drops_total"], 0)
        self.assertEqual(s["loop_diagnostics"]["rebind_ms_total"], 0.0)
        self.assertIn("learner_adapter", s)

    def test_one_timeout_with_no_banner_agrees_when_decided_matches_remain(self):
        raw = _synthetic_raw(force_timeout_one=True)
        summary = s2m.verify_s2(raw)
        self.assertTrue(summary["PASS"])
        self.assertEqual(summary["decided_n"], 49)
        self.assertEqual(summary["timeout_n"], 1)

    def test_timeout_only_run_fails_s2(self):
        raw = _synthetic_raw()
        for r in raw["matches"]:
            r["outcome"] = "timeout"
        for d in raw["details"]:
            d["blind_winner_slot"] = d["log_winner_slot"] = d["mem_winner_slot"] = "none"
            d["last_rm"] = 29
        raw["checks"]["end_live_ok"] = raw["checks"]["end_live_n"] = 0
        with self.assertRaises(SystemExit) as cm:
            s2m.verify_s2(raw)
        self.assertEqual(cm.exception.code, 1)

    def test_failed_reuse_writes_summary_to_disk(self):
        raw = _synthetic_raw()
        for r in raw["matches"]:
            r["outcome"] = "timeout"
        for d in raw["details"]:
            d["blind_winner_slot"] = d["log_winner_slot"] = d["mem_winner_slot"] = "none"
            d["last_rm"] = 29
        raw["checks"]["end_live_ok"] = raw["checks"]["end_live_n"] = 0
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "s2_raw.json"), "w") as fh:
                json.dump(raw, fh)
            script = os.path.join(os.path.dirname(s2m.__file__), "s2_measure.py")
            proc = subprocess.run([sys.executable, script, "run", "--out", td, "--reuse"],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            sp = os.path.join(td, "s2_summary.json")
            self.assertTrue(os.path.exists(sp))
            with open(sp) as fh:
                disk = json.load(fh)
            self.assertFalse(disk["PASS"])
            self.assertFalse(disk["gates"]["blind_event_agreement_50_of_50"])

    def test_no_s2_action_maps_to_escape(self):
        for sl in (1, 2):
            for a in range(len(s2m.slots.ACTIONS)):
                for d in (-1, 1):
                    keys, _imp = s2m.slots.action_keys(sl, a, d)
                    self.assertNotIn("Escape", keys)

    def test_scripted_learner_deterministic_adapter_and_distinct_from_scripted_opponent(self):
        obs = s2m.slots.canonical_obs(1, 1, {"x": 800.0, "y": 192.0, "facing": 1.0},
                                      {"x": 1000.0, "y": 192.0, "facing": -1.0}, room_idx=29)
        stacked = np.tile(obs, s2m.agent.DEFAULT_K).astype(np.float32)
        a, b = s2m.ScriptedLearner(), s2m.ScriptedLearner()
        sa = [a.act(stacked) for _ in range(24)]
        sb = [b.act(stacked) for _ in range(24)]
        self.assertEqual(sa, sb)
        self.assertEqual(a.info()["id"], s2m.SCRIPTED_LEARNER_ID)
        self.assertEqual(len(a.info()["sha256"]), 64)
        self.assertEqual(a.train_step(), {"loss": 0.0})
        self.assertIsNone(a.save("/tmp/unused.npz"))
        opp = [s2m.slots.scripted_action(obs, i) for i in range(24)]
        self.assertNotEqual(sa, opp)

    def test_audit_live_real_pause_fixture_fires_and_saves_png(self):
        pause = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        pause[55:144, 80:240, :] = 0
        pause[62:76:3, 130:190:2, :] = 255
        pause[90:97, 85:235, :] = 30
        self.assertTrue(s2m.reset.pause_menu_open(pause))
        class _FS:
            def __init__(self, fr): self.frame = fr
        with tempfile.TemporaryDirectory() as td:
            env = s2m.S2Env.__new__(s2m.S2Env)
            env.out_dir, env.match_idx, env.fs = td, 4, _FS(pause)
            env.false_live_examples = []
            env.checks = {"steps_audited": 0, "false_live": 0, "paused_steps": 0, "non_arena_steps": 0}
            env._audit_live(29, {1: {"alive": True}, 2: {"alive": True}})
            self.assertEqual((env.checks["false_live"], env.checks["paused_steps"]), (1, 1))
            pngs = [f for f in os.listdir(td) if f.startswith("paused_m04_") and f.endswith(".png")]
            self.assertEqual(len(pngs), 1)
            self.assertEqual(env.false_live_examples[-1].get("paused_png"), pngs[0])

    def test_end_live_audit_counts_after_earlier_timeout_match(self):
        class _FT:
            def read(self): return {"1": {"alive": False}, "2": {"alive": False}}
        env = s2m.S2Env.__new__(s2m.S2Env)
        env.ft = _FT(); env.fs = type("FS", (), {"frame": None})()
        env.match_active = True; env.match_idx = 1; env._end_idx = -1
        env.checks = {"start_live_ok": 0, "start_live_n": 0, "end_live_ok": 0, "end_live_n": 0,
                      "steps_audited": 0, "false_live": 0, "paused_steps": 0,
                      "menu_box_frames": 0, "non_arena_steps": 0}
        env.last_rm = 20
        env.read_fighters({})
        self.assertEqual(env.checks["end_live_n"], 1)
        self.assertEqual(env.checks["end_live_ok"], 1)
        env.read_fighters({})
        self.assertEqual(env.checks["end_live_n"], 1)
        env.match_idx = 2; env.last_rm = 20
        env.read_fighters({})
        self.assertEqual(env.checks["end_live_n"], 2)

    def test_uncaught_exception_writes_failure_raw_and_summary(self):
        with tempfile.TemporaryDirectory() as td:
            raw_path = os.path.join(td, "s2_raw.json")
            sum_path = os.path.join(td, "s2_summary.json")
            matches = [{"episode_id": 1, "opp_id": "s2_frozen", "outcome": "timeout"}]
            try:
                raise RuntimeError("reset boom")
            except RuntimeError as exc:
                s2m._write_failure_artifacts(raw_path, sum_path, exc, matches, [{"match_idx": 0}],
                                             {"false_live": 1}, [{"rm": 29}], {"id": "scripted_learner_v1"}, {"anchor_share": 0.25})
            with open(raw_path) as fh:
                raw = json.load(fh)
            with open(sum_path) as fh:
                summary = json.load(fh)
            self.assertTrue(raw["partial"])
            self.assertEqual(raw["error"]["type"], "RuntimeError")
            self.assertIn("reset boom", raw["error"]["traceback"])
            self.assertEqual(raw["matches"], matches)
            self.assertFalse(summary["PASS"])
            self.assertTrue(summary["partial"])
            self.assertEqual(summary["total_matches"], 1)
            self.assertEqual(summary["valid_outcomes"], 1)
            self.assertEqual(summary["learner_adapter"]["id"], "scripted_learner_v1")
            self.assertEqual(sorted(os.listdir(td)), ["s2_raw.json", "s2_summary.json"])

    def test_summary_records_learner_adapter(self):
        raw = _synthetic_raw()
        raw["learner_adapter"] = {"id": s2m.SCRIPTED_LEARNER_ID, "sha256": "a" * 64, "step_start": 1}
        s = s2m.verify_s2(raw)
        self.assertEqual(s["learner_adapter"], raw["learner_adapter"])
        self.assertTrue(s["PASS"])

    def test_env_blind_label_written_before_event_record_and_agrees(self):
        class _FS:
            def __init__(self):
                self.frame = np.zeros((200, 320, 3), dtype=np.uint8)
                self.frame[60:90, 80:150] = [245, 240, 30]
            def winner_banner(self):
                return "yellow", 240, 0
        class _RE:
            def __init__(self): self.polls = 0
            def poll_log(self):
                self.polls += 1
                return [{"room": "rCastleRightA"}, {"room": "rCastleRightB"},
                        {"room": "rCastleRightEnd"}, {"room": "rMatchStats"}]
        with tempfile.TemporaryDirectory() as td:
            env = s2m.S2Env.__new__(s2m.S2Env)
            env.iid, env.pid, env.out_dir, env.fs = 0, 99, td, _FS()
            env.col_of, env._slot_by_col = {1: "yellow", 2: "orange"}, {"yellow": 1, "orange": 2}
            env.reset_env, env.ft, env.dispatcher = _RE(), None, None
            env.match_idx, env.match_active = 0, True
            env.bindings = {"end_room_slot": {32: 1, 26: 2}, "type_of": {1: 155, 2: 244}}
            env.cur_room, env.rooms, env.last_rm = 32, [29, 30, 31, 32], 20
            env.blind, env.blind_path, env.details = None, None, []
            env.false_live_examples = []
            env.checks = {"start_live_ok": 0, "start_live_n": 0, "end_live_ok": 0, "end_live_n": 0,
                          "steps_audited": 0, "false_live": 0, "paused_steps": 0, "non_arena_steps": 0}
            with mock.patch("tools.s2_measure.time.sleep", lambda _s: None):
                env._capture_blind("rm20")
            self.assertTrue(os.path.exists(os.path.join(td, "blind_m00.json")))
            self.assertTrue(os.path.exists(os.path.join(td, "blind_m00.png")))
            self.assertEqual(env.blind["blind_winner_slot"], 1)
            self.assertEqual(env.reset_env.polls, 0)  # event log NOT read before blind JSON is flushed
            env.finish_match({1: [0, 1, 2], 2: [2, 1, 0]})
            with open(os.path.join(td, "event_m00.json")) as fh:
                ev = json.load(fh)
            self.assertEqual(ev["log_winner_slot"], 1)
            self.assertEqual(ev["mem_winner_slot"], 1)
            self.assertTrue(ev["agreed"])
            self.assertFalse(ev["synthetic_20"])
            self.assertEqual(ev["event_source"], "online.log")
            self.assertTrue(ev["streams_non_empty"])
            self.assertFalse(ev["streams_identical"])
            self.assertEqual(ev["stream_sequences"], {"1": [0, 1, 2], "2": [2, 1, 0]})
            import hashlib
            self.assertEqual(ev["stream_digests"]["1"], hashlib.sha256(bytes([0, 1, 2])).hexdigest())
            self.assertEqual(ev["stream_digests"]["2"], hashlib.sha256(bytes([2, 1, 0])).hexdigest())
            self.assertNotEqual(ev["stream_digests"]["1"], ev["stream_digests"]["2"])
            self.assertEqual(env.match_idx, 1)
            self.assertFalse(env.match_active)
            self.assertGreaterEqual(env.reset_env.polls, 1)  # event record read AFTER blind flush
    def test_audit_live_fires_false_live_on_paused_and_end_room_frames_with_silent_control(self):
        class _FS:
            def __init__(self): self.frame = np.zeros((200, 320, 3), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as td:
            env = s2m.S2Env.__new__(s2m.S2Env)
            env.out_dir, env.match_idx = td, 0
            env.fs, env.false_live_examples = _FS(), []
            env.checks = {"start_live_ok": 0, "start_live_n": 0, "end_live_ok": 0, "end_live_n": 0,
                          "steps_audited": 0, "false_live": 0, "paused_steps": 0, "non_arena_steps": 0}
            alive = {1: {"alive": True, "rec": {"id": 1}}, 2: {"alive": True, "rec": {"id": 2}}}
            # silent control: live arena frame, menu closed -> no false_live
            with mock.patch.object(s2m.reset, "pause_menu_open", lambda _fr: False):
                env._audit_live(29, alive)
            self.assertEqual((env.checks["false_live"], env.checks["paused_steps"], env.checks["steps_audited"]), (0, 0, 1))
            # paused arena frame with both fighters alive: plain classifier calls it live -> fires, PNG saved
            with mock.patch.object(s2m.reset, "pause_menu_open", lambda _fr: True):
                env._audit_live(29, alive)
            self.assertEqual((env.checks["false_live"], env.checks["paused_steps"]), (1, 1))
            self.assertEqual(len([f for f in os.listdir(td) if f.startswith("paused_m00_") and f.endswith(".png")]), 1)
            self.assertEqual(env.false_live_examples[-1]["rm"], 29)
            self.assertTrue(env.false_live_examples[-1]["live_plain"])
            self.assertFalse(env.false_live_examples[-1]["live"])
            # silent control: end-room frame rm=20 with real is_live -> no fire
            with mock.patch.object(s2m.reset, "pause_menu_open", lambda _fr: False):
                env._audit_live(20, alive)
            self.assertEqual((env.checks["false_live"], env.checks["non_arena_steps"]), (1, 1))
            # planted classifier regression: is_live wrongly True at rm=20 -> fires
            with mock.patch.object(s2m.reset, "pause_menu_open", lambda _fr: False), \
                 mock.patch.object(s2m.fsm, "is_live", lambda *_a, **_k: True):
                env._audit_live(20, alive)
            self.assertEqual(env.checks["false_live"], 2)
            self.assertEqual(env.false_live_examples[-1]["rm"], 20)

    def test_audit_live_ignores_menu_box_without_pause_highlight(self):
        class _FS:
            def __init__(self):
                self.frame = np.full((200, 320, 3), 200, dtype=np.uint8)
                self.frame[20:70, 50:270, :] = 0   # dark band, bright sides: menu_box fires, not pause_menu_open
        with tempfile.TemporaryDirectory() as td:
            env = s2m.S2Env.__new__(s2m.S2Env)
            env.out_dir, env.match_idx, env.fs = td, 0, _FS()
            env.false_live_examples = []
            env.checks = {"steps_audited": 0, "false_live": 0, "paused_steps": 0, "non_arena_steps": 0}
            alive = {1: {"alive": True}, 2: {"alive": True}}
            self.assertIsNotNone(s2m.reset.menu_box(env.fs.frame))
            self.assertFalse(s2m.reset.pause_menu_open(env.fs.frame))
            env._audit_live(29, alive)
            self.assertEqual((env.checks["false_live"], env.checks["paused_steps"]), (0, 0))
            self.assertEqual(env.checks.get("menu_box_frames"), 1)
            self.assertFalse(os.path.exists(os.path.join(td, "paused_m00.png")))
    def test_env_finish_match_labels_synthetic_20_honestly(self):
        class _FS:
            def __init__(self): self.frame = np.zeros((200, 320, 3), dtype=np.uint8)
        class _RE:
            def __init__(self): self.calls = 0
            def poll_log(self):
                self.calls += 1
                return [{"room": "rCastleRightEnd"}] if self.calls == 1 else []
        with tempfile.TemporaryDirectory() as td:
            env = s2m.S2Env.__new__(s2m.S2Env)
            env.iid, env.pid, env.out_dir, env.fs = 0, 99, td, _FS()
            env.col_of, env._slot_by_col = {1: "yellow", 2: "orange"}, {"yellow": 1, "orange": 2}
            env.reset_env, env.ft, env.dispatcher = _RE(), None, None
            env.match_idx, env.match_active = 0, True
            env.bindings = {"end_room_slot": {32: 1, 26: 2}, "type_of": {1: 155, 2: 244}}
            env.cur_room, env.rooms, env.last_rm = 32, [29, 30, 31, 32], 20
            env.blind, env.blind_path = {"blind_winner_slot": 1, "trigger": "rm20"}, os.path.join(td, "blind_m00.json")
            env.details, env.false_live_examples = [], []
            env.checks = {"start_live_ok": 0, "start_live_n": 0, "end_live_ok": 0, "end_live_n": 0,
                          "steps_audited": 0, "false_live": 0, "paused_steps": 0, "non_arena_steps": 0}
            with mock.patch("tools.s2_measure.time.sleep", lambda _s: None), \
                 mock.patch("tools.s2_measure.time.monotonic", side_effect=[10.0, 10.1, 12.5]):
                env.finish_match({1: [0, 1], 2: [1, 0]})
            with open(os.path.join(td, "event_m00.json")) as fh:
                ev = json.load(fh)
            self.assertTrue(ev["synthetic_20"])
            self.assertEqual(ev["event_source"], "online.log+synthetic_20")
            self.assertEqual(ev["log_rooms"], ["rCastleCenter", "rCastleRightEnd"])
            self.assertNotIn("rMatchStats", ev["log_rooms"])
            self.assertEqual(ev["log_winner_slot"], 1)
            self.assertEqual(ev["mem_winner_slot"], 1)
            self.assertTrue(ev["agreed"])

    def test_pool_requires_s2_anchor_sample(self):
        raw = _synthetic_raw()
        raw["pool"]["opp_counts"]["s2_anchor"] = 0
        with self.assertRaises(SystemExit) as cm:
            s2m.verify_s2(raw)
        self.assertEqual(cm.exception.code, 1)
    def test_run_forfeit_control_live_path_passes_on_fake_env(self):
        class _RS:
            def reset_round(self, timeout_s=30.0):
                return {"recs": {1: {"addr": 0x1000, "id": 100000, "type": 155},
                                 2: {"addr": 0x2000, "id": 100050, "type": 244}},
                        "end_room_slot": {32: 1, 26: 2}, "type_of": {1: 155, 2: 244}}
        class _RE:
            def __init__(self):
                self.keys, self.paused, self.ym, self.confirm = [], False, 93.5, False
                self.rm, self.pending, self.last = 29, [], "rCastleCenter"
            def press_key(self, key, hold=0.0):
                self.keys.append(key)
                if key == "Escape":
                    self.paused, self.ym = True, 93.5
                elif key == "Down":
                    self.ym = 113.5
                elif key == "Up":
                    self.ym = 93.5
                elif key == "Return" and self.paused and not self.confirm and 109.0 <= self.ym <= 118.0:
                    self.confirm = True
                elif key == "Return" and self.confirm:
                    self.confirm, self.paused, self.rm = False, False, 20
                    self.pending.append({"room": "rMatchStats"})
                    self.last = "rMatchStats"
            def read_frame(self): return {"paused": self.paused, "ym": self.ym, "confirm": self.confirm}
            def read_room(self): return self.rm
            def poll_log(self):
                out, self.pending = self.pending, []
                if out: self.last = out[-1]["room"]
                return out
            def last_log_room(self): return self.last
        class _FT:
            def __init__(self, pid): self.pid, self.pinned = pid, {}
            def pin(self, sl, addr, rid, typ): self.pinned[sl] = (addr, rid, typ)
            def bind_bodies(self): pass
            def read(self):
                return {sl: {"ok": True, "alive": True, "id_ok": True, "type_ok": True,
                             "rec": {"id": rid, "type": typ, "facing": 1.0, "facing_ok": True}}
                        for sl, (_a, rid, typ) in self.pinned.items()}
        with tempfile.TemporaryDirectory() as td:
            re = _RE()
            env = type("E", (), {"pid": 99, "reset_env": re})()
            with mock.patch("tools.s2_measure.time.sleep", lambda _s: None), \
                 mock.patch("tools.s2_measure.time.monotonic", side_effect=itertools.count(0.0, 0.1)), \
                 mock.patch.object(s2m.reset, "menu_box", lambda fr: (50, 148, None if fr["confirm"] else fr["ym"]) if fr["paused"] else None), \
                 mock.patch.object(s2m.reset, "pause_highlight_y", lambda fr: None if fr["confirm"] else fr["ym"]), \
                 mock.patch.object(s2m.reset, "forfeit_confirm_open", lambda fr: fr["confirm"]), \
                 mock.patch.object(s2m.fsm, "Fighters", _FT):
                rec = s2m.run_forfeit_control(env, _RS(), td)
            self.assertTrue(rec["passed"])
            self.assertEqual(rec["outcome"], "aborted")
            self.assertTrue(rec["start_live"])
            self.assertTrue(rec["paused"])
            self.assertTrue(rec["live_paused_plain"])
            self.assertFalse(rec["live_paused"])
            self.assertEqual(rec["rm_end"], 20)
            self.assertFalse(rec["live_end"])
            self.assertEqual(rec["event_winner"], "none")
            self.assertEqual(rec["mem_winner"], "none")
            self.assertEqual(rec["mem_rooms"], [29, 20])
            self.assertEqual(rec["log_rooms"], ["rCastleCenter", "rMatchStats"])
            self.assertEqual(re.keys[0], "Escape")
            self.assertEqual(re.keys.count("Return"), 2)
            with open(os.path.join(td, "control_forfeit.json")) as fh:
                self.assertEqual(json.load(fh), rec)


if __name__ == "__main__":
    unittest.main()
