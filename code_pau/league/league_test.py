"""Offline unit tests for code_pau/league/league.py."""
import os
import random
import tempfile
import unittest

from league import league
from league.testkit import assert_line_cap


class LeagueTest(unittest.TestCase):
    def test_line_cap_and_cadence_bounds(self):
        assert_line_cap(self, league)
        with self.assertRaises(ValueError):
            league.LeaguePool(snapshot_every=150)
        with self.assertRaises(ValueError):
            league.LeaguePool(snapshot_every=450)
        with self.assertRaises(ValueError):
            league.LeaguePool(anchor_share=1.5)
        pool = league.LeaguePool()
        pool.record_match("scripted_anchor", "timeout")
        self.assertEqual(pool.members["scripted_anchor"].win_rate, 0.0)

    def test_anchor_share_and_uniform_below_five(self):
        pool = league.LeaguePool(anchor_share=0.25, snapshot_every=200)
        pool.register_s2_anchor("s2_anchor", "/tmp/s2.pt")
        # Add 2 non-anchors -> total active = 4 (< 5), so non-anchors must be uniform
        pool.evaluate_candidate("snap_1", "/tmp/s1.pt", eval_wins=10, eval_games=20)
        pool.evaluate_candidate("snap_2", "/tmp/s2p.pt", eval_wins=10, eval_games=20)
        pool.members["snap_1"].win_rate = 1.0
        pool.members["snap_2"].win_rate = 0.0

        opps, probs = pool.sampling_distribution()
        pmap = {o.opp_id: pr for o, pr in zip(opps, probs)}
        self.assertAlmostEqual(pmap["scripted_anchor"] + pmap["s2_anchor"], 0.25, places=9)
        self.assertAlmostEqual(pmap["snap_1"], 0.375, places=9)
        self.assertAlmostEqual(pmap["snap_2"], 0.375, places=9)

        rng = random.Random(7)
        picks = [pool.sample_opponent(rng=rng).opp_id for _ in range(4000)]
        anc_frac = sum(1 for x in picks if x in ("scripted_anchor", "s2_anchor")) / len(picks)
        self.assertAlmostEqual(anc_frac, 0.25, delta=0.025)

    def test_pfsp_at_five_plus_with_floor(self):
        pool = league.LeaguePool(anchor_share=0.25, snapshot_every=250)
        pool.register_s2_anchor("s2_anchor", "/tmp/s2.pt")
        for i, wr in enumerate((1.0, 0.5, 0.0), 1):
            pool.evaluate_candidate(f"snap_{i}", f"/tmp/{i}.pt", eval_wins=10, eval_games=20)
            pool.members[f"snap_{i}"].win_rate = wr
        # Now total active = 5 (>= 5): PFSP active on non-anchors
        opps, probs = pool.sampling_distribution()
        pmap = {o.opp_id: pr for o, pr in zip(opps, probs)}
        self.assertAlmostEqual(pmap["scripted_anchor"] + pmap["s2_anchor"], 0.25, places=9)
        self.assertGreater(pmap["snap_3"], pmap["snap_2"])
        self.assertGreater(pmap["snap_2"], pmap["snap_1"])
        # Beaten opponent (win_rate=1.0) is never abandoned (strictly positive above floor mix)
        self.assertGreater(pmap["snap_1"], 0.02)

        # Direct pfsp_probabilities check: weight floor >= 0.05 prevents zeroing wr=1.0
        pf = league.pfsp_probabilities([1.0, 0.0], floor=0.05)
        self.assertAlmostEqual(sum(pf), 1.0, places=9)
        self.assertGreater(pf[0], 0.05)

    def test_eviction_asymmetries_and_anchor_protection(self):
        pool = league.LeaguePool(anchor_share=0.25, snapshot_every=200)
        pool.register_s2_anchor("s2_anchor", "/tmp/s2.pt")

        # 20/20 against an anchor must keep candidate AND NEVER evict anchor
        ev0 = pool.evaluate_candidate("snap_1", "/tmp/1.pt", eval_wins=20, eval_games=20, prev_id="s2_anchor")
        self.assertEqual(ev0["decision"], "keep_both")
        self.assertIsNone(ev0["evicted_id"])
        self.assertTrue(pool.members["s2_anchor"].active)
        self.assertTrue(pool.members["snap_1"].active)

        # <= 1/20 loses >95%: discard S_new, keep S_prev
        for w in (0, 1):
            ev = pool.evaluate_candidate(f"bad_{w}", "/tmp/b.pt", eval_wins=w, eval_games=20)
            self.assertEqual(ev["decision"], "discard")
            self.assertNotIn(f"bad_{w}", pool.members)
            self.assertTrue(pool.members["snap_1"].active)

        # 2/20 .. 18/20: keep both S_new and S_prev
        ev2 = pool.evaluate_candidate("snap_2", "/tmp/2.pt", eval_wins=2, eval_games=20)
        self.assertEqual(ev2["decision"], "keep_both")
        self.assertTrue(pool.members["snap_1"].active)
        self.assertTrue(pool.members["snap_2"].active)

        ev18 = pool.evaluate_candidate("snap_3", "/tmp/3.pt", eval_wins=18, eval_games=20)
        self.assertEqual(ev18["decision"], "keep_both")
        self.assertTrue(pool.members["snap_2"].active)
        self.assertTrue(pool.members["snap_3"].active)

        # >= 19/20 (> 95%): keep S_new AND evict nearest predecessor (snap_3)
        ev19 = pool.evaluate_candidate("snap_4", "/tmp/4.pt", eval_wins=19, eval_games=20)
        self.assertEqual(ev19["decision"], "keep_evict_prev")
        self.assertEqual(ev19["evicted_id"], "snap_3")
        self.assertFalse(pool.members["snap_3"].active)
        self.assertTrue(pool.members["snap_4"].active)
        self.assertTrue(pool.members["scripted_anchor"].active)
        self.assertTrue(pool.members["s2_anchor"].active)

    def test_cadence_record_and_persistence(self):
        pool = league.LeaguePool(anchor_share=0.25, snapshot_every=200)
        for _ in range(199):
            pool.record_match("scripted_anchor", "win")
        self.assertFalse(pool.should_snapshot())
        pool.record_match("scripted_anchor", "loss")
        self.assertTrue(pool.should_snapshot())
        pool.evaluate_candidate("snap_1", "/tmp/1.pt", eval_wins=10, eval_games=20)
        self.assertFalse(pool.should_snapshot())

        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pool.json")
            pool.save(p)
            loaded = league.LeaguePool.load(p)
            self.assertEqual(loaded.total_matches, 200)
            self.assertEqual([m.opp_id for m in loaded.active_members()], [m.opp_id for m in pool.active_members()])
            self.assertAlmostEqual(loaded.members["scripted_anchor"].win_rate, pool.members["scripted_anchor"].win_rate)

    def test_50_50_anchor_alternation_and_cursor_persistence(self):
        pool = league.LeaguePool(anchor_share=0.25, snapshot_every=250)
        pool.register_s2_anchor("s2_anchor", "/tmp/s2.pt")
        rng = random.Random(123)
        warmup = [pool.sample_opponent(rng=rng).opp_id for _ in range(250)]
        self.assertEqual(warmup, ["scripted_anchor" if i % 2 == 0 else "s2_anchor" for i in range(250)])
        pool.evaluate_candidate("snap_1", "/tmp/1.pt", eval_wins=10, eval_games=20)
        post = [pool.sample_opponent(rng=rng).opp_id for _ in range(800)]
        anc_draws = [x for x in post if x in ("scripted_anchor", "s2_anchor")]
        self.assertEqual(anc_draws, ["scripted_anchor" if i % 2 == 0 else "s2_anchor" for i in range(len(anc_draws))])
        self.assertAlmostEqual(len(anc_draws) / len(post), 0.25, delta=0.04)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pool.json")
            pool.save(p)
            loaded = league.LeaguePool.load(p)
            self.assertEqual(loaded.anchor_cursor, pool.anchor_cursor)
            self.assertEqual(loaded.sample_opponent(rng=random.Random(1)).opp_id, pool.sample_opponent(rng=random.Random(1)).opp_id)


if __name__ == "__main__":
    unittest.main()
