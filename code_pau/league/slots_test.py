"""Offline unit tests for code_pau/league/slots.py."""
import random
import unittest

import numpy as np

from league import fsm, slots
from league.testkit import assert_line_cap


class SlotsTest(unittest.TestCase):
    def test_line_cap_and_constants(self):
        assert_line_cap(self, slots)
        self.assertEqual(slots.HOLD_MS, 80)

    def test_dynamic_dir_of_slot_both_sides(self):
        dir_of, end_of, end_slot = slots.bind_match_dirs({1: 936.7, 2: 1063.0})
        self.assertEqual(dir_of, {1: 1, 2: -1})
        self.assertEqual(end_of, {1: 32, 2: 26})
        self.assertEqual(end_slot, {32: 1, 26: 2})
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 20], end_slot), 1)
        self.assertEqual(fsm.has_ended([29, 28, 27, 26, 20], end_slot), 2)

        dir_of2, end_of2, end_slot2 = slots.bind_match_dirs({1: 1063.0, 2: 936.7})
        self.assertEqual(dir_of2, {2: 1, 1: -1})
        self.assertEqual(end_of2, {2: 32, 1: 26})
        self.assertEqual(end_slot2, {32: 2, 26: 1})
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 20], end_slot2), 2)
        self.assertEqual(fsm.has_ended([29, 28, 27, 26, 20], end_slot2), 1)

        with self.assertRaises(ValueError):
            slots.bind_match_dirs({1: 936.7, 2: 940.0})

    def test_pbrs_terminal_boundary_and_room33(self):
        self.assertEqual(slots.arena_d(33, 1), 0)
        self.assertEqual(slots.arena_d(33, -1), 0)
        gamma = 0.999
        path = [(29, 30, False), (30, 31, False), (31, 32, False), (32, 20, True)]
        disc_sum = sum((gamma ** t) * slots.pbrs_room_reward(r0, r1, 1, done=d, gamma=gamma)
                       for t, (r0, r1, d) in enumerate(path))
        self.assertAlmostEqual(disc_sum, 0.0, places=9)
        self.assertAlmostEqual(slots.pbrs_room_reward(32, 32, 1, done=True, gamma=gamma), -0.45, places=9)

    def test_cont_trunc_pbrs_c0_clamping_timeout_and_1d_sanity(self):
        import math, numpy as np
        from league import league
        # C0 doorway continuity for both dir=+1 and dir=-1
        for rm_a, rm_b in ((29, 30), (30, 31), (31, 32)):
            self.assertAlmostEqual(league.potential_cont(rm_a, 1.0, 1), league.potential_cont(rm_b, 0.0, 1), places=12)
        for rm_a, rm_b in ((29, 28), (28, 27), (27, 26)):
            self.assertAlmostEqual(league.potential_cont(rm_a, 1.0, -1), league.potential_cont(rm_b, 0.0, -1), places=12)
        # Clamping, bounds, room 33, terminal vs timeout truncation
        self.assertEqual(league.potential_cont(32, 1.5, 1), league.potential_cont(32, 1.0, 1))
        self.assertEqual(league.potential_cont(26, -0.5, 1), league.potential_cont(26, 0.0, 1))
        self.assertAlmostEqual(league.potential_cont(32, 1.0, 1), 0.525, places=12)
        self.assertAlmostEqual(league.potential_cont(26, 0.0, 1), -0.525, places=12)
        self.assertEqual(league.potential_cont(33, 0.8, 1), 0.0)
        self.assertEqual(league.potential_cont(30, 0.9, 1, done=True, outcome="win"), 0.0)
        self.assertEqual(league.potential_cont(30, 0.9, 1, done=True, outcome="loss"), 0.0)
        self.assertEqual(league.potential_cont(30, 0.9, 1, done=True, outcome="aborted"), 0.0)
        self.assertAlmostEqual(league.potential_cont(30, 0.9, 1, done=True, outcome="timeout"),
                               league.potential_cont(30, 0.9, 1), places=12)
        g = 0.999
        # Timeout at rm=30 must not suffer a -0.15/-0.223 cliff and must beat timeout at rm=29
        r_to30 = league.pbrs_cont_reward(30, 0.5, 30, 0.5, 1, done=True, outcome="timeout", gamma=g)
        self.assertGreater(r_to30, -0.01)
        self.assertLess(slots.pbrs_room_reward(30, 20, 1, done=True, gamma=g), -0.14)
        for path, out in (
            ([(29, 0.53), (30, 0.2), (31, 0.6), (32, 0.95)], "win"),
            ([(29, 0.53), (28, 0.8), (27, 0.3), (26, 0.05)], "loss"),
            ([(29, 0.53), (29, 0.6), (29, 0.5)], "timeout"),
            ([(29, 0.53), (30, 0.2), (30, 0.7)], "timeout"),
        ):
            ds = 0.0
            for t in range(len(path) - 1):
                (ra, pa), (rb, pb) = path[t], path[t + 1]
                d = t == len(path) - 2
                ds += (g ** t) * league.pbrs_cont_reward(ra, pa, rb, pb, 1, done=d, outcome=(out if d else None), gamma=g)
            p0 = league.potential_cont(path[0][0], path[0][1], 1)
            pT = league.potential_cont(path[-1][0], path[-1][1], 1, done=True, outcome=out)
            self.assertAlmostEqual(ds, (g ** (len(path) - 1)) * pT - p0, places=12)
        # 1D corridor sanity: s3_v9 (room_zero, g=0.995, k=0.05) fails; S3-v10 (cont_trunc, g=0.999, k=0.0) passes >= 2 sigma
        rng = np.random.default_rng(42)
        def sim(pol):
            eps = []
            for _ in range(200):
                d, x, ar, tr, out = 0, 0.5, 1, [], "timeout"
                for t in range(1350):
                    k, p = 0, rng.random()
                    if pol == "scripted":
                        dx = (0.008 if ar == 1 else -0.003) + rng.normal(0, 0.004)
                        if p < 0.0035: k, ar = 1, 1
                        elif p < 0.0060: k, ar = -1, -1
                    elif pol == "random":
                        dx = rng.normal(0, 0.008)
                        if p < 0.0015: k, ar = 1, 1
                        elif p < 0.0030: k, ar = -1, -1
                    else:
                        dx = -0.01 * (x - 0.5) - 0.05 * d + rng.normal(0, 0.003)
                        if p < 0.011: k, ar = 1, 1
                        elif p < 0.012: k, ar = -1, -1
                    nx, nd, done = x + dx, d, False
                    if nx >= 1.0:
                        if d == 3: out, done, nx = "win", True, 1.0
                        else: nd, nx = d + 1, 0.0
                    elif nx <= 0.0:
                        if d == -3: out, done, nx = "loss", True, 0.0
                        else: nd, nx = d - 1, 1.0
                    if t == 1349 and not done: out, done = "timeout", True
                    tr.append((d, x, nd, nx, k, done, out)); d, x = nd, nx
                    if done: break
                eps.append(tr)
            return eps
        data = {p: sim(p) for p in ("scripted", "random", "farmer")}
        def zscores(kind, gamma, rk):
            vals = {}
            for p, eps in data.items():
                gs = []
                for tr in eps:
                    G = 0.0
                    for t, (d, x, nd, nx, k, done, out) in enumerate(tr):
                        rr = (league.pbrs_cont_reward(29 + d, x, 29 + nd, nx, 1, done=done, outcome=out, gamma=gamma)
                              if kind == "cont_trunc" else slots.pbrs_room_reward(29 + d, 20 if done else 29 + nd, 1, done=done, gamma=gamma))
                        rt = (1.0 if out == "win" else -1.0) if done else 0.0
                        G += (gamma ** t) * (rr + rk * k + rt)
                    gs.append(G)
                vals[p] = np.array(gs)
            def z(a, b): return float((a.mean() - b.mean()) / math.sqrt(0.5 * (a.var(ddof=1) + b.var(ddof=1))))
            return z(vals["scripted"], vals["random"]), z(vals["scripted"], vals["farmer"])
        z_old_sr, z_old_sf = zscores("room_zero", 0.995, 0.05)
        z_new_sr, z_new_sf = zscores("cont_trunc", 0.999, 0.0)
        self.assertLess(z_old_sr, 2.0); self.assertLess(z_old_sf, 0.0)
        self.assertGreaterEqual(z_new_sr, 2.0); self.assertGreaterEqual(z_new_sf, 2.0)

    def test_action_keys_canonical_mapping(self):
        self.assertEqual(slots.action_keys(1, "advance", 1), (("d",), ()))
        self.assertEqual(slots.action_keys(1, "advance", -1), (("a",), ()))
        self.assertEqual(slots.action_keys(1, "retreat", 1), (("a",), ()))
        self.assertEqual(slots.action_keys(2, "advance", -1), (("Left",), ()))
        self.assertEqual(slots.action_keys(2, "advance", 1), (("Right",), ()))
        self.assertEqual(slots.action_keys(2, "advance_attack", -1), (("Left", "m"), ("m",)))
        self.assertEqual(slots.action_keys(1, "jump", 1), (("g",), ("g",)))

    def test_mirror_invariance_obs_and_scripted(self):
        p1_left = {"x": 936.7, "y": 192.0, "facing": 1.0}
        p2_right = {"x": 1063.0, "y": 192.0, "facing": -1.0}
        obs_a = slots.canonical_obs(1, 1, p1_left, p2_right, room_idx=30, arrow_owner=1, t_remaining=45.0, t_max=90.0)

        p2_mir = {"x": fsm.X_MAX - 936.7, "y": 192.0, "facing": -1.0}
        p1_mir = {"x": fsm.X_MAX - 1063.0, "y": 192.0, "facing": 1.0}
        obs_b = slots.canonical_obs(2, -1, p2_mir, p1_mir, room_idx=28, arrow_owner=2, t_remaining=45.0, t_max=90.0)

        np.testing.assert_allclose(obs_a, obs_b, atol=1e-6)
        for step in range(20):
            self.assertEqual(slots.scripted_action(obs_a, step), slots.scripted_action(obs_b, step))

    def test_dispatcher_atomic_batching_hold_ms_and_impulsive(self):
        sent = []
        disp = slots.SlotDispatcher(pid=1234, hold_ms=80, send_fn=lambda cmds: sent.append(list(cmds)))
        dir_of = {1: 1, 2: -1}

        c0 = disp.apply({1: "advance", 2: "advance_attack"}, dir_of, now=0.000)
        self.assertEqual(c0, ["kd d", "kd Left", "kd m"])

        # At t=0.050 (< 80 ms), neither 'd' nor 'm' may release yet; 'a' is blocked while 'd' is held.
        c1 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.050)
        self.assertEqual(c1, [])
        self.assertEqual(disp.held, {1: {"d"}, 2: {"Left", "m"}})

        # At t=0.085 (>= 80 ms), 'd' and impulsive 'm' release, 'a' engages cleanly, 'm' stays off.
        c2 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.085)
        self.assertEqual(c2, ["ku d", "ku m", "kd a"])
        self.assertEqual(disp.held, {1: {"a"}, 2: {"Left"}})
        self.assertFalse({"a", "d"}.issubset(disp.held[1]))

        # At t=0.150, re-selecting advance_attack re-triggers 'kd m'.
        c3 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.150)
        self.assertEqual(c3, ["kd m"])

        crel = disp.release_all()
        self.assertEqual(set(crel), {"ku Left", "ku a", "ku m"})
        self.assertEqual(disp.held, {1: set(), 2: set()})

    def test_choose_slots_balanced_and_mirror(self):
        self.assertEqual(slots.choose_slots(mirror=True), (1, 2))
        rng = random.Random(42)
        picks = [slots.choose_slots(rng=rng)[0] for _ in range(200)]
        self.assertGreater(picks.count(1), 70)
        self.assertGreater(picks.count(2), 70)

    def test_norm_face_handles_none_nan_and_out_of_range(self):
        for bad in (None, float("nan"), float("inf"), 2.5, -2.5):
            obs = slots.canonical_obs(
                1, -1, {"x": 950.0, "y": 192.0, "facing": bad},
                {"x": 1050.0, "y": 192.0, "facing": -1.0}, room_idx=29,
            )
            self.assertTrue(np.isfinite(obs).all())
            self.assertEqual(float(obs[4]), 0.0)
            self.assertEqual(float(obs[5]), 1.0)


if __name__ == "__main__":
    unittest.main()
