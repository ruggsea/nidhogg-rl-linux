"""Offline unit tests for code_pau/league/metrics.py."""
import os
import tempfile
import unittest

from league import metrics
from league.testkit import assert_line_cap


def _rec(i, opp="snap_1", is_anchor=False, outcome="win", ko=3, kt=2, rooms=4, net_r=2, dur=33.0):
    return {
        "match_id": i,
        "opp_id": opp,
        "is_anchor": is_anchor,
        "outcome": outcome,
        "kills_ours": ko,
        "kills_theirs": kt,
        "room_transitions": rooms,
        "net_rooms": net_r,
        "duration_s": dur,
    }


class MetricsTest(unittest.TestCase):
    def test_line_cap_and_streaming_jsonl(self):
        assert_line_cap(self, metrics)
        with tempfile.TemporaryDirectory() as d:
            jp = os.path.join(d, "matches.jsonl")
            r1 = _rec(1, opp="scripted_anchor", is_anchor=True, outcome="win")
            r2 = _rec(2, opp="snap_1", is_anchor=False, outcome="loss")
            metrics.append_match_record(jp, r1)
            metrics.append_match_record(jp, r2)
            loaded = metrics.load_match_records(jp)
            self.assertEqual(loaded, [r1, r2])

    def test_primary_anchor_win_rate_and_secondary_metrics(self):
        recs = []
        # 50 old anchor losses that should age out of the trailing-100 anchor window
        for i in range(50):
            recs.append(_rec(i, opp="scripted_anchor", is_anchor=True, outcome="loss", ko=1, kt=3, rooms=2, net_r=-1, dur=40.0))
        # 100 recent anchor matches: 70 wins, 20 losses, 10 timeouts + 100 non-anchor losses + 3 aborts
        for i in range(100):
            out = "win" if i < 70 else ("loss" if i < 90 else "timeout")
            recs.append(_rec(100 + i, opp="s2_anchor", is_anchor=True, outcome=out, ko=4, kt=2, rooms=5, net_r=2, dur=32.0))
            recs.append(_rec(300 + i, opp=f"snap_{i % 4}", is_anchor=False, outcome="loss", ko=1, kt=3, rooms=3, net_r=-1, dur=36.0))
        for i in range(3):
            recs.append(_rec(500 + i, opp="s2_anchor", is_anchor=True, outcome="forfeit", ko=0, kt=0, rooms=0, net_r=0, dur=5.0))

        m = metrics.compute_metrics(recs)
        self.assertEqual(m["total_valid"], 250)
        self.assertEqual(m["aborted_n"], 3)
        self.assertAlmostEqual(m["primary_anchor_win_rate"], 0.70, places=4)
        self.assertAlmostEqual(m["anchor_summary"]["kill_ratio"], 2.0, places=4)
        self.assertAlmostEqual(m["anchor_summary"]["net_rooms_per_match"], 2.0, places=4)
        self.assertAlmostEqual(m["anchor_summary"]["median_match_length_s"], 32.0, places=2)

    def test_bootstrap_s3_ci(self):
        good = [_rec(i, is_anchor=True, outcome="win" if i < 80 else "loss", ko=4, kt=2) for i in range(100)]
        ci_good = metrics.bootstrap_s3_ci(good, baseline_wr=0.55, baseline_kr=1.2, n_boot=2000, seed=1)
        self.assertTrue(ci_good["pass_s3"])
        self.assertGreater(ci_good["wr_diff_ci95"][0], 0.0)
        self.assertGreater(ci_good["kr_diff_ci95"][0], 0.0)

        flat = [_rec(i, is_anchor=True, outcome="win" if i < 55 else "loss", ko=2, kt=2) for i in range(100)]
        ci_flat = metrics.bootstrap_s3_ci(flat, baseline_wr=0.55, baseline_kr=1.0, n_boot=2000, seed=1)
        self.assertFalse(ci_flat["pass_s3"])

        # Sparse opponent kills (1 kill in 50 matches) must not crash when a resample draws kt_sum == 0.
        sparse = [_rec(i, is_anchor=True, outcome="win", ko=3, kt=(1 if i == 0 else 0)) for i in range(50)]
        ci_sparse = metrics.bootstrap_s3_ci(sparse, baseline_wr=0.50, baseline_kr=1.0, n_boot=500, seed=2)
        self.assertTrue(ci_sparse["pass_s3"])

    def test_alarm1_timeouts_and_alarm2_mutual_pacifism(self):
        # 30 timeouts out of 100 -> timeouts alarm FALSE (must be > 30%), all active -> pacifism FALSE
        recs_ok = [
            _rec(i, opp=f"snap_{i % 4}", outcome="timeout" if i < 30 else "win", ko=2, kt=2, rooms=3)
            for i in range(100)
        ]
        ev_ok = metrics.evaluate_alarms(recs_ok)
        self.assertFalse(ev_ok["timeouts"]["triggered"])
        self.assertFalse(ev_ok["mutual_pacifism"]["triggered"])

        # 31 timeouts (> 30%) AND 4/31 (~12.9% >= 10%) zero-kill/zero-room timeouts -> BOTH fire
        recs_bad = []
        for i in range(100):
            if i < 4:
                recs_bad.append(_rec(i, opp=f"snap_{i % 4}", outcome="timeout", ko=0, kt=0, rooms=0, net_r=0, dur=90.0))
            elif i < 31:
                recs_bad.append(_rec(i, opp=f"snap_{i % 4}", outcome="timeout", ko=2, kt=2, rooms=2, net_r=0, dur=90.0))
            else:
                recs_bad.append(_rec(i, opp=f"snap_{i % 4}", outcome="win"))
        ev_bad = metrics.evaluate_alarms(recs_bad)
        self.assertTrue(ev_bad["timeouts"]["triggered"])
        self.assertTrue(ev_bad["mutual_pacifism"]["triggered"])

    def test_alarm3_anchor_only_kills_or_rooms_collapse(self):
        baseline = {"win_rate": 0.50, "kills_per_match": 4.0, "rooms_per_match": 5.0}

        # Non-anchor matches collapsing MUST NOT trigger Alarm #3 while 50 anchor matches stay healthy
        recs_na = (
            [_rec(i, opp="anc", is_anchor=True, outcome="win" if i < 30 else "loss", ko=4, kt=2, rooms=5) for i in range(50)]
            + [_rec(100 + i, opp="snap", is_anchor=False, outcome="win", ko=0, kt=0, rooms=1) for i in range(50)]
        )
        self.assertFalse(metrics.evaluate_alarms(recs_na, baseline=baseline)["kills_or_rooms_collapse"]["triggered"])

        # < 50 anchor matches (49) MUST NOT trigger Alarm #3
        recs_short = [_rec(i, opp="anc", is_anchor=True, outcome="win", ko=1, kt=0, rooms=1) for i in range(49)]
        self.assertFalse(metrics.evaluate_alarms(recs_short, baseline=baseline)["kills_or_rooms_collapse"]["triggered"])

        # >= 50 anchor matches with win_rate >= baseline (0.60 >= 0.50) and kills down > 30% (2.0 < 2.8) -> FIRES
        recs_kdrop = [_rec(i, opp="anc", is_anchor=True, outcome="win" if i < 30 else "loss", ko=2, kt=2, rooms=5) for i in range(50)]
        self.assertTrue(metrics.evaluate_alarms(recs_kdrop, baseline=baseline)["kills_or_rooms_collapse"]["triggered"])

        # >= 50 anchor matches with rooms down > 30% (3.0 < 3.5) while win rate holds -> FIRES
        recs_rdrop = [_rec(i, opp="anc", is_anchor=True, outcome="win" if i < 30 else "loss", ko=4, kt=2, rooms=3) for i in range(50)]
        self.assertTrue(metrics.evaluate_alarms(recs_rdrop, baseline=baseline)["kills_or_rooms_collapse"]["triggered"])

        # Lower win rate (< baseline) does NOT trigger Alarm #3 (win rate did not hold)
        recs_wr_low = [_rec(i, opp="anc", is_anchor=True, outcome="win" if i < 10 else "loss", ko=1, kt=4, rooms=1) for i in range(50)]
        self.assertFalse(metrics.evaluate_alarms(recs_wr_low, baseline=baseline)["kills_or_rooms_collapse"]["triggered"])

    def test_alarm4_pool_collapse_and_two_window_clearing(self):
        # 60/100 same opponent -> False; 61/100 -> True
        r60 = [_rec(i, opp="snap_a" if i < 60 else f"snap_{i % 4}") for i in range(100)]
        r61 = [_rec(i, opp="snap_a" if i < 61 else f"snap_{i % 4}") for i in range(100)]
        r_clean = [_rec(i, opp=f"snap_{i % 4}") for i in range(100)]

        tracker = metrics.AlarmTracker()
        s0 = tracker.update("w0", r60)
        self.assertFalse(s0["pool_collapse"]["active"])

        # Fire on w1
        s1 = tracker.update("w1", r61)
        self.assertTrue(s1["pool_collapse"]["active"])
        self.assertTrue(tracker.any_active())

        # 1 clean window (w2) -> MUST stay active (clean_streak == 1 < 2)
        s2 = tracker.update("w2", r_clean)
        self.assertTrue(s2["pool_collapse"]["active"])
        self.assertEqual(tracker.state["pool_collapse"]["clean_streak"], 1)

        # Re-trigger (w3) resets clean_streak -> stays active
        s3 = tracker.update("w3", r61)
        self.assertTrue(s3["pool_collapse"]["active"])
        self.assertEqual(tracker.state["pool_collapse"]["clean_streak"], 0)

        # Two consecutive clean windows (w4, w5) -> clears and records BOTH clearing windows!
        s4 = tracker.update("w4", r_clean)
        self.assertTrue(s4["pool_collapse"]["active"])
        s5 = tracker.update("w5", r_clean)
        self.assertFalse(s5["pool_collapse"]["active"])
        self.assertFalse(tracker.any_active())
        fires = tracker.state["pool_collapse"]["fires"]
        self.assertEqual(len(fires), 1)
        self.assertEqual([w["window_id"] for w in fires[0]["cleared_by"]], ["w4", "w5"])
        restored = metrics.AlarmTracker.from_dict(tracker.to_dict())
        self.assertEqual(restored.state, tracker.state)

    def test_bootstrap_zero_denom_and_alarm_deepcopy(self):
        no_kt = [_rec(i, is_anchor=True, outcome="win", ko=2, kt=0) for i in range(10)]
        ci_no_kt = metrics.bootstrap_s3_ci(no_kt, baseline_wr=0.5, baseline_kr=1.0, n_boot=100)
        self.assertIsNone(ci_no_kt["kill_ratio"])
        self.assertEqual(ci_no_kt["kill_ratio_reason"], "zero_opponent_kills")
        self.assertEqual(ci_no_kt["kr_zero_denom_resamples"], 100)
        self.assertFalse(ci_no_kt["pass_s3"])
        tracker = metrics.AlarmTracker(baseline={"win_rate": 0.5, "kills_per_match": 2.0, "rooms_per_match": 3.0})
        exported = tracker.to_dict()
        exported["baseline"]["win_rate"] = 0.99
        exported["state"]["timeouts"]["active"] = True
        self.assertEqual(tracker.baseline["win_rate"], 0.5)
        self.assertFalse(tracker.any_active())
        restored = metrics.AlarmTracker.from_dict(exported)
        restored.baseline["win_rate"] = 0.11
        self.assertEqual(exported["baseline"]["win_rate"], 0.99)

    def test_c2_warmup_windows_1_2_and_strict_window_3_plus(self):
        baseline = {"win_rate": 0.08, "kills_per_match": 2.0, "rooms_per_match": 2.54}
        tracker = metrics.AlarmTracker(baseline=baseline, window=100, min_anchor_n=50)
        # Window 1 & 2: 85% timeouts (0.85 <= 0.85) silent; Alarm #3 raw collapse is log-only (triggered=False)
        recs_w1 = [_rec(i, opp="scripted_anchor" if i % 2 == 0 else "s2_anchor", is_anchor=True,
                        outcome=("timeout" if i < 85 else "win"), ko=2, kt=2, rooms=1) for i in range(100)]
        st1 = tracker.update(1, recs_w1)
        self.assertFalse(st1["timeouts"]["active"])
        self.assertEqual(st1["timeouts"]["threshold"], 0.85)
        self.assertFalse(st1["kills_or_rooms_collapse"]["active"])
        self.assertTrue(st1["kills_or_rooms_collapse"]["raw_triggered"])
        self.assertTrue(st1["kills_or_rooms_collapse"]["log_only"])
        self.assertFalse(tracker.any_active())

        # Window 1: 86% timeouts (> 0.85) DOES fire even during warmup
        recs_w1_hi = [_rec(i, opp="scripted_anchor" if i % 2 == 0 else "s2_anchor", is_anchor=True,
                           outcome=("timeout" if i < 86 else "win"), ko=2, kt=2, rooms=1) for i in range(100)]
        t_hi = metrics.AlarmTracker(baseline=baseline, window=100, min_anchor_n=50)
        self.assertTrue(t_hi.update(1, recs_w1_hi)["timeouts"]["active"])

        # Window 2 remains in warmup (0.85 silent, Alarm #3 log-only)
        st2 = tracker.update(2, recs_w1)
        self.assertFalse(tracker.any_active())
        self.assertTrue(st2["kills_or_rooms_collapse"]["log_only"])

        # Window 3+: strict enforcement (timeouts > 0.30 and Alarm #3 both fire)
        recs_w3 = [_rec(200 + i, opp="scripted_anchor" if i % 2 == 0 else "s2_anchor", is_anchor=True,
                        outcome=("timeout" if i < 31 else "win"), ko=2, kt=2, rooms=1) for i in range(100)]
        st3 = tracker.update(3, recs_w3)
        self.assertEqual(st3["timeouts"]["threshold"], 0.30)
        self.assertTrue(st3["timeouts"]["active"])
        self.assertFalse(st3["kills_or_rooms_collapse"]["log_only"])
        self.assertTrue(st3["kills_or_rooms_collapse"]["active"])
        restored = metrics.AlarmTracker.from_dict(tracker.to_dict())
        self.assertEqual((restored.warmup_windows, restored.early_timeout_threshold, restored.timeout_threshold), (2, 0.85, 0.30))


if __name__ == "__main__":
    unittest.main()
