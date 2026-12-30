"""Offline tests for league/train.py: ticks, slack, epsilon, target sync, resume, gates, alarms."""
import copy
import json
import os
import random
import shutil
import tempfile
import unittest
from unittest import mock
import numpy as np

from league import agent, fsm, league, metrics, reset, roll, slots, train
from league.testkit import assert_line_cap


class FakeEnv:
    """Fast deterministic match environment for roll.run_match."""
    def __init__(self, script=None, overrun_once=False):
        self.t = 100.0
        self.script = list(script or [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}])
        self.sent = []
        self.ep_idx = self.step = 0
        self.room = 29
        self.ids = {1: 100001, 2: 100002}
        self.overrun_once = overrun_once

    def reset_episode(self):
        self.ep_idx += 1; self.step = 0; self.room = 29
        self.ids = {1: 100001 + self.ep_idx * 100, 2: 100002 + self.ep_idx * 100}

    def now(self): return self.t

    def sleep(self, sec):
        self.t += sec
        if self.step < len(self.script):
            ev = self.script[self.step]; self.room = ev.get("room", self.room)
            for sl in ev.get("kill_slots", ()): self.ids[sl] += 1
            self.t += ev.get("dt_extra", 0.0)
        self.step += 1

    def read_room(self, prev=None):
        if self.overrun_once:
            self.overrun_once = False; self.t += 0.08
        return self.room

    def read_arrow_owner(self): return 0
    def repin(self, slot, rec): return rec

    def read_fighters(self, bindings=None):
        return {1: {"ok": True, "alive": True, "rec": {"x": 936.7, "y": 192.0, "facing": 1.0, "type": 155, "id": self.ids[1], "addr": 0x1000}},
                2: {"ok": True, "alive": True, "rec": {"x": 1063.0, "y": 192.0, "facing": -1.0, "type": 244, "id": self.ids[2], "addr": 0x2000}}}


class FakeReset:
    def __init__(self, env): self.env = env
    def reset_round(self):
        self.env.reset_episode()
        sx = {1: 936.7, 2: 1063.0}
        dir_of, end_of, end_slot = slots.bind_match_dirs(sx)
        return {"ok": True, "spawn_x": sx, "type_of": {1: 155, 2: 244}, "dir_of": dir_of,
                "end_room_of": end_of, "end_room_slot": end_slot}


def make_baseline(root, wins=4, losses=7, timeouts=39, win_rate=None, kill_ratio=None):
    os.makedirs(root, exist_ok=True)
    anchor = os.path.join(root, "s2_anchor.npz")
    agent.DoubleDQN(seed=101).save(anchor)
    slots_sha = metrics.file_sha256(os.path.join(os.path.dirname(train.__file__), "slots.py"))
    rows = []
    for i in range(wins + losses + timeouts):
        if i < wins: out, dur, ko, kt = "win", 60.0, 3, 3
        elif i < wins + losses: out, dur, ko, kt = "loss", 60.0, 3, 3
        else: out, dur, ko, kt = "timeout", 90.0, 3, 4
        rows.append({"episode_id": i + 1, "opp_id": "s2_anchor", "is_anchor": True, "learner_slot": 1 + (i % 2),
                     "outcome": out, "kills_ours": ko, "kills_theirs": kt, "room_transitions": 2 if out != "timeout" else 3,
                     "net_rooms": 0, "duration_s": dur, "steps": 10, "eval_type": "baseline",
                     "candidate_id": None, "prev_id": None})
    rp = os.path.join(root, "eval_matches.jsonl")
    with open(rp, "w") as fh:
        for r in rows: fh.write(json.dumps(r) + "\n")
    rows_sha = metrics.file_sha256(rp)
    summary = metrics.summarize_slice(rows)
    wr = win_rate if win_rate is not None else summary["win_rate"]
    kr = kill_ratio if kill_ratio is not None else summary["kill_ratio"]
    base = {
        "schema_version": 1, "created_at": "2026-12-17T00:00:00Z", "started_at": "2026-12-16T23:00:00Z",
        "finished_at": "2026-12-17T00:00:00Z", "git_commit": "baselinecommit", "pid": 1,
        "N_baseline": 50, "valid_n": 50, "aborted_attempts": 0, "wins": wins, "losses": losses,
        "timeouts": timeouts, "win_rate": wr, "timeout_rate": timeouts / 50.0, "kill_ratio": kr,
        "kills_per_match": summary["kills_per_match"], "theirs_kills_per_match": summary["theirs_kills_per_match"],
        "rooms_per_match": summary["rooms_per_match"], "net_rooms_per_match": summary["net_rooms_per_match"],
        "median_match_length_s": summary["median_match_length_s"],
        "policy": {"id": "scripted_learner_v1", "sha256": "411f1dba9b1cb64812d2e189bbf01d6165126a816eec701646b9b3a4a651634c",
                   "step_start": 1, "weights_sha256": None},
        "anchors": {"scripted_anchor": {"kind": "scripted", "slots_sha256": slots_sha, "count": 25},
                    "s2_anchor": {"kind": "snapshot", "path": anchor, "sha256": metrics.file_sha256(anchor), "count": 25}},
        "learner_slot_counts": {"1": 25, "2": 25}, "seed": 0, "config_hash": "abc",
        "rows_file": "eval_matches.jsonl", "rows_sha256": rows_sha, "row_start_line": 1, "row_end_line": 50,
        "exit_rc": 0, "fault_injected": None,
    }
    bp = os.path.join(root, "baseline.json")
    metrics.atomic_json(bp, base)
    return bp


def make_trainer(tmp, target=1, fault_at=None, env=None, baseline=None, git_commit="testcommit", **kwargs):
    env = env or FakeEnv()
    disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent.append(list(cmds)))
    out = os.path.join(tmp, "run")
    bp = baseline or os.path.join(tmp, "base", "baseline.json")
    tr = train.Trainer(out, baseline_path=bp, baseline_sha=metrics.file_sha256(bp),
                       git_commit=git_commit, matches_target=target, env=env, reset_sess=FakeReset(env),
                       dispatcher=disp, fault_at=fault_at, **kwargs)
    return tr, env


def fill_replay(buf, n=70, ep=900):
    rng = np.random.default_rng(3)
    for i in range(n):
        obs = rng.normal(0, 0.1, size=agent.OBS_DIM).astype(np.float32)
        buf.push(ep, i, 29, obs, i % agent.N_ACTIONS, 0.01, obs, i == n - 1, 1, "scripted_anchor")


def valid_rec(i, outcome="win", ko=3, kt=1, rooms=2, anchor=True, opp=None):
    return {"global_match": i, "opp_id": opp or ("scripted_anchor" if anchor else "snap_a"), "is_anchor": anchor,
            "outcome": outcome, "kills_ours": ko, "kills_theirs": kt, "room_transitions": rooms, "net_rooms": 0,
            "duration_s": 40.0, "train_skips": 0, "train_opportunities": 10, "train_delta": 1, "replay_ready": True}


class TrainTest(unittest.TestCase):
    def test_v11_timeout_fires_without_freezing_candidate_evaluation(self):
        for v11 in (False, True):
            with self.subTest(v11=v11), tempfile.TemporaryDirectory() as td:
                make_baseline(os.path.join(td, 'base'))
                path = os.path.join(td, 'v10.npz')
                agent.DoubleDQN(seed=17).save(path)
                with mock.patch.object(train, 'V10_PATH', path), mock.patch.object(train, 'V10_SHA', metrics.file_sha256(path)):
                    tr, _ = make_trainer(td, target=1000, v11=v11)
                for n in (100, 200, 300):
                    tr.valid_n = n
                    tr.matches.extend(valid_rec(i, 'timeout', opp=('scripted_anchor', 's2_anchor')[i%2]) for i in range(n-100, n))
                    tr._update_alarms()
                    self.assertTrue(tr.tracker.state['timeouts']['active'])
                    self.assertEqual(tr.state['freeze_promotion'], not v11)
                    if n == 200:
                        tr.pool.total_matches = 250
                        self.assertEqual(tr.pool.should_snapshot() and not tr.state['freeze_promotion'], v11)
                alarm, = [e for e in metrics.load_match_records(tr.alarms_path) if e['alarm'] == 'timeouts']
                self.assertEqual((alarm['event'], alarm['threshold']), ('fire', .85))
                self.assertIn(alarm, tr.state['alarms_first_500'])
                self.assertEqual(tr.tracker.timeout_threshold, .30)
                self.assertEqual(alarm['consequence'], 'diagnostic_only' if v11 else metrics.ALARM_CONSEQUENCES['timeouts'])

    def test_v11_weights_only_resume_and_alarms(self):
        with tempfile.TemporaryDirectory() as td:
            make_baseline(os.path.join(td, 'base'))
            path = os.path.join(td, 'v10.npz')
            source = agent.DoubleDQN(seed=17)
            source.params[0][0].fill(.012); source._m[0][0].fill(5); source.train_steps = 123
            source.save(path)
            with mock.patch.object(train, 'V10_PATH', path), mock.patch.object(train, 'V10_SHA', metrics.file_sha256(path)):
                with self.assertRaises(train.ConfigError): make_trainer(td, target=999, v11=True)
                tr, _ = make_trainer(td, target=1000, v11=True)
                self.assertEqual(tr.cfg['r_kill'], .1)
                self.assertEqual(tr.cfg['terminal'], {'win': 10, 'loss': -1, 'timeout': -1})
                self.assertEqual(tr.cfg['initial_learner_sha256'], agent.learner_hash(tr.learner))
                self.assertEqual((tr.valid_n, tr.learner.train_steps, len(tr.replay)), (0, 0, 0))
                for i, layer in enumerate(source.params):
                    for j, p in enumerate(layer):
                        np.testing.assert_array_equal(tr.learner.params[i][j], p)
                        np.testing.assert_array_equal(tr.learner.target_params[i][j], p)
                        for opt in (tr.learner._m, tr.learner._v): self.assertFalse(opt[i][j].any())
                tr.learner.params[0][0].fill(.01); tr._match_once()
                resumed, _ = make_trainer(td, target=1000, v11=True)
                self.assertEqual(agent.learner_hash(resumed.learner), agent.learner_hash(tr.learner))
                self.assertEqual((resumed.valid_n, len(resumed.replay)), (1, len(tr.replay)))
                with self.assertRaises(train.ConfigError): make_trainer(td, target=1000)
                tr.valid_n = 100; tr.matches = [dict(valid_rec(i), q_mean=9.) for i in range(100)]
                tr.state['alarms_first_500'] = [{'event':'fire'}]; tr._early_check()
                self.assertTrue(tr.state['alarms_first_500'])
                with open(tr.log_path) as f: self.assertIn("['abs_q_mean_gt_5', 'first_500_alarm']", f.read())
                with open(path, 'ab') as f: f.write(b'bad')
                with self.assertRaises(train.IntegrityError): make_trainer(td, target=1000, v11=True)

    def test_line_cap_all_eight_modules(self):
        for mod in (agent, fsm, league, metrics, reset, roll, slots, train):
            assert_line_cap(self, mod)

    def test_epsilon_schedule_and_clamp(self):
        self.assertAlmostEqual(metrics.epsilon_for(0), 0.20)
        self.assertAlmostEqual(metrics.epsilon_for(999), 0.05)
        self.assertAlmostEqual(metrics.epsilon_for(1000), 0.05)
        self.assertAlmostEqual(metrics.epsilon_for(2500), 0.05)
        self.assertAlmostEqual(metrics.epsilon_for(999 // 2), 0.20 - 0.15 * (499 / 999.0), places=6)

    def test_baseline_replay_and_gate_last100_and_zero_denominator(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            base = metrics.load_baseline(bp)
            rows = metrics.load_match_records(os.path.join(os.path.dirname(bp), "eval_matches.jsonl"))
            summ = metrics.summarize_slice(rows)
            self.assertAlmostEqual(summ["win_rate"], base["win_rate"], places=4)
            self.assertAlmostEqual(summ["kill_ratio"], base["kill_ratio"], places=4)
            # 50 old anchor losses age out; last 100 anchors win (stronger than baseline)
            matches = [valid_rec(i, "loss", 0, 4) for i in range(50)]
            matches += [valid_rec(i, "win", 3, 3, anchor=False, opp="snap_a") for i in range(50, 950)]
            matches += [valid_rec(i, "win", 4, 1) for i in range(950, 1050)]
            g = metrics.s3_gate(matches, base, [], True, valid_target=1000, n_boot=500)
            self.assertEqual(g["valid_training_matches"], len(matches))
            self.assertTrue(g["gates"]["anchor_last100_complete"])
            self.assertAlmostEqual(g["metrics"]["win_rate"], 1.0)
            self.assertTrue(g["gates"]["win_rate_ci95_above_0"])
            self.assertTrue(g["gates"]["kill_ratio_ci95_above_0"])
            self.assertTrue(g["PASS"], g["gates"])
            self.assertEqual(g["anchor_last100_global_matches"][0], 950)
            # aborted rows never count
            with_aborts = matches + [{"outcome": "aborted", "is_anchor": True, "kills_ours": 0, "kills_theirs": 0,
                                      "room_transitions": 0, "net_rooms": 0, "duration_s": 0.0} for _ in range(9)]
            g2 = metrics.s3_gate(with_aborts, base, [], True, valid_target=1000, n_boot=200)
            self.assertEqual(g2["valid_training_matches"], 1050)
            self.assertEqual(g2["aborted_n"], 9)
            # zero opponent kills in the last-100 sample -> kill_ratio null, gate false, no exception
            zero = [dict(r, kills_ours=4, kills_theirs=0) for r in matches[-100:]]
            gz = metrics.s3_gate(matches[:-100] + zero, base, [], True, valid_target=1000, n_boot=200)
            self.assertIsNone(gz["metrics"]["kill_ratio"])
            self.assertEqual(gz["metrics"]["kill_ratio_reason"], "zero_opponent_kills")
            self.assertFalse(gz["gates"]["kill_ratio_ci95_above_0"])
            self.assertFalse(gz["PASS"])

    def test_run_rows_config_hashes_transitions_and_resume_rebuild(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=2, baseline=bp)
            tr._log_path = tr.log_path
            res = tr.run()
            self.assertEqual(res["valid_training_matches"], 2)
            self.assertEqual(res["commit_seq"], 2)
            cfg = json.load(open(os.path.join(tr.out, "run_config.json")))
            for k in ("baseline_path", "baseline_sha256", "initial_learner_sha256", "code_sha256", "config_hash",
                      "step_hz", "T_max", "gamma", "anchor_share", "snapshot_every", "K_eval", "output_dir_contract"):
                self.assertIn(k, cfg)
            self.assertEqual(cfg["config_hash"], metrics.canonical_hash({k: v for k, v in cfg.items() if k != "config_hash"}))
            self.assertNotEqual(cfg["initial_learner_sha256"], tr.baseline["policy"]["sha256"])
            rows = metrics.load_match_records(os.path.join(tr.out, "matches.jsonl"))
            self.assertEqual(len(rows), 2)
            for k in ("global_match", "eps", "train_steps_start", "train_steps_end", "train_delta", "train_skips",
                      "train_opportunities", "tick_overruns", "mean_tick_ms", "max_tick_ms", "opp_sha256", "config_hash"):
                self.assertIn(k, rows[0])
            st = json.load(open(os.path.join(tr.out, "runner_state.json")))
            self.assertEqual(st["commit_seq"], 2); self.assertEqual(st["valid_n"], 2)
            self.assertEqual(len(st["transitions"]), 2)
            self.assertEqual(st["first_checkpoint_sha256"], st["checkpoint_sha256"])
            self.assertEqual(metrics.file_sha256(os.path.join(tr.out, st["checkpoint_path"])), st["checkpoint_sha256"])
            self.assertEqual(tr.pool.snapshot_every, train.SNAPSHOT_EVERY)
            expected = agent.ReplayBuffer(capacity=train.REPLAY_CAP)
            for it in st["transitions"]:
                for row in agent.read_transitions(os.path.join(tr.out, it["path"])): expected.push(*row)
            self.assertEqual(len(expected), st["replay_size"])
            self.assertEqual(len(tr.replay), len(expected))
            self.assertTrue(np.array_equal(tr.replay.obs[:len(expected)], expected.obs[:len(expected)]))
            # resume rebuild is deterministic and adds no rows
            rows_before = open(os.path.join(tr.out, "matches.jsonl"), "rb").read()
            tr2, env2 = make_trainer(td, target=2, baseline=bp, env=FakeEnv())
            self.assertEqual(tr2.state["commit_seq"], 2); self.assertEqual(tr2.valid_n, 2)
            self.assertEqual(len(tr2.replay), len(expected))
            self.assertTrue(np.array_equal(tr2.replay.obs[:len(expected)], expected.obs[:len(expected)]))
            self.assertEqual(tr2.state["resume_count"], 2)
            self.assertEqual(open(os.path.join(tr.out, "matches.jsonl"), "rb").read(), rows_before)
            # summary recompute from logs agrees on gates/metrics
            rec = metrics.summarize_run(tr.out)
            self.assertEqual(rec["gates"], res["gates"])
            self.assertEqual(rec["PASS"], res["PASS"])
            self.assertIn("kill_ratio_reason", rec["metrics"])

    def test_tick_absolute_deadline_overrun_and_slack_policy(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            # normal 15 Hz ticks: absolute grid, no drift
            env = FakeEnv(); tr, _ = make_trainer(td, target=1, baseline=bp, env=env)
            times = []
            orig = tr._tick_fn
            def rec_tick(st):
                tick = orig(st)
                def wrapped(t_start, deadline, step_dt, replay):
                    times.append((t_start, deadline)); return tick(t_start, deadline, step_dt, replay)
                return wrapped
            tr._tick_fn = rec_tick
            tr._match_once()
            row = tr.matches[0]
            self.assertEqual(row["tick_overruns"], 0)
            for a, b in zip(times, times[1:]): self.assertAlmostEqual(b[1] - a[1], 1.0 / 15.0, places=6)
            self.assertGreaterEqual(row["mean_tick_ms"], 0.0)
            # overrun tick is counted (read costs > 66.7ms), still at most one step per tick
            with tempfile.TemporaryDirectory() as td2:
                bp2 = make_baseline(os.path.join(td2, "base"))
                env2 = FakeEnv(overrun_once=True); tr2, _ = make_trainer(td2, target=1, baseline=bp2, env=env2)
                fill_replay(tr2.replay, 70)
                calls = []
                def step2(replay, batch_size=64, rng=None):
                    tr2.learner.train_steps += 1; calls.append(1); return {"loss": 0.1}
                tr2.learner.train_step = step2
                tr2._match_once()
                r2 = tr2.matches[0]
                self.assertGreaterEqual(r2["tick_overruns"], 1)
                self.assertEqual(r2["train_delta"], len(calls))
                self.assertLessEqual(r2["train_delta"], len(times))
                self.assertEqual(r2["train_opportunities"], 5)
                self.assertEqual(r2["train_skips"], 1)
            # slack: huge estimator -> all eligible ticks skipped, no burst catch-up, gate starved
            with tempfile.TemporaryDirectory() as td3:
                bp3 = make_baseline(os.path.join(td3, "base"))
                tr3, _ = make_trainer(td3, target=1, baseline=bp3, env=FakeEnv())
                fill_replay(tr3.replay, 70)
                tr3.last10 = [1e6]
                calls = []
                def step3(replay, batch_size=64, rng=None):
                    tr3.learner.train_steps += 1; calls.append(1); return {"loss": 0.1}
                tr3.learner.train_step = step3
                tr3._match_once()
                r3 = tr3.matches[0]
                self.assertEqual(calls, [])
                self.assertEqual(r3["train_skips"], 4); self.assertEqual(r3["train_opportunities"], 4)
                self.assertEqual(r3["train_delta"], 0)
                g = metrics.s3_gate([r3] * 1000, tr3.baseline, [], True, valid_target=1000, n_boot=50)
                self.assertFalse(g["gates"]["training_not_starved"])
                # estimator default 50 ms + slack ~66 ms -> one step per tick, then drop estimator -> skip
                tr3.last10 = []
                tr3._match_once()
                r4 = tr3.matches[1]
                self.assertEqual(len(calls), r4["train_delta"])
                self.assertEqual(r4["train_delta"], r4["train_opportunities"])
                self.assertEqual(r4["train_skips"], 0)

    def test_target_sync_adam_restore_and_epsilon_continuity(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=1, baseline=bp)
            fill_replay(tr.replay, 70)
            tr.learner.train_steps = 4999
            st = {"ticks": 0, "tick_sum": 0.0, "max_tick_ms": 0.0, "tick_overruns": 0, "train_opportunities": 0,
                  "train_skips": 0, "train_steps": 0, "train_ms": [], "losses": [], "est_ms": None, "slack_ms": None}
            tr._tick_fn(st)(tr.env.now(), tr.env.now() + 1.0 / 15.0, 1.0 / 15.0, tr.replay)
            self.assertEqual(tr.learner.train_steps, 5000)
            for (ow, _), (tw, _) in zip(tr.learner.params, tr.learner.target_params): self.assertTrue(np.array_equal(ow, tw))
            trs = [(int(tr.replay.episode_id[i]), int(tr.replay.step_idx[i]), int(tr.replay.room_id[i]), tr.replay.obs[i].copy(),
                    int(tr.replay.action[i]), float(tr.replay.reward[i]), tr.replay.next_obs[i].copy(), bool(tr.replay.done[i]),
                    int(tr.replay.slot[i]), tr.replay.opp_id[i]) for i in range(len(tr.replay))]
            tr._pending_transition = (1, trs)
            tr._commit()
            st_disk = json.load(open(os.path.join(tr.out, "runner_state.json")))
            self.assertEqual(st_disk["train_steps"], 5000)
            saved_params = [a.copy() for layer in tr.learner.params for a in layer]
            saved_target = [a.copy() for layer in tr.learner.target_params for a in layer]
            saved_m = [a.copy() for layer in tr.learner._m for a in layer]
            saved_v = [a.copy() for layer in tr.learner._v for a in layer]
            # resume restores train_steps, online/target, Adam exactly and continues after sync at 5001
            tr2, _ = make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(tr2.learner.train_steps, 5000)
            self.assertTrue(all(np.array_equal(a, b) for a, b in zip(saved_params, [a for l in tr2.learner.params for a in l])))
            self.assertTrue(all(np.array_equal(a, b) for a, b in zip(saved_target, [a for l in tr2.learner.target_params for a in l])))
            self.assertTrue(all(np.array_equal(a, b) for a, b in zip(saved_m, [a for l in tr2.learner._m for a in l])))
            self.assertTrue(all(np.array_equal(a, b) for a, b in zip(saved_v, [a for l in tr2.learner._v for a in l])))
            st2 = {"ticks": 0, "tick_sum": 0.0, "max_tick_ms": 0.0, "tick_overruns": 0, "train_opportunities": 0,
                   "train_skips": 0, "train_steps": 0, "train_ms": [], "losses": [], "est_ms": None, "slack_ms": None}
            tr2._tick_fn(st2)(tr2.env.now(), tr2.env.now() + 1.0 / 15.0, 1.0 / 15.0, tr2.replay)
            self.assertEqual(tr2.learner.train_steps, 5001)
            self.assertTrue(np.array_equal(tr2.learner.target_params[0][0], saved_target[0]))
            self.assertFalse(np.array_equal(tr2.learner.params[0][0], saved_params[0]))
            # epsilon schedule indexed by global valid_n and continuous on resume
            tr2.valid_n = 1
            tr2._commit()
            tr3, _ = make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(tr3.state["epsilon_index"], 1)
            self.assertAlmostEqual(metrics.epsilon_for(tr3.valid_n), metrics.epsilon_for(1))

    def test_all_crash_points_rollback_and_resume(self):
        for point in ("jsonl_fsync", "transition", "checkpoint", "pool"):
            with tempfile.TemporaryDirectory() as td:
                bp = make_baseline(os.path.join(td, "base"))
                tr, env = make_trainer(td, target=2, baseline=bp)
                tr._match_once()
                self.assertEqual(tr.state["commit_seq"], 1)
                rows_n1 = len(open(os.path.join(tr.out, "matches.jsonl")).readlines())
                tr.fault_at = point
                with self.assertRaises(RuntimeError):
                    tr._match_once()
                st_pre = json.load(open(os.path.join(tr.out, "runner_state.json")))
                self.assertEqual(st_pre["commit_seq"], 1); self.assertEqual(st_pre["valid_n"], 1)
                tr2, _ = make_trainer(td, target=2, baseline=bp, env=FakeEnv())
                st = json.load(open(os.path.join(tr2.out, "runner_state.json")))
                self.assertEqual(st["commit_seq"], 1); self.assertEqual(st["valid_n"], 1)
                self.assertEqual(len(open(os.path.join(tr2.out, "matches.jsonl")).readlines()), rows_n1)
                self.assertEqual(len(st["transitions"]), 1)
                self.assertEqual(sorted(os.listdir(os.path.join(tr2.out, "transitions"))), [os.path.basename(st["transitions"][0]["path"])])
                cks = [n for n in os.listdir(os.path.join(tr2.out, "checkpoints")) if n.startswith("s")]
                self.assertEqual(cks, [os.path.basename(st["checkpoint_path"])])
                self.assertEqual(len(tr2.replay), st["replay_size"])
                res = tr2.run()
                self.assertEqual(res["valid_training_matches"], 2)
                self.assertEqual(len(open(os.path.join(tr2.out, "matches.jsonl")).readlines()), 2)
        # after state replace: new commit is durable, no duplicate on resume
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=2, baseline=bp)
            tr._match_once(); tr.fault_at = "state_replace"
            with self.assertRaises(RuntimeError): tr._match_once()
            st = json.load(open(os.path.join(tr.out, "runner_state.json")))
            self.assertEqual(st["commit_seq"], 2); self.assertEqual(st["valid_n"], 2)
            tr2, _ = make_trainer(td, target=2, baseline=bp, env=FakeEnv())
            self.assertEqual(tr2.state["commit_seq"], 2); self.assertEqual(tr2.valid_n, 2)
            res = tr2.run(); self.assertEqual(res["valid_training_matches"], 2)
            self.assertEqual(len(open(os.path.join(tr2.out, "matches.jsonl")).readlines()), 2)
        # interrupted K=20 candidate eval is redone from its start; no duplicate eval rows
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=2, baseline=bp)
            tr.pool.last_snapshot_match = -249
            tr.fault_at = "mid_eval"
            with self.assertRaises(RuntimeError): tr.run()
            st = json.load(open(os.path.join(tr.out, "runner_state.json")))
            self.assertEqual(st["commit_seq"], 1); self.assertEqual(st["valid_n"], 1)
            self.assertEqual(len(metrics.load_match_records(os.path.join(tr.out, "eval_matches.jsonl"))), 10)
            tr2, _ = make_trainer(td, target=2, baseline=bp, env=FakeEnv())
            res = tr2.run()
            ev = metrics.load_match_records(os.path.join(tr2.out, "eval_matches.jsonl"))
            self.assertEqual(len(ev), 20)
            self.assertEqual(len({r["candidate_id"] for r in ev}), 1)
            self.assertEqual(res["valid_training_matches"], 2)
            self.assertEqual(len(json.load(open(os.path.join(tr2.out, "runner_state.json")))["transitions"]), 2)
            self.assertEqual(len(tr2.pool.history), 1)

    def test_fail_fast_corruption_never_appends_rows(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=1, baseline=bp)
            tr.run()
            out = tr.out
            rows_before = open(os.path.join(out, "matches.jsonl"), "rb").read()
            resume_before = open(os.path.join(out, "resume.jsonl"), "rb").read()
            cfg_path = os.path.join(out, "run_config.json")
            st_path = os.path.join(out, "runner_state.json")
            st = json.load(open(st_path))
            cp = os.path.join(out, st["checkpoint_path"])
            cp_bytes = open(cp, "rb").read()
            # config hash mismatch
            cfg = json.load(open(cfg_path)); cfg["config_hash"] = "0" * 64; metrics.atomic_json(cfg_path, cfg)
            with self.assertRaises(train.ConfigError):
                make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(open(os.path.join(out, "matches.jsonl"), "rb").read(), rows_before)
            self.assertEqual(open(os.path.join(out, "resume.jsonl"), "rb").read(), resume_before)
            # restore config, corrupt checkpoint
            cfg["config_hash"] = tr.cfg["config_hash"]; metrics.atomic_json(cfg_path, cfg)
            open(cp, "wb").write(b"corrupt")
            with self.assertRaises(train.IntegrityError):
                make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(open(os.path.join(out, "matches.jsonl"), "rb").read(), rows_before)
            self.assertEqual(open(os.path.join(out, "resume.jsonl"), "rb").read(), resume_before)
            open(cp, "wb").write(cp_bytes)
            # replay mismatch (tamper state counter; hashes of files still valid)
            st2 = copy.deepcopy(st); st2["replay_size"] = st["replay_size"] + 3; metrics.atomic_json(st_path, st2)
            with self.assertRaises(train.IntegrityError):
                make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(open(os.path.join(out, "matches.jsonl"), "rb").read(), rows_before)
            self.assertEqual(open(os.path.join(out, "resume.jsonl"), "rb").read(), resume_before)
            metrics.atomic_json(st_path, st)
            # missing state
            os.remove(st_path)
            with self.assertRaises(train.IntegrityError):
                make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(open(os.path.join(out, "matches.jsonl"), "rb").read(), rows_before)
            self.assertEqual(open(os.path.join(out, "resume.jsonl"), "rb").read(), resume_before)
            # corrupt state JSON
            open(st_path, "w").write("{not-json")
            with self.assertRaises(Exception):
                make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            self.assertEqual(open(os.path.join(out, "resume.jsonl"), "rb").read(), resume_before)

    def test_alarm3_firing_silent_control_consequences_and_clearing(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            bl = tr.tracker.baseline
            self.assertEqual(bl, train.metrics.load_baseline(bp) and
                             {"win_rate": tr.baseline["win_rate"], "kills_per_match": tr.baseline["kills_per_match"],
                              "rooms_per_match": tr.baseline["rooms_per_match"]})
            # Alarm #3 fires when anchor win rate holds but kills/rooms collapse >30%
            bad = [valid_rec(i, "win", ko=1, kt=1, rooms=2) for i in range(50)]
            ev_bad = metrics.evaluate_alarms(bad, baseline=bl, window=100, min_anchor_n=50)
            self.assertTrue(ev_bad["kills_or_rooms_collapse"]["triggered"])
            silent = [valid_rec(i, "win", ko=3, kt=2, rooms=3) for i in range(50)]
            ev_ok = metrics.evaluate_alarms(silent, baseline=bl, window=100, min_anchor_n=50)
            self.assertFalse(ev_ok["kills_or_rooms_collapse"]["triggered"])
            # all four alarms fire strictly from window 3+; windows 1..2 use 0.85 timeout and log-only Alarm #3
            recs = []
            for i in range(100):
                if i < 8: recs.append(valid_rec(i, "win", ko=0, kt=0, rooms=0, opp="snap_x"))
                elif i < 60: recs.append(valid_rec(i, "loss", ko=0, kt=0, rooms=0, opp="snap_x"))
                else: recs.append(valid_rec(i, "timeout", ko=0, kt=0, rooms=0, opp="snap_x"))
            st1 = tr.tracker.update(3, recs)
            self.assertTrue(all(st1[n]["active"] for n in metrics.ALARM_NAMES))
            tr._apply_consequences(st1, 3)
            s = tr.state
            self.assertTrue(s["freeze_promotion"]); self.assertTrue(s["mutual_pacifism_active"])
            self.assertEqual(tr.pool.anchor_share, 1.0); self.assertEqual(s["unreportable_windows"], [3])
            self.assertTrue(s["regression_active"]); self.assertEqual(s["regression_windows"], [3])
            self.assertTrue(s["pool_collapse_active"]); self.assertEqual(s["baseline_seq"], 1)
            self.assertEqual(s["baseline_segments"][0]["baseline_seq"], 1)
            self.assertTrue(s["rebaseline_pending"])
            metrics.emit_alarm_events(s, tr.tracker, tr.alarms_path, 300, 3)
            # one clean window: still active, clear pending both windows
            clean = [valid_rec(i, "win", ko=3, kt=2, rooms=3, anchor=i % 2 == 0, opp=f"opp_{i % 5}") for i in range(100)]
            st2 = tr.tracker.update(4, clean)
            self.assertTrue(any(st2[n]["active"] for n in metrics.ALARM_NAMES))
            tr._apply_consequences(st2, 4)
            self.assertTrue(tr.state["freeze_promotion"])
            clean2 = [valid_rec(i + 100, "win", ko=3, kt=2, rooms=3, anchor=i % 2 == 0, opp=f"opp_{i % 5}") for i in range(100)]
            st3 = tr.tracker.update(5, clean2)
            self.assertFalse(any(st3[n]["active"] for n in metrics.ALARM_NAMES))
            tr._apply_consequences(st3, 5)
            self.assertFalse(tr.state["freeze_promotion"]); self.assertFalse(tr.state["mutual_pacifism_active"])
            self.assertFalse(tr.state["regression_active"]); self.assertFalse(tr.state["pool_collapse_active"])
            self.assertEqual(tr.pool.anchor_share, 0.50)
            metrics.emit_alarm_events(tr.state, tr.tracker, tr.alarms_path, 500, 5)
            events = metrics.load_match_records(tr.alarms_path)
            fires = [e for e in events if e["event"] == "fire"]
            clears = [e for e in events if e["event"] == "clear"]
            self.assertEqual(len(fires), 4); self.assertEqual(len(clears), 4)
            for e in clears: self.assertEqual(len(e["clearing_windows"]), 2)
            # C2 windows 1..2: 0.84 timeouts + Alarm #3 collapse -> no freeze_promotion across snapshot_every=250, log_only written
            tr_w, _ = make_trainer(td, target=1, baseline=bp)
            for wid in (1, 2):
                w = [valid_rec((wid - 1) * 100 + i + 1, "timeout" if i < 84 else "win", ko=2, kt=2, rooms=1, anchor=True,
                               opp=("scripted_anchor" if i % 2 == 0 else "s2_anchor")) for i in range(100)]
                for r in w: metrics.append_fsync(tr_w.matches_path, r); tr_w.matches.append(r)
                tr_w.valid_n = tr_w.global_match = wid * 100; tr_w.state["valid_n"] = tr_w.state["global_match"] = wid * 100
                tr_w._update_alarms()
                self.assertFalse(tr_w.state["freeze_promotion"])
                self.assertFalse(tr_w.state["regression_active"])
            tr_w.pool.total_matches = 250
            self.assertTrue(tr_w.pool.should_snapshot() and not tr_w.state["freeze_promotion"])
            self.assertEqual(tr_w.state["alarms_first_500"], [])
            al = metrics.load_match_records(tr_w.alarms_path)
            self.assertEqual([e["event"] for e in al], ["log_only", "log_only"])
            tr_w._commit()
            summ_w = metrics.summarize_run(tr_w.out)
            self.assertTrue(summ_w["gates"]["run_integrity"])
            self.assertEqual(summ_w["config"]["n_step"], 15)
            # mutual-pacifism-only consequence restores pre state after clearing
            tr.state["mutual_pacifism_active"] = False; tr.state["unreportable_windows"] = []
            tr.pool.anchor_share = 0.25
            tr._apply_consequences({"timeouts": {"active": False}, "mutual_pacifism": {"active": True},
                                    "kills_or_rooms_collapse": {"active": False}, "pool_collapse": {"active": False}}, 4)
            self.assertEqual(tr.pool.anchor_share, 1.0); self.assertEqual(tr.state["unreportable_windows"], [4])
            tr._apply_consequences({"timeouts": {"active": False}, "mutual_pacifism": {"active": False},
                                    "kills_or_rooms_collapse": {"active": False}, "pool_collapse": {"active": False}}, 5)
            self.assertEqual(tr.pool.anchor_share, 0.25); self.assertFalse(tr.state["mutual_pacifism_active"])
            # baseline missing/zero invalid blocks S3 start
            zero_bp = make_baseline(os.path.join(td, "zero"), kill_ratio=None)
            b = json.load(open(zero_bp)); b["kill_ratio"] = None; metrics.atomic_json(zero_bp, b)
            with self.assertRaises(train.ConfigError):
                train.Trainer(os.path.join(td, "run_zero"), baseline_path=zero_bp, baseline_sha=metrics.file_sha256(zero_bp), git_commit="x",
                              matches_target=1, env=FakeEnv(), reset_sess=FakeReset(FakeEnv()),
                              dispatcher=slots.SlotDispatcher(pid=1, send_fn=lambda c: None))


    def test_alarm_tracker_persists_fires_and_clearing_across_resume(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            recs = [valid_rec(i + 1, "timeout", ko=1, kt=1, rooms=1, anchor=False, opp=f"opp_{i % 5}") for i in range(100)]
            for r in recs:
                metrics.append_fsync(tr.matches_path, r); tr.matches.append(r)
            tr.valid_n = tr.global_match = 100; tr.state["valid_n"] = tr.state["global_match"] = 100
            tr._update_alarms()
            self.assertTrue(tr.tracker.state["timeouts"]["active"])
            self.assertEqual(len(tr.tracker.state["timeouts"]["fires"]), 1)
            self.assertEqual(tr.state["alarm_tracker"], tr.tracker.to_dict())
            tr._commit()
            st = json.load(open(os.path.join(tr.out, "runner_state.json")))
            self.assertTrue(st["alarm_tracker"]["state"]["timeouts"]["active"])
            self.assertEqual(len(st["alarm_tracker"]["state"]["timeouts"]["fires"]), 1)
            # resume restores fired/active tracker exactly
            tr2, _ = make_trainer(td, target=1, baseline=bp)
            self.assertTrue(tr2.tracker.state["timeouts"]["active"])
            self.assertEqual(tr2.tracker.to_dict(), st["alarm_tracker"])
            self.assertEqual(len(metrics.load_match_records(tr2.alarms_path)), 1)
            # one clean window: still active, pending clear saved across resume
            clean = [valid_rec(101 + i, "win", ko=3, kt=2, rooms=3, anchor=False, opp=f"opp_{i % 5}") for i in range(100)]
            for r in clean:
                metrics.append_fsync(tr2.matches_path, r); tr2.matches.append(r)
            tr2.valid_n = tr2.global_match = 200; tr2.state["valid_n"] = tr2.state["global_match"] = 200
            tr2._update_alarms()
            self.assertTrue(tr2.tracker.state["timeouts"]["active"])
            self.assertEqual(tr2.tracker.state["timeouts"]["clean_streak"], 1)
            self.assertEqual(len(tr2.tracker.state["timeouts"]["pending_clears"]), 1)
            self.assertEqual(tr2.state["alarm_tracker"], tr2.tracker.to_dict())
            tr2._commit()
            tr3, _ = make_trainer(td, target=1, baseline=bp)
            self.assertTrue(tr3.tracker.state["timeouts"]["active"])
            self.assertEqual(tr3.tracker.state["timeouts"]["clean_streak"], 1)
            self.assertEqual(len(tr3.tracker.state["timeouts"]["pending_clears"]), 1)
            # second clean window clears and emits the clear with both clearing windows
            clean2 = [valid_rec(201 + i, "win", ko=3, kt=2, rooms=3, anchor=False, opp=f"opp_{i % 5}") for i in range(100)]
            for r in clean2:
                metrics.append_fsync(tr3.matches_path, r); tr3.matches.append(r)
            tr3.valid_n = tr3.global_match = 300; tr3.state["valid_n"] = tr3.state["global_match"] = 300
            tr3._update_alarms()
            self.assertFalse(tr3.tracker.state["timeouts"]["active"])
            fires = tr3.tracker.state["timeouts"]["fires"]
            self.assertEqual(len(fires), 1); self.assertEqual(len(fires[0]["cleared_by"]), 2)
            self.assertEqual(tr3.state["alarm_tracker"], tr3.tracker.to_dict())
            tr3._commit()
            ev = metrics.load_match_records(tr3.alarms_path)
            self.assertEqual([e["event"] for e in ev], ["fire", "clear"])
            self.assertEqual(len(ev[1]["clearing_windows"]), 2)

    def test_config_derived_learner_frozen_and_initial_hash(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base")); tr, _ = make_trainer(td, target=1, baseline=bp)
            cfg = json.load(open(os.path.join(tr.out, "run_config.json")))
            self.assertEqual(cfg["gamma"], 0.999); self.assertEqual(cfg["n_step"], 15)
            self.assertEqual(cfg["r_kill"], 0.0); self.assertEqual(cfg["pbrs"], "cont_trunc")
            self.assertEqual(cfg["rebind_misses"], [20, 45, 75])
            self.assertEqual(cfg["network"]["lr"], 1e-4); self.assertEqual(cfg["network"]["target_sync_every"], 5000)
            self.assertEqual(cfg["replay_sampling"], {"kind": "uniform", "batch_size": 64, "n_step": 15})
            self.assertEqual(cfg["alarms"]["early_timeout_threshold"], 0.85)
            self.assertEqual(cfg["anchor_alternation"], True)
            self.assertEqual((tr.learner.gamma, tr.learner.n_step, tr.learner.lr, tr.learner.target_sync_every), (0.999, 15, 1e-4, 5000))
            exp = agent.DoubleDQN(seed=0, lr=1e-4, target_sync_every=5000, gamma=0.999, n_step=15)
            self.assertEqual(cfg["initial_learner_sha256"], agent.learner_hash(exp))
            self.assertNotEqual(cfg["initial_learner_sha256"], agent.learner_hash(agent.DoubleDQN(seed=0)))
            tr2, _ = make_trainer(td, target=1, baseline=bp)
            self.assertEqual((tr2.learner.gamma, tr2.learner.n_step, tr2.learner.lr, tr2.learner.target_sync_every), (0.999, 15, 1e-4, 5000))

    def test_early_check_valid100_divergence_entropy_and_alarm(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base")); tr, _ = make_trainer(td, target=1, baseline=bp)
            def rows(q=0.1, loss=0.01, ge=2.0):
                out = []
                for i in range(100):
                    r = valid_rec(i + 1, "win", ko=3, kt=2, rooms=3, anchor=False, opp=f"o{i % 5}")
                    r.update({"q_mean": q, "mean_loss": loss, "greedy_entropy": ge, "action_spread": 0.1, "q_t20": 0.2}); out.append(r)
                return out
            tr.valid_n = 100; tr.matches = rows(); tr.state["alarms_first_500"] = []; tr._early_check()
            self.assertTrue(tr.state["early_check_done"])
            self.assertTrue(json.load(open(tr.state_path))["early_check_done"])
            rising = rows(loss=0.01)
            for r in rising[-20:]: r["mean_loss"] = 0.2
            for bad in (rows(q=6.0), rows(ge=3.1), rising):
                tr.state["early_check_done"] = False; metrics.atomic_json(tr.state_path, tr.state); tr.matches = bad
                with self.assertRaises(train.TrainError): tr._early_check()
                self.assertTrue(json.load(open(tr.state_path))["early_check_done"])
            tr.state["early_check_done"] = False; metrics.atomic_json(tr.state_path, tr.state)
            tr.matches = rows(); tr.state["alarms_first_500"] = [{"event": "fire", "valid_n": 100}]
            with self.assertRaises(train.TrainError): tr._early_check()
            self.assertTrue(json.load(open(tr.state_path))["early_check_done"])

    def test_match_diagnostics_fields_logged(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base")); tr, _ = make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            fill_replay(tr.replay, 70); tr._match_once(); row = tr.matches[-1]
            for k in ("q_mean", "q_max", "action_spread", "q_t20", "grad_norm", "action_entropy", "greedy_entropy"):
                self.assertIn(k, row)
            self.assertIsNotNone(row["q_mean"]); self.assertIsNotNone(row["grad_norm"])
            self.assertLessEqual(row["action_entropy"], 3.17); self.assertLessEqual(row["greedy_entropy"], 3.17)

    def test_q_stability_on_recorded_replay_growth_pattern(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base")); tr, _ = make_trainer(td, target=1, baseline=bp)
            buf = agent.ReplayBuffer(capacity=20000); rng = np.random.default_rng(3)
            l = tr.learner; rg = np.random.default_rng(4); updates = 0
            for ep in range(5):
                prev_phi = 0.0
                for i in range(1350):
                    d = (i // 300) % 4 - 1; phi = 0.15 * d; rew = 0.999 * phi - prev_phi; prev_phi = phi
                    if i and i % 300 == 299: rew += 0.05
                    done = i == 1349
                    if done: rew = -1.0
                    obs = np.zeros(10, np.float32); obs[0] = rng.normal(0, 0.5); obs[6] = d / 3.0; obs[8] = 1.0 - i / 1350.0
                    nxt = obs.copy(); nxt[8] = max(0.0, obs[8] - 1.0 / 1350.0)
                    buf.push(ep, i, 29, obs, int((ep * 1350 + i) % 9), float(rew), nxt, done, 1 + (ep % 2), "scripted_anchor")
                if ep > 0:
                    for _ in range(1300):
                        l.train_step(buf, batch_size=64, rng=rg); updates += 1
            self.assertEqual(updates, 5200); self.assertEqual(l.train_steps, 5200)
            s = np.stack([buf.stack_at(int(i))[0] for i in range(0, 2700, 30)])
            q = l.q_values(s)
            self.assertTrue(np.isfinite(q).all())
            self.assertLess(float(np.abs(q.mean())), 5.0)
            self.assertEqual(l.lr, 1e-4); self.assertEqual(l.target_sync_every, 5000)

    def test_pool_collapse_baseline_segment_runs_frozen_and_clears_pending(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, env = make_trainer(td, target=1, baseline=bp)
            tr.state["baseline_seq"] = 1
            tr.state["baseline_segments"] = [{"baseline_seq": 1, "window_id": 4, "valid_n": 400,
                                               "started_at": metrics.now_iso(), "status": "pending",
                                               "policy": "scripted_learner_v1", "n_baseline": 50}]
            tr.state["rebaseline_pending"] = True
            tr.pool.anchor_share = 0.50
            tr._commit()
            # simulate an interrupted segment: uncommitted eval rows must be truncated and segment redone
            with open(tr.eval_path, "a") as fh: fh.write(json.dumps({"eval_type": "baseline", "junk": True}) + "\n")
            kill_env = FakeEnv(script=[{"room": 30, "kill_slots": (1, 2)}, {"room": 31, "kill_slots": (1, 2)}, {"room": 32, "kill_slots": (1, 2)}, {"room": 20}])
            tr2, env2 = make_trainer(td, target=1, baseline=bp, env=kill_env)
            self.assertEqual(len(metrics.load_match_records(tr2.eval_path)), 0)
            self.assertTrue(tr2.state["rebaseline_pending"])
            res = tr2.run()
            ev = metrics.load_match_records(tr2.eval_path)
            base_ev = [r for r in ev[:50]]
            self.assertEqual(len(base_ev), 50)
            self.assertTrue(all(r["eval_type"] == "baseline" and r["candidate_id"] is None and r["prev_id"] is None
                                and r.get("baseline_seq") == 1 and r.get("eps") == 0.0 for r in base_ev))
            self.assertEqual(sum(1 for r in base_ev if r["opp_id"] == "scripted_anchor"), 25)
            self.assertEqual(sum(1 for r in base_ev if r["opp_id"] == "s2_anchor"), 25)
            self.assertEqual(sum(1 for r in base_ev if r["learner_slot"] == 1), 25)
            self.assertEqual(sum(1 for r in base_ev if r["learner_slot"] == 2), 25)
            self.assertEqual(tr2.learner.train_steps, 0)
            self.assertFalse(tr2.state["rebaseline_pending"])
            seg = tr2.state["baseline_segments"][0]
            self.assertEqual(seg["status"], "complete"); self.assertEqual(seg["rows_start"], 1); self.assertEqual(seg["rows_end"], 50)
            self.assertEqual(seg["summary"]["valid_n"], 50); self.assertIsNotNone(seg["summary"]["kill_ratio"])
            local = json.load(open(os.path.join(tr2.out, "baseline.json")))
            self.assertEqual(local["segments"][0]["baseline_seq"], 1)
            self.assertEqual(local["baseline"] if "baseline" in local else local["rows_sha256"], tr2.baseline["rows_sha256"])
            self.assertEqual(res["baseline_seq"], 1); self.assertEqual(len(res["baseline_segments"]), 1)
            self.assertEqual(res["baseline_sha256"], tr.cfg["baseline_sha256"])
            tr3, _ = make_trainer(td, target=1, baseline=bp, env=kill_env)
            self.assertFalse(tr3.state["rebaseline_pending"])
            self.assertEqual(len(metrics.load_match_records(tr3.eval_path)), 50)

    def test_new_run_contract_partial_summary_and_logs(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            out = os.path.join(td, "run")
            os.makedirs(out); open(os.path.join(out, "junk.txt"), "w").write("x")
            env = FakeEnv(); disp = slots.SlotDispatcher(pid=1, send_fn=lambda c: None)
            with self.assertRaises(train.ConfigError):
                train.Trainer(out, baseline_path=bp, baseline_sha=metrics.file_sha256(bp), git_commit="testcommit", matches_target=1, env=env,
                              reset_sess=FakeReset(env), dispatcher=disp)
            tr = train.Trainer(out, baseline_path=bp, baseline_sha=metrics.file_sha256(bp), git_commit="testcommit", matches_target=1, env=env,
                               reset_sess=FakeReset(env), dispatcher=disp, new_run=True)
            self.assertFalse(os.path.exists(os.path.join(out, "junk.txt")))
            tr.fault_at = "jsonl_fsync"
            with self.assertRaises(RuntimeError): tr.run()
            summ = json.load(open(os.path.join(tr.out, "s3_summary.json")))
            self.assertTrue(summ["partial"]); self.assertIsNotNone(summ["error"])
            self.assertEqual(summ["error"]["type"], "RuntimeError")
            self.assertTrue(os.path.exists(summ["failure_path"]))
            self.assertFalse(summ["PASS"])
            tr2, _ = make_trainer(td, target=1, baseline=bp)
            res = tr2.run()
            self.assertFalse(res["partial"]); self.assertIn("regression", res)
            self.assertTrue(res["artifact_sha256"]); self.assertEqual(len(res["transition_sha256s"]), 1)
            log = open(os.path.join(tr2.out, "run.log")).read()
            self.assertIn("match gm=", log); self.assertIn("commit seq=", log); self.assertIn("summary PASS=", log)
            ev = metrics.load_match_records(os.path.join(tr2.out, "resume.jsonl"))
            self.assertTrue(any("truncated" in e for e in ev))
            self.assertGreaterEqual(tr2.state["resume_count"], 2)

    def test_gate_incomplete_anchor_and_skip_rate_failure(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base")); base = metrics.load_baseline(bp)
            recs = [valid_rec(i, "win", 4, 1) for i in range(99)]
            g = metrics.s3_gate(recs, base, [], True, valid_target=99, n_boot=100)
            self.assertFalse(g["gates"]["anchor_last100_complete"]); self.assertFalse(g["PASS"])
            recs2 = [valid_rec(i, "win", 4, 1) for i in range(100)]
            for r in recs2: r["train_skips"] = 0; r["train_opportunities"] = 0
            recs2[0]["train_skips"] = 30; recs2[0]["train_opportunities"] = 100
            g2 = metrics.s3_gate(recs2, base, [], True, valid_target=100, n_boot=100)
            self.assertAlmostEqual(g2["train_skip_rate"], 0.3)
            self.assertFalse(g2["gates"]["training_not_starved"]); self.assertFalse(g2["PASS"])
            g3 = metrics.s3_gate(recs2, base, [{"event": "fire", "valid_n": 300}], True, valid_target=100, n_boot=100)
            self.assertFalse(g3["gates"]["alarms_first_500_zero"]); self.assertFalse(g3["PASS"])

    def test_real_train_step_through_proxy_and_match(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, _ = make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            fill_replay(tr.replay, 70)
            proxy = agent.ReplayProxy(tr.replay)
            batch = proxy.sample(8, rng=np.random.default_rng(1))
            self.assertEqual(batch[0].shape[0], 8)
            self.assertEqual(batch[3].shape[0], 8)
            tr._match_once()
            row = tr.matches[0]
            self.assertGreater(row["train_delta"], 0)
            self.assertGreater(tr.learner.train_steps, 0)
            self.assertGreater(row["train_ms"], 0.0)
            self.assertIsNotNone(row["mean_loss"])
            self.assertTrue(np.isfinite(row["mean_loss"]))

    def test_replay_cap_full_resume_non_divisible_exact(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(train, "REPLAY_CAP", 10):
                bp = make_baseline(os.path.join(td, "base"))
                env = FakeEnv()
                tr, _ = make_trainer(td, target=3, baseline=bp, env=env)
                scripts = [
                    [{"room": 30}, {"room": 30}, {"room": 32}, {"room": 20}],
                    [{"room": 30}, {"room": 30}, {"room": 30}, {"room": 32}, {"room": 20}],
                    [{"room": 30}, {"room": 30}, {"room": 32}, {"room": 20}],
                ]
                for sc in scripts:
                    env.script = sc; tr._match_once()
                st = json.load(open(os.path.join(tr.out, "runner_state.json")))
                self.assertEqual([it["frames"] for it in st["transitions"]], [4, 5, 4])
                self.assertEqual(st["replay_size"], 10)
                self.assertEqual(len(tr.replay), 10)
                self.assertEqual(tr.replay._ptr, 3)
                fields = ("episode_id", "step_idx", "room_id", "obs", "next_obs", "action", "reward", "done", "slot")
                saved = {k: np.array(getattr(tr.replay, k), copy=True) for k in fields}
                saved_opp = list(tr.replay.opp_id)
                tr2, _ = make_trainer(td, target=3, baseline=bp, env=FakeEnv())
                self.assertEqual(len(tr2.replay), 10)
                self.assertEqual(tr2.replay._ptr, tr.replay._ptr)
                for k in fields: self.assertTrue(np.array_equal(getattr(tr2.replay, k), saved[k]), k)
                self.assertEqual(tr2.replay.opp_id, saved_opp)
                a = tr.replay.sample(8, rng=np.random.default_rng(123))
                b = tr2.replay.sample(8, rng=np.random.default_rng(123))
                for x, y in zip(a, b): self.assertTrue(np.array_equal(x, y))

    def test_fake_clock_absolute_deadline_no_drift_after_overrun_and_train_overrun(self):
        dt = 1.0 / 15.0
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            env = FakeEnv(overrun_once=True); tr, _ = make_trainer(td, target=1, baseline=bp, env=env)
            rec = []; orig = tr._tick_fn
            def wrap1(st):
                tick = orig(st)
                def w(t_start, deadline, step_dt, replay):
                    rec.append((t_start, deadline)); return tick(t_start, deadline, step_dt, replay)
                return w
            tr._tick_fn = wrap1
            tr._match_once()
            row = tr.matches[0]
            self.assertGreaterEqual(row["tick_overruns"], 1)
            self.assertGreaterEqual(len(rec), 4)
            for a, b in zip(rec, rec[1:]): self.assertAlmostEqual(b[1] - a[1], dt, places=9)
            self.assertAlmostEqual(rec[0][1], 100.0 + dt, places=9)
            self.assertAlmostEqual(rec[1][0], 100.08, places=9)
            self.assertAlmostEqual(rec[2][0], rec[1][1], places=9)
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            env = FakeEnv(); tr, _ = make_trainer(td, target=1, baseline=bp, env=env)
            fill_replay(tr.replay, 70)
            orig_step = tr.learner.train_step; injected = [False]
            def slow_step(replay, batch_size=64, rng=None):
                out = orig_step(replay, batch_size=batch_size, rng=rng)
                if not injected[0]: injected[0] = True; env.t += 0.08
                return out
            tr.learner.train_step = slow_step
            rec = []; orig_tick = tr._tick_fn
            def wrap2(st):
                tick = orig_tick(st)
                def w(t_start, deadline, step_dt, replay):
                    rec.append((t_start, deadline)); return tick(t_start, deadline, step_dt, replay)
                return w
            tr._tick_fn = wrap2
            tr._match_once()
            row = tr.matches[0]
            self.assertTrue(injected[0])
            self.assertGreaterEqual(row["train_delta"], 1)
            self.assertGreaterEqual(row["tick_overruns"], 1)
            self.assertGreaterEqual(row["max_tick_ms"], 79.9)
            self.assertGreater(row["mean_tick_ms"], 0.0)
            self.assertGreaterEqual(row["max_tick_ms"], row["mean_tick_ms"])
            self.assertGreaterEqual(len(rec), 4)
            for a, b in zip(rec, rec[1:]): self.assertAlmostEqual(b[1] - a[1], dt, places=9)
            self.assertAlmostEqual(rec[2][0], rec[1][1], places=9)

    def test_default_locked_baseline_sha_enforced(self):
        self.assertEqual(train.LOCKED_BASELINE_SHA, "666aa9aa1947b77cff65dd5dc875027d34e7ad1299353d51540565a9ec62c42c")
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            with self.assertRaises(train.ConfigError):
                train.load_baseline(bp)
            env = FakeEnv()
            with self.assertRaises(train.ConfigError):
                train.Trainer(os.path.join(td, "run"), baseline_path=bp, git_commit="x", matches_target=1,
                              env=env, reset_sess=FakeReset(env), dispatcher=slots.SlotDispatcher(pid=1, send_fn=lambda c: None))
            with self.assertRaises(train.ConfigError):
                train.Trainer(os.path.join(td, "run2"), baseline_path=bp, baseline_sha="0" * 64, git_commit="x",
                              matches_target=1, env=env, reset_sess=FakeReset(env), dispatcher=slots.SlotDispatcher(pid=1, send_fn=lambda c: None))

    def test_summarize_preserves_partial_and_run_integrity_checks(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            tr.fault_at = "jsonl_fsync"
            with self.assertRaises(RuntimeError): tr.run()
            with open(os.path.join(tr.out, "s3_summary.json")) as fh: s0 = json.load(fh)
            self.assertTrue(s0["partial"]); err0 = s0["error"]; self.assertFalse(s0["PASS"])
            rec = metrics.summarize_run(tr.out, write=True)
            self.assertTrue(rec["partial"]); self.assertFalse(rec["PASS"]); self.assertEqual(rec["error"], err0)
            with open(os.path.join(tr.out, "s3_summary.json")) as fh: s1 = json.load(fh)
            self.assertTrue(s1["partial"]); self.assertFalse(s1["PASS"]); self.assertEqual(s1["error"], err0)
            tr2, _ = make_trainer(td, target=1, baseline=bp, env=FakeEnv())
            res = tr2.run()
            self.assertFalse(res["partial"]); self.assertTrue(res["gates"]["run_integrity"], res["gates"])
            with open(os.path.join(tr2.out, "matches.jsonl"), "a") as fh:
                fh.write(json.dumps(valid_rec(99)) + "\n")
            rec2 = metrics.summarize_run(tr2.out)
            self.assertFalse(rec2["gates"]["run_integrity"]); self.assertFalse(rec2["PASS"]); self.assertFalse(rec2["partial"])
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            tr.run()
            cp = os.path.join(tr.out, "run_config.json")
            with open(cp) as fh: cfg = json.load(fh)
            cfg["config_hash"] = "0" * 64; metrics.atomic_json(cp, cfg)
            rec3 = metrics.summarize_run(tr.out)
            self.assertFalse(rec3["gates"]["run_integrity"]); self.assertFalse(rec3["PASS"])

    def test_pbrs_telescopes_at_cfg_gamma_0999_cont_trunc(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            env = FakeEnv(script=[{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}])
            tr, _ = make_trainer(td, target=1, baseline=bp, env=env)
            tr._match_once()
            m = tr.matches[0]; g = 0.999
            self.assertAlmostEqual(m["disc_room_sum"], (g ** m["steps"]) * m["phi_T"] - m["phi_0"], places=6)
            self.assertAlmostEqual(m["disc_room_err"], 0.0, places=6)

    def test_nstep15_transitions_rebuild_parity(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(train, "REPLAY_CAP", 40):
                bp = make_baseline(os.path.join(td, "base"))
                env = FakeEnv(script=[{"room": 30}] * 18 + [{"room": 32}, {"room": 20}])
                tr, _ = make_trainer(td, target=3, baseline=bp, env=env)
                for _ in range(3): tr._match_once()
                self.assertEqual(len(tr.replay), 40)
                tr2, _ = make_trainer(td, target=3, baseline=bp, env=FakeEnv())
                for i in range(40):
                    a, b = tr.replay.nstep_at(i, n_step=15, gamma=0.995), tr2.replay.nstep_at(i, n_step=15, gamma=0.995)
                    np.testing.assert_array_equal(a[0], b[0]); np.testing.assert_array_equal(a[2], b[2])
                    self.assertEqual((a[1], a[3], a[4]), (b[1], b[3], b[4]))
                b1 = tr.replay.sample(16, rng=np.random.default_rng(7), n_step=15, gamma=0.995)
                b2 = tr2.replay.sample(16, rng=np.random.default_rng(7), n_step=15, gamma=0.995)
                for x, y in zip(b1, b2): self.assertTrue(np.array_equal(x, y))

    def test_planted_fault_1step_wsig_fails_while_l1_passes(self):
        def run_regime(n_step, gamma, stratify):
            buf = agent.ReplayBuffer(capacity=4000)
            rng = np.random.default_rng(11)
            for ep in range(12):
                is_win = ep < 2; length = 220
                for i in range(length):
                    done = i == length - 1
                    obs = np.zeros(agent.OBS_DIM, np.float32)
                    obs[0] = (0.6 if is_win else -0.6) + float(rng.normal(0.0, 0.05))
                    obs[8] = 1.0 - i / float(length)
                    nxt = obs.copy(); nxt[8] = max(0.0, obs[8] - 1.0 / float(length))
                    rew = (1.0 if is_win else -1.0) if done else (0.05 if i in (40, 100, 160) else (-0.05 if i == 80 else 0.0))
                    buf.push(ep, i, 29, obs, int((ep * 7 + i) % agent.N_ACTIONS), rew, nxt, done, 1, "scripted_anchor")
            l = agent.DoubleDQN(gamma=gamma, lr=1e-3, target_sync_every=200, n_step=n_step, seed=0)
            rg = np.random.default_rng(5)
            for _ in range(1200):
                batch = buf.sample(64, rng=rg, stratify=stratify, n_step=n_step, gamma=gamma)
                l.update_batch(*batch)
            def mean_q_at(ep_start, ep_end, offset):
                xs = [buf.stack_at(ep * 220 + (220 - offset))[0] for ep in range(ep_start, ep_end)]
                return float(l.q_values(np.stack(xs)).mean())
            return {
                "q_mean": float(l.q_values(np.stack([buf.stack_at(i)[0] for i in range(0, 2640, 15)])).mean()),
                "to_sT": mean_q_at(2, 12, 1),
                "to_T20": mean_q_at(2, 12, 20),
                "win_T20": mean_q_at(0, 2, 20),
            }
        bad = run_regime(n_step=1, gamma=0.999, stratify=True)    # planted S3-v5 fault: 1-step + w_sig
        good = run_regime(n_step=15, gamma=0.995, stratify=False)  # L1: n_step=15, gamma=0.995, uniform
        def passes(m):
            return (abs(m["q_mean"]) <= 1.0 and m["to_sT"] < -0.4 and m["to_T20"] < -0.2
                    and (m["win_T20"] - m["to_T20"]) > 0.5)
        self.assertFalse(passes(bad), f"expected planted 1-step+w_sig fault to fail, got {bad}")
        self.assertTrue(passes(good), f"expected L1 to pass, got {good}")

    def test_aborted_anchor_match_preserves_50_50_alternation(self):
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, "base"))
            env = FakeEnv(script=[{"room": 29}, {"room": 20}])  # aborted match
            tr, _ = make_trainer(td, target=3, baseline=bp, env=env)
            tr._match_once()
            self.assertEqual(tr.matches[-1]["outcome"], "aborted")
            self.assertEqual(tr.pool.anchor_cursor, 0)
            env.script = [{"room": 30}, {"room": 32}, {"room": 20}]
            tr._match_once(); tr._match_once()
            valid_opps = [r["opp_id"] for r in tr.matches if r["outcome"] in metrics.VALID_OUTCOMES]
            self.assertEqual(valid_opps, ["scripted_anchor", "s2_anchor"])

    def test_sword_cfg_expands_snapshot_anchor(self):
        from tools import sword_obs
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, 'base'))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            path = os.path.join(td, 'base', 's2_anchor.npz')
            opp = league.Opponent(opp_id='s2_anchor', kind='snapshot', path=path, is_anchor=True)
            self.assertEqual(tr._opp_policy(opp).obs_dim, agent.OBS_DIM)
            tr._policy_cache.clear()
            tr.cfg['sword_obs'] = True
            expanded = tr._opp_policy(opp)
            self.assertEqual(expanded.obs_dim, sword_obs.DIM)
            self.assertEqual(expanded.k, agent.DEFAULT_K)
            loaded = agent.DoubleDQN.load(path)
            rng = np.random.default_rng(7)
            x10 = rng.normal(size=(3, agent.DEFAULT_K * agent.OBS_DIM))
            y = np.zeros((3, agent.DEFAULT_K * sword_obs.DIM))
            y.reshape(3, agent.DEFAULT_K, sword_obs.DIM)[:, :, :10] = x10.reshape(3, agent.DEFAULT_K, agent.OBS_DIM)
            np.testing.assert_allclose(expanded.q_values(y), loaded.q_values(x10), atol=1e-12)

    def test_geometry_cfg_expands_snapshot_anchor(self):
        from tools import sword_obs
        with tempfile.TemporaryDirectory() as td:
            bp = make_baseline(os.path.join(td, 'base'))
            tr, _ = make_trainer(td, target=1, baseline=bp)
            path = os.path.join(td, 'base', 's2_anchor.npz')
            opp = league.Opponent(opp_id='s2_anchor', kind='snapshot', path=path, is_anchor=True)
            tr.cfg['sword_obs'] = True
            tr.cfg['geometry_obs'] = True
            expanded = tr._opp_policy(opp)
            self.assertEqual(expanded.obs_dim, sword_obs.DIM_GEOMETRY)
            self.assertEqual(expanded.k, agent.DEFAULT_K)
            loaded = agent.DoubleDQN.load(path)
            rng = np.random.default_rng(7)
            x10 = rng.normal(size=(3, agent.DEFAULT_K * agent.OBS_DIM))
            y = np.zeros((3, agent.DEFAULT_K * sword_obs.DIM_GEOMETRY), np.float32)
            y.reshape(3, agent.DEFAULT_K, sword_obs.DIM_GEOMETRY)[:, :, :10] = x10.reshape(3, agent.DEFAULT_K, agent.OBS_DIM)
            np.testing.assert_allclose(expanded.q_values(y), loaded.q_values(x10), atol=1e-6)
            tr._policy_cache.clear()
            tr.cfg['geometry_obs'] = False
            self.assertEqual(tr._opp_policy(opp).obs_dim, sword_obs.DIM)  # 25-D fallback with geometry off


if __name__ == "__main__":
    unittest.main()
