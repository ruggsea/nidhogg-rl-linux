"""Offline unit tests for tools/s1_reset_measure.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import numpy as np

from league import reset
from tools import s1_reset_measure as s1r


def _synthetic_raw():
    trials = []
    lats = {"match_stats": 5.0, "castle_center": 10.2, "off_center": 10.4, "pause_menu": 9.1, "lobby": 4.2}
    rooms = {"match_stats": 20, "castle_center": 29, "off_center": 30, "pause_menu": 29, "lobby": 4}
    idx = 0
    for cyc in range(10):
        for st in s1r.STATES:
            trials.append({
                "idx": idx, "cycle": cyc, "state": st,
                "start_room": rooms[st], "start_box": (st == "pause_menu"),
                "ok": True, "latency_s": lats[st],
                "spawn_x": {1: reset.SPAWN_LEFT_X, 2: reset.SPAWN_RIGHT_X},
                "type_of": {1: 244, 2: 155},
                "dir_of": {1: 1, 2: -1},
                "rCastleCenter_log_t": 65000 + idx,
            })
            idx += 1
    return {
        "pid": 1, "cycles": 10, "states": list(s1r.STATES), "manual_interventions": 0,
        "trials": trials,
        "planted_fault_trials": {f: {"caught": True, "exc": "caught"} for f in s1r.REQUIRED_FAULTS},
        "fail_stop_check": {"caught": True, "consecutive_failures": 2, "exc": "ResetFailStop"},
    }


class S1ResetMeasureTest(unittest.TestCase):
    def test_clean_passes_and_all_planted_faults_exit_2_via_cli(self):
        raw = _synthetic_raw()
        summary = s1r.verify_s1_reset(raw)
        self.assertTrue(summary["PASS"])
        self.assertEqual(summary["total_verified"], "50/50")
        self.assertTrue(summary["latency_s"]["ok"])
        self.assertLessEqual(summary["latency_s"]["median"], 10.0)
        self.assertLessEqual(summary["latency_s"]["p90"], 20.0)

        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "s1_reset_raw.json"), "w") as fh:
                json.dump(raw, fh)
            script = os.path.join(os.path.dirname(s1r.__file__), "s1_reset_measure.py")
            ok_proc = subprocess.run(
                [sys.executable, script, "run", "--out", td, "--reuse"],
                capture_output=True, text=True,
            )
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            for flt in s1r.REQUIRED_FAULTS + ("latency_exceeded", "fail_stop_missing"):
                p = subprocess.run(
                    [sys.executable, script, "run", "--out", td, "--reuse", "--fault", flt],
                    capture_output=True, text=True,
                )
                self.assertEqual(p.returncode, 2, f"fault={flt} rc={p.returncode} out={p.stdout}")
                self.assertIn("PLANTED FAULT CAUGHT:", p.stdout)

    def test_forfeit_to_stats_does_not_spam_keys_during_winner_banner(self):
        fr_play = np.full((200, 320, 3), [34, 3, 3], dtype=np.uint8)
        fr_pause = fr_play.copy(); fr_pause[55:144, 80:240, :] = 0; fr_pause[90:97, 85:235, :] = 30
        fr_forf = fr_play.copy(); fr_forf[55:144, 80:240, :] = 0; fr_forf[110:117, 85:235, :] = 30
        fr_conf = fr_play.copy(); fr_conf[50:149, 98:221, :] = 0; fr_conf[125:138, 170:215, :] = 255
        fr_ban = np.zeros((200, 320, 3), dtype=np.uint8); fr_ban[55:110, 90:230, :] = [245, 160, 40]

        class _FS:
            frame = fr_play

        class _Env:
            def __init__(self, fs):
                self.fs, self.rm, self.log_rm, self.keys, self.banner_polls = fs, 29, "rCastleCenter", [], 0
            def poll_log(self):
                if self.fs.frame is fr_ban:
                    self.banner_polls += 1
                    if self.banner_polls >= 3:
                        self.rm, self.log_rm = 20, "rMatchStats"
            def read_room(self): return self.rm
            def last_log_room(self): return self.log_rm
            def press_key(self, k, _dur):
                self.keys.append(k)
                if k == "Escape" and self.fs.frame is fr_play: self.fs.frame = fr_pause
                elif k == "Down" and self.fs.frame is fr_pause: self.fs.frame = fr_forf
                elif k == "Return" and self.fs.frame is fr_forf: self.fs.frame = fr_conf
                elif k == "Return" and self.fs.frame is fr_conf: self.fs.frame = fr_ban

        fs = _FS()
        env = _Env(fs)
        self.assertTrue(s1r._forfeit_to_stats(env, fs))
        self.assertEqual(env.keys, ["Escape", "Down", "Return", "Return"])


if __name__ == "__main__":
    unittest.main()
