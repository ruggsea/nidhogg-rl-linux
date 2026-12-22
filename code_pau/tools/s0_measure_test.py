"""Offline unit tests for code_pau/tools/s0_measure.py (verify_s0, planted faults, edge cases)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import numpy as np

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)

from tools import s0_measure as s0m, s1_measure as s1m


def _make_clean_raw():
    trials = []
    for kind in ("walk", "attack", "jump"):
        for suppressed in (False, True):
            for idx in range(20):
                sl = 1 if idx < 10 else 2
                sign = 1 if idx % 2 == 0 else -1
                face = 1 if idx % 2 == 0 else -1
                dx = 0.0
                dy = 0.0
                roi = 32000
                if not suppressed:
                    if kind == "walk":
                        dx = 12.0 * sign
                    elif kind == "attack":
                        dx = 4.5 * face
                        roi = 155000
                    else:
                        dy = 34.0
                trials.append({
                    "kind": kind,
                    "suppressed": suppressed,
                    "opp_active": suppressed and (idx % 2 == 1),
                    "slot": sl,
                    "other": 3 - sl,
                    "sign": sign,
                    "body74_bound": True,
                    "facing": face,
                    "spr_changed": (not suppressed and kind == "attack"),
                    "dx": dx,
                    "odx": 0.0,
                    "dy": dy,
                    "ody": 0.0,
                    "roi_l1": roi,
                })

    lags = []
    for idx in range(100):
        sl = 1 if idx % 2 == 0 else 2
        lags.append({
            "idx": idx,
            "slot": sl,
            "sign": 1 if idx % 4 < 2 else -1,
            "mem_lag_ms": 22.0 + (idx % 10),
            "screen_lag_ms": 55.0 + (idx % 15),
        })

    hz_bench = {
        "unthrottled": {
            "actuation_mode": "spy_edge",
            "steps": 600, "elapsed_s": 10.0, "true_hz": 60.0,
            "step_ms_median": 16.5, "step_ms_p95": 24.0,
            "grab_dt_ms_median": 33.3, "grab_dt_ms_p95": 36.0, "grab_dt_ms_max": 42.0,
            "frame_age_ms_median": 16.0, "frame_age_ms_p95": 33.0,
            "p1_moved_steps": 250, "p2_moved_steps": 250, "read_drops": 0,
        },
        "paced_15hz": {
            "actuation_mode": "spy_edge",
            "steps": 900, "elapsed_s": 60.0, "true_hz": 15.0,
            "step_ms_median": 66.7, "step_ms_p95": 68.0,
            "grab_dt_ms_median": 33.3, "grab_dt_ms_p95": 36.0, "grab_dt_ms_max": 42.0,
            "frame_age_ms_median": 16.0, "frame_age_ms_p95": 33.0,
            "p1_moved_steps": 400, "p2_moved_steps": 400, "read_drops": 0,
        },
    }

    return {
        "role_type_map": {1: 155, 2: 244},
        "role_colour_map": {1: "yellow", 2: "orange"},
        "locked_hold_ms": 80,
        "hold_sweep": [{"method": "spy_edge", "hold_ms": 80, "hits": 6, "n": 6, "send_median_ms": 82.0, "send_p95_ms": 85.0}],
        "action_trials": trials,
        "hz_bench": hz_bench,
        "press_lags": lags,
        "sword_probe": {
            "sibling_count": 4,
            "sibling_init": [],
            "phases": {
                "neutral": {"roi": {"white_px": 10, "white_y_mean": 160.0}, "siblings": []},
                "high_w": {"roi": {"white_px": 12, "white_y_mean": 152.0}, "siblings": []},
                "low_s": {"roi": {"white_px": 9, "white_y_mean": 166.0}, "siblings": []},
                "attack_f": {"roi": {"white_px": 16, "white_y_mean": 158.0}, "siblings": []},
            },
        },
    }


class S0MeasureTest(unittest.TestCase):
    def test_clean_passes_and_computes_paired_delta(self):
        raw = _make_clean_raw()
        summary = s0m.verify_s0(raw)
        self.assertTrue(summary["PASS"])
        self.assertTrue(summary["hz_ok"])
        self.assertTrue(summary["lag_ok"])
        self.assertTrue(summary["all_actions_ok"])
        self.assertEqual(summary["actions"]["attack"]["body74_bound"], "20/20 active, 20/20 supp")
        self.assertEqual(summary["press_lags_ms"]["n_mem_hits"], 100)
        self.assertEqual(summary["press_lags_ms"]["n_scr_hits"], 100)
        self.assertEqual(summary["press_lags_ms"]["scr_minus_mem_n"], 100)
        self.assertGreater(summary["press_lags_ms"]["scr_minus_mem_median"], 20.0)

    def test_all_planted_faults_exit_2_via_cli(self):
        raw = _make_clean_raw()
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "s0_raw.json"), "w") as fh:
                json.dump(raw, fh)
            # Clean --reuse exits 0
            r0 = subprocess.run(
                [sys.executable, os.path.join(CODE, "tools", "s0_measure.py"), "run", "--reuse", "--out", d],
                capture_output=True, text=True,
            )
            self.assertEqual(r0.returncode, 0, r0.stderr + r0.stdout)
            for fault in ("wrong_slot", "wrong_sign", "suppressed_fake", "lag_exceeded", "hz_stalled"):
                rf = subprocess.run(
                    [sys.executable, os.path.join(CODE, "tools", "s0_measure.py"), "run", "--reuse", "--out", d, "--fault", fault],
                    capture_output=True, text=True,
                )
                self.assertEqual(rf.returncode, 2, f"fault {fault} rc={rf.returncode}: {rf.stdout} {rf.stderr}")
                self.assertIn(f"PLANTED FAULT CAUGHT: {fault}", rf.stdout)

    def test_rejects_dropped_press_lag_even_with_95_hits(self):
        raw = _make_clean_raw()
        # 5 misses would previously pass `>= 95` filter; now must fail lag_ok and censor at 400ms
        for i in range(5):
            raw["press_lags"][i]["mem_lag_ms"] = None
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw)
        self.assertEqual(cm.exception.code, 1)

    def test_rejects_framestream_stall_in_hz_ok(self):
        raw = _make_clean_raw()
        raw["hz_bench"]["paced_15hz"]["grab_dt_ms_p95"] = 120.0
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw)
        self.assertEqual(cm.exception.code, 1)

        raw2 = _make_clean_raw()
        raw2["hz_bench"]["paced_15hz"]["frame_age_ms_p95"] = 140.0
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw2)
        self.assertEqual(cm.exception.code, 1)

    def test_rejects_missing_body74_facing_and_unbalanced_slots(self):
        # Missing body74 facing must NOT silently fall back to sign
        raw = _make_clean_raw()
        for t in raw["action_trials"]:
            if t["kind"] == "attack" and not t["suppressed"]:
                t["body74_bound"] = False
                t["facing"] = None
                break
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw)
        self.assertEqual(cm.exception.code, 1)

        # Attack OR-gate removed: spr_changed alone with low roi_l1 must fail
        raw2 = _make_clean_raw()
        for t in raw2["action_trials"]:
            if t["kind"] == "attack" and not t["suppressed"]:
                t["roi_l1"] = 10000
                t["spr_changed"] = True
                break
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw2)
        self.assertEqual(cm.exception.code, 1)

        # Unbalanced slots (11 P1 + 9 P2) must fail
        raw3 = _make_clean_raw()
        for t in raw3["action_trials"]:
            if t["kind"] == "walk" and not t["suppressed"] and t["slot"] == 2:
                t["slot"] = 1
                break
        with self.assertRaises(SystemExit) as cm:
            s0m.verify_s0(raw3)
        self.assertEqual(cm.exception.code, 1)


    def test_arrow_and_dir_live_threshold_400_and_s1_calibration(self):
        def put(fr, colour, n, row, col):
            left = int(n)
            r = row
            while left > 0:
                take = min(left, 320 - col)
                fr[r, col:col + take, :] = colour
                left -= take
                r += 1
        def frame_with(ny, no, y=10, x0=0, w=149):
            fr = np.zeros((200, 320, 3), dtype=np.uint8)
            if ny:
                put(fr, [245, 240, 30], ny, y, x0) if w == 149 else put(fr, [245, 240, 30], ny, y, x0)
            if no:
                put(fr, [245, 150, 60], no, y + 20, x0)
            return fr
        for n in (150, 151, 165):
            fr = frame_with(0, n)
            self.assertEqual(s0m.arrow_and_dir_frame(fr, s0m.ARROW_MIN_PX), (None, None))
        self.assertEqual(s0m.arrow_and_dir_frame(frame_with(745, 0, x0=0)), ("yellow", -1))
        self.assertEqual(s0m.arrow_and_dir_frame(frame_with(745, 0, x0=171)), ("yellow", 1))
        self.assertEqual(s0m.arrow_and_dir_frame(frame_with(745 + 140, 0, x0=0)), ("yellow", -1))
        # locked S1 base FrameStream keeps the registered >=150 calibration
        old = s1m.FrameStream.__new__(s1m.FrameStream)
        old.frame = frame_with(165, 0)
        self.assertEqual(old.arrow_and_dir()[0], "yellow")
        old.frame = frame_with(745, 0, x0=0)
        self.assertEqual(old.arrow_and_dir(), ("yellow", -1))

if __name__ == "__main__":
    unittest.main()
