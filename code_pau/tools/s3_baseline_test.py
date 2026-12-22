import json
import os
import tempfile
import unittest

from tools import s3_baseline as sb
from tools.s2_measure import ScriptedLearner


class S3BaselineTest(unittest.TestCase):
    def test_schedule_balanced_seeded(self):
        s1 = sb.build_schedule(50, seed=0)
        s2 = sb.build_schedule(50, seed=0)
        self.assertEqual(s1, s2)
        self.assertEqual(len(s1), 50)
        self.assertEqual(sum(1 for x in s1 if x["anchor_id"] == "scripted_anchor"), 25)
        self.assertEqual(sum(1 for x in s1 if x["anchor_id"] == "s2_anchor"), 25)
        self.assertEqual(sum(1 for x in s1 if x["learner_slot"] == 1), 25)
        self.assertEqual(sum(1 for x in s1 if x["learner_slot"] == 2), 25)
        self.assertNotEqual(s1, sb.build_schedule(50, seed=1))

    def test_summarize_zero_denominator_and_metrics(self):
        rows = [
            {"outcome": "win", "kills_ours": 2, "kills_theirs": 1, "room_transitions": 3, "net_rooms": 3,
             "duration_s": 40.0, "learner_slot": 1, "opp_id": "scripted_anchor"},
            {"outcome": "loss", "kills_ours": 1, "kills_theirs": 2, "room_transitions": 2, "net_rooms": -3,
             "duration_s": 50.0, "learner_slot": 2, "opp_id": "s2_anchor"},
        ]
        out = sb.summarize_rows(rows, 2, 1, sb.build_schedule(2, 0))
        self.assertEqual((out["wins"], out["losses"], out["timeouts"]), (1, 1, 0))
        self.assertAlmostEqual(out["win_rate"], 0.5)
        self.assertAlmostEqual(out["kill_ratio"], 1.0)
        self.assertAlmostEqual(out["kills_per_match"], 1.5)
        self.assertAlmostEqual(out["theirs_kills_per_match"], 1.5)
        self.assertAlmostEqual(out["rooms_per_match"], 2.5)
        self.assertAlmostEqual(out["net_rooms_per_match"], 0.0)
        self.assertAlmostEqual(out["median_match_length_s"], 45.0)
        z = [dict(rows[0], kills_theirs=0)]
        zout = sb.summarize_rows(z, 1, 0, [])
        self.assertIsNone(zout["kill_ratio"])
        self.assertEqual(zout["kill_ratio_reason"], "zero_opponent_kills")

    def test_run_baseline_retries_aborted_and_writes_atomic_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            anchor = os.path.join(td, "s2_anchor.npz")
            with open(anchor, "wb") as fh:
                fh.write(b"fake-anchor")
            out = os.path.join(td, "out")
            calls = []

            def fake_run_one(learner, opp, opp_policy, rng, item, attempt):
                self.assertIsInstance(learner, ScriptedLearner)
                self.assertEqual(opp.opp_id, item["anchor_id"])
                self.assertEqual(rng.choice((1, 2)), item["learner_slot"])
                self.assertEqual(opp.is_anchor, True)
                calls.append((attempt, item["anchor_id"], item["learner_slot"]))
                if attempt == 1:
                    return {"episode_id": attempt, "opp_id": opp.opp_id, "is_anchor": True,
                            "learner_slot": item["learner_slot"], "outcome": "aborted",
                            "kills_ours": 0, "kills_theirs": 0, "room_transitions": 0,
                            "net_rooms": 0, "duration_s": 0.0, "steps": 0, "read_drops": 1,
                            "rebind_ms": 0.0}
                return {"episode_id": attempt, "opp_id": opp.opp_id, "is_anchor": True,
                        "learner_slot": item["learner_slot"], "outcome": "win" if attempt % 2 else "loss",
                        "kills_ours": 2, "kills_theirs": 1, "room_transitions": 2,
                        "net_rooms": 2 if attempt % 2 else -2, "duration_s": 30.0, "steps": 450,
                        "read_drops": 0, "rebind_ms": 0.0}

            res = sb.run_baseline(out, n_matches=50, seed=0, anchor_path=anchor,
                                  git_commit="abc123", run_one=fake_run_one)
            self.assertTrue(res["valid_ok"])
            self.assertEqual(len(calls), 51)
            rows = [json.loads(l) for l in open(os.path.join(out, "eval_matches.jsonl"))]
            self.assertEqual(len(rows), 51)
            self.assertEqual(sum(1 for r in rows if r["outcome"] in ("win", "loss", "timeout")), 50)
            self.assertEqual(rows[0]["outcome"], "aborted")
            self.assertTrue(all(r["eval_type"] == "baseline" and r["candidate_id"] is None
                                and r["prev_id"] is None for r in rows))
            self.assertEqual(rows[1]["valid_index"], 1)
            b = json.load(open(os.path.join(out, "baseline.json")))
            self.assertEqual(b["N_baseline"], 50)
            self.assertEqual(b["valid_n"], 50)
            self.assertEqual(b["aborted_attempts"], 1)
            self.assertEqual(b["exit_rc"], 0)
            self.assertIsNone(b["fault_injected"])
            self.assertEqual(b["learner_slot_counts"], {"1": 25, "2": 25})
            self.assertEqual(b["anchor_counts"], {"scripted_anchor": 25, "s2_anchor": 25})
            self.assertEqual(b["policy"]["id"], "scripted_learner_v1")
            self.assertEqual(b["policy"]["sha256"],
                             "411f1dba9b1cb64812d2e189bbf01d6165126a816eec701646b9b3a4a651634c")
            self.assertIsNone(b["policy"]["weights_sha256"])
            self.assertEqual(b["rows_sha256"], sb.file_sha256(os.path.join(out, "eval_matches.jsonl")))
            self.assertEqual(b["row_start_line"], 1)
            self.assertEqual(b["row_end_line"], 51)
            self.assertEqual(b["config_hash"], sb.canonical_hash(b["config"]))
            self.assertEqual(res["baseline_sha256"], sb.file_sha256(os.path.join(out, "baseline.json")))
            cfg = json.load(open(os.path.join(out, "run_config.json")))
            self.assertEqual(cfg["config_hash"], b["config_hash"])
            self.assertEqual(cfg["s2_anchor"]["sha256"], sb.file_sha256(anchor))

    def test_zero_denominator_baseline_is_invalid_and_fresh_dir_enforced(self):
        with tempfile.TemporaryDirectory() as td:
            anchor = os.path.join(td, "a.npz")
            open(anchor, "wb").write(b"x")
            out = os.path.join(td, "out")

            def no_kills(**kw):
                item = kw["item"]
                return {"episode_id": kw["attempt"], "opp_id": kw["opp"].opp_id, "is_anchor": True,
                        "learner_slot": item["learner_slot"], "outcome": "timeout",
                        "kills_ours": 0, "kills_theirs": 0, "room_transitions": 0,
                        "net_rooms": 0, "duration_s": 90.0, "steps": 100}

            res = sb.run_baseline(out, n_matches=2, seed=0, anchor_path=anchor,
                                  git_commit="g", run_one=no_kills)
            self.assertFalse(res["valid_ok"])
            b = json.load(open(os.path.join(out, "baseline.json")))
            self.assertIsNone(b["kill_ratio"])
            self.assertEqual(b["kill_ratio_reason"], "zero_opponent_kills")
            self.assertEqual(b["exit_rc"], 1)
            with self.assertRaises(SystemExit):
                sb.run_baseline(out, n_matches=2, seed=0, anchor_path=anchor, git_commit="g", run_one=no_kills)


if __name__ == "__main__":
    unittest.main()
