"""Offline unit tests for code_pau/league/roll.py."""
import os
import random
import tempfile
import unittest
import numpy as np

from league import agent, fsm, league, metrics, roll, slots
from league.testkit import assert_line_cap, make_rec


class _StubResetSess:
    def __init__(self, env):
        self.env = env

    def reset_round(self):
        self.env.reset_episode()
        flip = self.env.flip_spawn
        sx = {1: 1063.0, 2: 936.7} if flip else {1: 936.7, 2: 1063.0}
        dir_of, end_of, end_slot = slots.bind_match_dirs(sx)
        return {"ok": True, "spawn_x": sx, "type_of": {1: 155, 2: 244},
                "dir_of": dir_of, "end_room_of": end_of, "end_room_slot": end_slot}


class MockMatchEnv:
    """Deterministic scripted-trajectory mock for roll.run_match and LeagueRunner."""

    def __init__(self, script=None, flip_spawn=False):
        self.t = 100.0
        self.script = list(script or [])
        self.flip_spawn = flip_spawn
        self.sent_batches = []
        self.ep_idx = 0
        self.step = 0
        self.room = 29
        self.ids = {1: 100001, 2: 100002}
        self.hud_arrow = 0

    def reset_episode(self):
        self.ep_idx += 1
        self.step = 0
        self.room = 29
        self.ids = {1: 100001 + self.ep_idx * 100, 2: 100002 + self.ep_idx * 100}
        self.hud_arrow = 0

    def now(self):
        return self.t

    def sleep(self, sec):
        self.t += sec
        if self.step < len(self.script):
            ev = self.script[self.step]
            self.room = ev.get("room", self.room)
            for sl in ev.get("kill_slots", ()):
                self.ids[sl] += 1
            self.hud_arrow = ev.get("hud_arrow", 0)
            self.t += ev.get("dt_extra", 0.0)
        self.step += 1

    def read_room(self, prev=None):
        return self.room

    def read_arrow_owner(self):
        return self.hud_arrow

    def repin(self, slot, rec):
        pass

    def read_fighters(self, bindings=None):
        x1, x2 = (1063.0, 936.7) if self.flip_spawn else (936.7, 1063.0)
        return {
            1: {"ok": True, "alive": True, "rec": {"x": x1, "y": 192.0, "facing": 1.0, "type": 155, "id": self.ids[1], "addr": 0x1000}},
            2: {"ok": True, "alive": True, "rec": {"x": x2, "y": 192.0, "facing": -1.0, "type": 244, "id": self.ids[2], "addr": 0x2000}},
        }


class RollTest(unittest.TestCase):
    def test_line_cap(self):
        assert_line_cap(self, roll)

    def test_death_cost_and_death_free_identical_rollouts(self):
        opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
        terminal = dict(win=1, loss=-1, timeout=-1)
        for outcome, end, final in [('win', 32, 20), ('loss', 26, 20), ('timeout', 29, 29)]:
            script = [{'kill_slots': (2,)}, {'kill_slots': (1,)}, {'kill_slots': (1, 2)},
                      {'room': end}, {'room': final, 'dt_extra': 2}]

            def play(**kw):
                env = MockMatchEnv(script)
                disp = slots.SlotDispatcher(pid=1, send_fn=env.sent_batches.append)
                replay = agent.ReplayBuffer(capacity=10)
                row = roll.run_match(env, _StubResetSess(env), disp, 1, agent.DoubleDQN(seed=1), opp,
                                     replay=replay, rng=random.Random(1), mirror=True, t_max=1.,
                                     gamma=.999, terminal=terminal, **kw)
                self.assertEqual((row['outcome'], row['kills_ours'], row['kills_theirs']), (outcome, 2, 2))
                return row, replay, env.sent_batches

            plain, reference, keys = play(r_kill=0.)
            total = plain.pop('return_total')
            for opts, death in [({}, -.05), ({'r_death': -.05}, -.05), ({'r_death': 0.}, 0.)]:
                row, buf, sent = play(r_kill=.05, **opts)
                self.assertAlmostEqual(row.pop('return_total') - total, 2*(.05+death), places=5)
                self.assertEqual((row, sent), (plain, keys))
                for field in agent.TR_FIELDS:
                    if field != 'reward':
                        np.testing.assert_array_equal(getattr(buf, field)[:len(buf)], getattr(reference, field)[:len(buf)])
                np.testing.assert_allclose(buf.reward[:len(buf)]-reference.reward[:len(buf)],
                                           [.05, death, .05+death, 0., 0.], atol=1e-7)

    def test_v11_reward_delta_with_unchanged_shaping(self):
        terminal = {'win': 10, 'loss': -1, 'timeout': -1}
        for room, end, extra in ((32, 20, 9), (26, 20, 0), (29, 29, 0)):
            for killed, bonus in ((1, -.1), (2, .1)):
                rows = []
                for kwargs in ({}, dict(terminal=terminal, r_kill=.1)):
                    env = MockMatchEnv(script=[{'room':29}, {'room':room, 'kill_slots':(killed,)}, {'room':end, 'dt_extra':2}])
                    disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: None)
                    opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
                    rows.append(roll.run_match(env, _StubResetSess(env), disp, 1, agent.DoubleDQN(seed=1), opp,
                                               rng=random.Random(1), mirror=True, train=False, t_max=1., **kwargs))
                self.assertEqual(rows[1]['disc_room_sum'], rows[0]['disc_room_sum'])
                self.assertAlmostEqual(rows[1]['return_total'] - rows[0]['return_total'], extra + bonus, places=5)

    def test_pbrs_telescoping_zero_across_win_loss_and_timeout(self):
        dqn = agent.DoubleDQN(seed=0)
        self.assertEqual(roll.R_TIMEOUT, -1.0); self.assertEqual(roll.R_TIMEOUT, roll.R_LOSS)
        opp = league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True)
        cases = [
            # mirror=True -> learner is slot 1, flip_spawn=False -> dir=+1 -> end=32
            ("win", False, [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}], 3, 1.0),
            # flip_spawn=True -> learner slot 1 has dir=-1 -> end=26
            ("win", True, [{"room": 28}, {"room": 27}, {"room": 26}, {"room": 20}], 3, 1.0),
            # loss for slot 1 (dir=+1) reaching room 26 -> 20
            ("loss", False, [{"room": 28}, {"room": 27}, {"room": 26}, {"room": 20}], -3, -1.0),
            # timeout after room ping-pong (never reaches 20)
            ("timeout", False, [{"room": 30}, {"room": 31}, {"room": 30}, {"room": 29, "dt_extra": 5.0}], 0, -1.0),
        ]
        for want_out, flip, script, want_net_r, want_rt in cases:
            env = MockMatchEnv(script=script, flip_spawn=flip)
            disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
            rec = roll.run_match(
                env, _StubResetSess(env), disp, episode_id=1, learner=dqn, opp=opp,
                rng=random.Random(1), mirror=True, train=False, t_max=1.0, step_hz=15.0,
            )
            self.assertEqual(rec["outcome"], want_out, cases)
            self.assertEqual(rec["net_rooms"], want_net_r)
            g = agent.DEFAULT_GAMMA
            want_ds = (g ** rec["steps"]) * rec["phi_T"] - rec["phi_0"]
            self.assertAlmostEqual(rec["disc_room_sum"], want_ds, places=6)
            self.assertAlmostEqual(rec["disc_room_err"], 0.0, places=6)
            self.assertEqual(rec["phi_T"], 0.0) if want_out != "timeout" else self.assertGreater(abs(rec["phi_T"]), 0.0)
            self.assertGreater(len(env.sent_batches), 0)
            self.assertEqual(disp.held, {1: set(), 2: set()})
            self.assertAlmostEqual(rec["return_total"], want_rt + rec["phi_T"] - rec["phi_0"], places=2)

    def test_idchange_kill_attribution_and_mutual_kill_arrow(self):
        # Learner=slot 1 (mirror=True), opp=slot 2.
        script = [
            {"room": 29, "kill_slots": (2,)},                  # opp died -> +0.05, arrow=1
            {"room": 30, "kill_slots": (1,)},                  # learner died -> -0.05, arrow=2
            {"room": 30, "kill_slots": (1, 2), "hud_arrow": 2},  # mutual kill -> 0.0, HUD arrow=2
            {"room": 31},
            {"room": 32},
            {"room": 20},
        ]
        env = MockMatchEnv(script=script, flip_spawn=False)
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        dqn = agent.DoubleDQN(seed=2)
        opp = league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True)
        buf = agent.ReplayBuffer(capacity=100)
        rec = roll.run_match(
            env, _StubResetSess(env), disp, episode_id=7, learner=dqn, opp=opp,
            replay=buf, rng=random.Random(2), mirror=True, train=True, eps=0.0, step_hz=15.0,
        )
        self.assertEqual(rec["outcome"], "win")
        self.assertEqual(rec["kills_ours"], 2)
        self.assertEqual(rec["kills_theirs"], 2)
        self.assertEqual(rec["room_transitions"], 3)
        g = agent.DEFAULT_GAMMA
        self.assertAlmostEqual(rec["disc_room_sum"], (g ** rec["steps"]) * rec["phi_T"] - rec["phi_0"], places=6)
        self.assertAlmostEqual(rec["disc_room_err"], 0.0, places=6)
        self.assertEqual(roll.R_KILL, 0.0)
        self.assertEqual(len(buf), rec["steps"])
        # Check step 1 saw arrow_owner == 1 (+1.0 at obs[7]) and step 2 saw arrow_owner == 2 (-1.0)
        self.assertEqual(float(buf.obs[1, 7]), 1.0)
        self.assertEqual(float(buf.obs[2, 7]), -1.0)
        self.assertEqual(float(buf.obs[3, 7]), -1.0)  # mutual kill resolved from hud_arrow=2

    def test_hud_arrow_does_not_overwrite_idchange_owner_without_mutual_kill(self):
        script = [
            {"room": 29, "kill_slots": (2,)},                  # arrow_owner -> 1
            {"room": 30, "hud_arrow": 2},                      # spurious HUD pixel flip must NOT overwrite 1 -> 2
            {"room": 31},
            {"room": 32},
            {"room": 20},
        ]
        env = MockMatchEnv(script=script, flip_spawn=False)
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        buf = agent.ReplayBuffer(capacity=50)
        rec = roll.run_match(
            env, _StubResetSess(env), disp, episode_id=8, learner=agent.DoubleDQN(seed=2),
            opp=league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
            replay=buf, rng=random.Random(2), mirror=True, train=True, eps=0.0, step_hz=15.0,
        )
        self.assertEqual(rec["outcome"], "win")
        self.assertEqual(float(buf.obs[2, 7]), 1.0)

    def test_repin_returns_live_facing_on_respawn_step(self):
        class _RespawnEnv(MockMatchEnv):
            def read_fighters(self, bindings=None):
                st = super().read_fighters(bindings)
                if self.step >= 1 and self.ids[2] == 203:
                    st[2]["rec"]["facing"], st[2]["rec"]["facing_ok"] = 0.0, False
                return st
            def repin(self, slot, rec):
                return {**rec, "facing": -1.0, "facing_ok": True}
        env = _RespawnEnv(script=[{"room": 29, "kill_slots": (2,)}, {"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}])
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        buf = agent.ReplayBuffer(capacity=50)
        roll.run_match(
            env, _StubResetSess(env), disp, episode_id=11, learner=agent.DoubleDQN(seed=2),
            opp=league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
            replay=buf, rng=random.Random(2), mirror=True, train=True, eps=0.0, step_hz=15.0,
        )
        # Step 1 is the respawn step: them_face (obs[5]) must be refreshed (-1.0 * dir(+1) = -1.0), never 0.0
        self.assertEqual(float(buf.obs[1, 5]), -1.0)

    def test_run_match_rebinds_after_twenty_dropped_reads_not_two(self):
        class _DropEnv(MockMatchEnv):
            def __init__(self, *a, drop_steps=20, **kw):
                super().__init__(*a, **kw)
                self.rebind_calls, self.drop_steps = [], drop_steps
            def read_fighters(self, bindings=None):
                st = super().read_fighters(bindings)
                if 1 <= self.step <= self.drop_steps and self.ids[2] == 100102:
                    st[2]["rec"] = None
                return st
            def rebind(self, slot, bindings):
                self.rebind_calls.append((self.step, slot))
                self.ids[slot] += 1
                return super().read_fighters(bindings)[slot]["rec"]
        self.assertEqual(roll.REBIND_MISSES, (20, 45, 75))
        # Short 2-tick respawn drop must NOT trigger rebind (avoids heap scan stall)
        env2 = _DropEnv(drop_steps=2, script=[{"room": 29}] * 4 + [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}])
        disp2 = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env2.sent_batches.append(list(cmds)))
        rec2 = roll.run_match(env2, _StubResetSess(env2), disp2, episode_id=12, learner=agent.DoubleDQN(seed=2),
                              opp=league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
                              rng=random.Random(2), mirror=True, train=False, step_hz=15.0)
        self.assertEqual(env2.rebind_calls, [])
        self.assertEqual(rec2["read_drops"], 2)
        # Sustained 20-tick drop MUST trigger rebind at miss 20 and detect the kill
        env20 = _DropEnv(drop_steps=25, script=[{"room": 29}] * 25 + [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}])
        disp20 = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env20.sent_batches.append(list(cmds)))
        rec20 = roll.run_match(env20, _StubResetSess(env20), disp20, episode_id=13, learner=agent.DoubleDQN(seed=2),
                               opp=league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
                               rng=random.Random(2), mirror=True, train=False, step_hz=15.0)
        self.assertEqual(env20.rebind_calls, [(20, 2)])
        self.assertEqual(rec20["kills_ours"], 1)
        self.assertEqual(rec20["read_drops"], 20)
        self.assertIn("rebind_ms", rec20)
        self.assertGreaterEqual(rec20["rebind_ms"], 0.0)

    def test_live_match_env_rebind_recovers_invalid_pinned_record(self):
        from tools import identity as ident
        blobs = {0x1000: make_rec(100000, 155, 100, 1.0), 0x2000: make_rec(100050, 244, 100, 1.0),
                 0x3000: make_rec(100001, 74, 100, -1.0), 0x4000: make_rec(100051, 74, 100, 1.0),
                 0x6000: make_rec(100010, 155, 100, 1.0), 0x7000: make_rec(100011, 74, 100, -1.0)}
        env = roll.LiveMatchEnv.__new__(roll.LiveMatchEnv)
        env.iid, env.pid, env.col_of, env._slot_by_col, env.fs, env.ft, env.dispatcher = 0, 99, {1: "yellow", 2: "orange"}, {"yellow": 1, "orange": 2}, None, None, None
        orig_reg, orig_mm, orig_mem, orig_census = fsm.s.regions, fsm.n.memory_many, fsm.n.memory, ident.census
        orig_near, orig_any = ident.find_type_near, ident.find_type_anywhere
        fsm.s.regions = lambda _p: [(0x3000, 0x3000 + fsm.REC), (0x4000, 0x4000 + fsm.REC), (0x7000, 0x7000 + fsm.REC)]
        fsm.n.memory_many = lambda _p, reqs: [blobs.get(a, b"\x00" * sz) for a, sz, _t in reqs]
        fsm.n.memory = lambda _p, a, sz, _t: blobs.get(a, b"\x00" * sz)[:sz]
        ident.find_type_near = lambda _p, _old, _t: []
        ident.find_type_anywhere = lambda _p, _t: [
            {"id": 100010, "type": 155, "spr": 100, "x": 937.0, "y": 192.0, "addr": 0x6000},
            {"id": 100099, "type": 155, "spr": 100, "x": 937.0, "y": 260.0, "addr": 0x8000},
            {"id": 100098, "type": 155, "spr": 100, "x": 937.0, "y": 40.0, "addr": 0x9000}]
        ident.census = lambda *a, **k: (_ for _ in ()).throw(AssertionError("full census called"))
        try:
            bindings = {"recs": {1: {"addr": 0x1000, "id": 100000, "type": 155}, 2: {"addr": 0x2000, "id": 100050, "type": 244}},
                        "type_of": {1: 155, 2: 244}, "spawn_x": {1: 937.0, 2: 1063.0}}
            self.assertEqual(env.read_fighters(bindings)[1]["rec"]["id"], 100000)
            rec = env.rebind(1, bindings)
            self.assertEqual(rec["id"], 100010)
            self.assertEqual(env.ft.pinned[1]["addr"], 0x6000)
            self.assertEqual(env.ft.pinned[1]["body_addr"], 0x7000)
            self.assertEqual(rec["facing"], -1.0)
        finally:
            fsm.s.regions, fsm.n.memory_many, fsm.n.memory, ident.census = orig_reg, orig_mm, orig_mem, orig_census
            ident.find_type_near, ident.find_type_anywhere = orig_near, orig_any

    def test_identity_find_type_near_local_window(self):
        import struct
        from tools import identity as ident
        pid = 5150
        buf = bytearray(0x1000)
        def put(off, typ, rid, x, y):
            struct.pack_into("<I", buf, off + 0xB4, rid)
            struct.pack_into("<I", buf, off + 0xB8, typ)
            struct.pack_into("<ff", buf, off + 0xEC, x, y)
        put(0x0, 155, 100010, 937.0, 192.0)
        put(0x200, 244, 100020, 1063.0, 192.0)
        put(0x400, 155, 100030, 937.0, 300.0)   # wrong y band
        put(0x600, 155, 100040, 950.0, 190.0)
        orig_reg, orig_mem = ident.s.regions, ident.n.memory
        ident.s.regions = lambda _p: [(0, 0x1000)]
        ident.n.memory = lambda _p, a, sz, _t: bytes(buf[a:a + sz])
        try:
            out = ident.find_type_near(pid, 0x200, 155)
            self.assertEqual([r["id"] for r in out], [100010, 100040])
            self.assertEqual(out[1]["addr"], 0x600)
        finally:
            ident.s.regions, ident.n.memory = orig_reg, orig_mem

    def test_identity_find_type_anywhere_scans_all_regions(self):
        import struct
        from tools import identity as ident
        def rec(off, typ, rid, x, y):
            b = bytearray(0x200)
            struct.pack_into("<I", b, 0xB4, rid)
            struct.pack_into("<I", b, 0xB8, typ)
            struct.pack_into("<ff", b, 0xEC, x, y)
            return bytes(b)
        mem = {0x1000: rec(0, 155, 100010, 937.0, 192.0), 0x4000: rec(0, 155, 100020, 950.0, 190.0)}
        orig_reg, orig_mem = ident.s.regions, ident.n.memory
        ident.s.regions = lambda _p: [(0x1000, 0x1200), (0x4000, 0x4200)]
        ident.n.memory = lambda _p, a, sz, _t: mem[a][:sz]
        try:
            out = ident.find_type_anywhere(1, 155)
            self.assertEqual([(r["addr"], r["id"]) for r in out], [(0x1000, 100010), (0x4000, 100020)])
        finally:
            ident.s.regions, ident.n.memory = orig_reg, orig_mem

    def test_live_match_env_rebind_prefers_local_scan_over_census(self):
        from tools import identity as ident
        class _FT:
            def __init__(self):
                self.pinned = {1: {"addr": 0x1000, "id": 100000, "type": 155, "body_addr": None}}
                self.bound = []
            def pin(self, sl, addr, rid, typ):
                self.pinned[sl] = {"addr": addr, "id": rid, "type": typ, "body_addr": None}
            def bind_bodies(self, slots=None):
                self.bound = list(slots or (1, 2))
                self.pinned[1]["body_addr"] = 0x7000
                return {1: 0x7000}
            def read(self):
                return {1: {"rec": {"addr": 0x6000, "id": 100010, "type": 155, "facing": -1.0}}}
        env = roll.LiveMatchEnv.__new__(roll.LiveMatchEnv)
        env.pid, env.ft = 99, _FT()
        orig_local, orig_census = ident.find_type_near, ident.census
        ident.find_type_near = lambda _p, old, t: [{"addr": 0x6000, "id": 100010, "type": 155, "x": 937.0, "y": 192.0}]
        ident.census = lambda *a, **k: (_ for _ in ()).throw(AssertionError("full census called"))
        try:
            rec = env.rebind(1, {"type_of": {1: 155, 2: 244}})
            self.assertEqual(rec["id"], 100010)
            self.assertEqual(env.ft.pinned[1]["addr"], 0x6000)
            self.assertEqual(env.ft.bound, [1])
        finally:
            ident.find_type_near, ident.census = orig_local, orig_census

    def test_aborted_forfeit_never_trains_or_counts_as_win(self):
        # Room jumps 29 -> 20 directly (forfeit/abort, never entered end_room 26/32).
        env = MockMatchEnv(script=[{"room": 29}, {"room": 20}])
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        dqn = agent.DoubleDQN(seed=0)
        opp = league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True)
        buf = agent.ReplayBuffer(capacity=50)
        rec = roll.run_match(
            env, _StubResetSess(env), disp, episode_id=9, learner=dqn, opp=opp,
            replay=buf, rng=random.Random(0), mirror=True, train=True, step_hz=15.0,
        )
        self.assertEqual(rec["outcome"], "aborted")
        self.assertEqual(len(buf), 0)

    def test_mock_league_runner_rollout_streaming_and_training(self):
        script = [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}]
        env = MockMatchEnv(script=script, flip_spawn=False)
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        with tempfile.TemporaryDirectory() as td:
            runner = roll.LeagueRunner(
                env, _StubResetSess(env), disp, td,
                learner=agent.DoubleDQN(seed=4),
                pool=league.LeaguePool(snapshot_every=200),
                replay=agent.ReplayBuffer(capacity=500),
                alarm_tracker=metrics.AlarmTracker(window=4),
                seed=4, step_hz=15.0,
            )
            summary = runner.run(n_matches=8, batch_size=4)
            rows = metrics.load_match_records(runner.matches_jsonl)
            self.assertEqual(len(rows), 8)
            self.assertIsNotNone(summary["alarms"])
            self.assertEqual(summary["alarms"]["timeouts"]["window_n"], 4)
            slots_seen = {r["learner_slot"] for r in rows}
            self.assertEqual(slots_seen, {1, 2})  # 50/50 slot randomization exercises both P1 & P2
            self.assertGreater(runner.learner.train_steps, 0)
            self.assertIsNotNone(summary["metrics"]["primary_anchor_win_rate"])
            self.assertTrue(os.path.exists(runner.pool_path))
            self.assertTrue(os.path.exists(os.path.join(td, "checkpoints", "latest.npz")))
            # Sample from replay spanning all 8 episodes: no cross-episode stack errors.
            s, _, r, ns, _ = runner.replay.sample(8, rng=np.random.default_rng(0))
            self.assertEqual(s.shape, (8, agent.OBS_DIM * agent.DEFAULT_K))
            self.assertEqual(ns.shape, (8, agent.OBS_DIM * agent.DEFAULT_K))

    def test_live_match_env_recs_bind_bodies_repin_and_colour_arrow(self):
        blobs = {0x1000: make_rec(100000, 155, 100, 1.0), 0x2000: make_rec(100050, 244, 100, 1.0),
                 0x3000: make_rec(100001, 74, 100, -1.0), 0x4000: make_rec(100051, 74, 100, 1.0)}
        env = roll.LiveMatchEnv.__new__(roll.LiveMatchEnv)
        env.iid, env.pid = 0, 99
        env.col_of = {1: "orange", 2: "yellow"}
        env._slot_by_col = {"orange": 1, "yellow": 2}
        env.fs = type("FS", (), {"arrow_and_dir": lambda self: ("yellow", 1)})()
        env.ft = None
        self.assertEqual(env.read_arrow_owner(), 2)

        orig_regions, orig_mem, orig_many = fsm.s.regions, fsm.n.memory, fsm.n.memory_many
        fsm.s.regions = lambda _p: [(0x3000, 0x3000 + fsm.REC), (0x4000, 0x4000 + fsm.REC)]
        fsm.n.memory = lambda _p, a, sz, _t: blobs[a][:sz]
        fsm.n.memory_many = lambda _p, reqs: [blobs[a] for a, _sz, _t in reqs]
        try:
            bindings = {"recs": {1: {"addr": 0x1000, "id": 100000, "type": 155},
                                 2: {"addr": 0x2000, "id": 100050, "type": 244}},
                        "type_of": {1: 155, 2: 244}}
            st = env.read_fighters(bindings)
            self.assertEqual(st[1]["rec"]["facing"], -1.0)
            self.assertTrue(st[1]["rec"]["facing_ok"])

            # Simulate slot 1 respawn with id+2 and new body record at 0x5000
            blobs[0x1000] = make_rec(100002, 155, 100, 1.0)
            blobs[0x5000] = make_rec(100003, 74, 100, 1.0)
            fsm.s.regions = lambda _p: [(0x5000, 0x5000 + fsm.REC)]
            env.repin(1, {"addr": 0x1000, "id": 100002, "type": 155})
            st2 = env.read_fighters(bindings)
            self.assertEqual(env.ft.pinned[1]["body_addr"], 0x5000)
            self.assertEqual(st2[1]["rec"]["facing"], 1.0)
        finally:
            fsm.s.regions, fsm.n.memory, fsm.n.memory_many = orig_regions, orig_mem, orig_many

    def test_league_runner_resume_persists_alarm_tracker_and_ep_counter(self):
        script = [{"room": 30}, {"room": 31}, {"room": 32}, {"room": 20}]
        env = MockMatchEnv(script=script, flip_spawn=False)
        disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: env.sent_batches.append(list(cmds)))
        with tempfile.TemporaryDirectory() as td:
            p1 = league.LeaguePool(snapshot_every=200)
            p1.total_matches = 196
            r1 = roll.LeagueRunner(
                env, _StubResetSess(env), disp, td,
                learner=agent.DoubleDQN(seed=4),
                pool=p1,
                replay=agent.ReplayBuffer(capacity=500),
                alarm_tracker=metrics.AlarmTracker(window=4),
                seed=4, step_hz=15.0,
            )
            r1.run(n_matches=4, batch_size=4)
            self.assertEqual(r1._ep_counter, 4 + league.EVAL_MATCHES)
            self.assertEqual(r1._last_alarm_window, 1)

            r2 = roll.LeagueRunner(env, _StubResetSess(env), disp, td, seed=5, step_hz=15.0)
            self.assertEqual(r2._ep_counter, 4 + league.EVAL_MATCHES)
            self.assertEqual(r2._last_alarm_window, 1)
            self.assertEqual(r2.alarm_tracker.window, 4)
            s2 = r2.run(n_matches=4, batch_size=4)
            self.assertEqual(r2._last_alarm_window, 2)
            self.assertIsNotNone(s2["alarms"])
            rows = metrics.load_match_records(r2.matches_jsonl)
            erows = metrics.load_match_records(r2.eval_jsonl)
            ep_ids = [r["episode_id"] for r in rows + erows]
            self.assertEqual(len(ep_ids), len(set(ep_ids)))
            self.assertEqual(min(r["episode_id"] for r in rows[4:]), 4 + league.EVAL_MATCHES + 1)


if __name__ == "__main__":
    unittest.main()