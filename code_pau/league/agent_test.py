"""Offline unit tests for code_pau/league/agent.py."""
import os
import tempfile
import unittest
import numpy as np

from league import agent
from league.testkit import assert_line_cap


class AgentTest(unittest.TestCase):
    def test_line_cap_and_obs_vector(self):
        assert_line_cap(self, agent)

        p1 = {"x": 936.7, "y": 192.0, "facing": 1.0}
        p2 = {"x": 1063.0, "y": 192.0, "facing": -1.0}
        o_half = agent.obs_vector(1, 1, p1, p2, room_idx=30, arrow_owner=1, t_remaining=45.0, t_max=90.0)
        o_zero = agent.obs_vector(1, 1, p1, p2, room_idx=30, arrow_owner=2, t_remaining=-5.0, t_max=90.0)
        o_full = agent.obs_vector(1, 1, p1, p2, room_idx=30, arrow_owner=0, t_remaining=120.0, t_max=90.0)
        self.assertEqual(o_half.shape, (agent.OBS_DIM,))
        self.assertAlmostEqual(float(o_half[8]), 0.5, places=6)
        self.assertEqual(float(o_half[7]), 1.0)
        self.assertEqual(float(o_zero[8]), 0.0)
        self.assertEqual(float(o_zero[7]), -1.0)
        self.assertEqual(float(o_full[8]), 1.0)
        self.assertEqual(float(o_full[7]), 0.0)

    def test_episode_id_stack_boundary_clamping_and_ring_wrap(self):
        buf = agent.ReplayBuffer(capacity=12, obs_dim=2, k=4)
        for st in range(3):
            obs = np.array([1.0, float(st)], dtype=np.float32)
            nxt = np.array([1.0, float(st + 1)], dtype=np.float32)
            buf.push(episode_id=10, step_idx=st, room_id=29, obs=obs, action=1,
                     reward=0.0, next_obs=nxt, done=(st == 2), slot=1, opp_id="scripted_anchor")
        for st in range(5):
            obs = np.array([2.0, float(st)], dtype=np.float32)
            nxt = np.array([2.0, float(st + 1)], dtype=np.float32)
            buf.push(episode_id=20, step_idx=st, room_id=30, obs=obs, action=2,
                     reward=0.1, next_obs=nxt, done=(st == 4), slot=2, opp_id="snap_1")

        # Index 3 is (ep=20, step=0): every prefix frame must clamp to (2.0, 0.0), zero bleed from ep=10.
        s0, ns0 = buf.stack_at(3)
        np.testing.assert_allclose(s0, [2.0, 0.0, 2.0, 0.0, 2.0, 0.0, 2.0, 0.0])
        np.testing.assert_allclose(ns0, [2.0, 0.0, 2.0, 0.0, 2.0, 0.0, 2.0, 1.0])

        s1, _ = buf.stack_at(4)
        np.testing.assert_allclose(s1, [2.0, 0.0, 2.0, 0.0, 2.0, 0.0, 2.0, 1.0])
        s3, _ = buf.stack_at(6)
        np.testing.assert_allclose(s3, [2.0, 0.0, 2.0, 1.0, 2.0, 2.0, 2.0, 3.0])

        # live stack_obs matches ReplayBuffer clamping
        live = agent.stack_obs([np.array([2.0, 0.0]), np.array([2.0, 1.0])], k=4, obs_dim=2)
        np.testing.assert_allclose(live, s1)

        # Ring wrap: overwrite slots 0..3 with ep=30 (10 more frames -> total 18 in cap=12, ptr=6).
        buf2 = agent.ReplayBuffer(capacity=6, obs_dim=2, k=4)
        for st in range(8):
            buf2.push(30, st, 29, [3.0, float(st)], 0, 0.0, [3.0, float(st + 1)], False, 1, "a")
        # ptr=2 holds step=6,7,2,3,4,5 -> oldest retained frame is index 2 (step=2).
        # Stepping back from index 3 (step=3) must stop at index 2 (step=2) and NOT wrap across ptr=2 to step=7!
        s_wrap, _ = buf2.stack_at(3)
        np.testing.assert_allclose(s_wrap, [3.0, 2.0, 3.0, 2.0, 3.0, 2.0, 3.0, 3.0])

    def test_stratified_sample_counts_ring_wrap_fallback_and_proxy(self):
        buf = agent.ReplayBuffer(capacity=120, obs_dim=1, k=4)
        for i in range(120):
            buf.push(1, i, 29, np.array([float(i)], np.float32), i % 9, 0.05 if i % 12 == 1 else 0.0,
                     np.array([float(i + 1)], np.float32), i % 12 == 0, 1, "x")
        s, a, r, ns, d = buf.sample(64, rng=np.random.default_rng(7), stratify=True)
        self.assertEqual(s.shape[0], 64); self.assertEqual(d.shape[0], 64)
        self.assertGreaterEqual(int((d > 0.5).sum()), 8)
        self.assertGreaterEqual(int(((d <= 0.5) & (np.abs(r) >= 0.01)).sum()), 8)
        # fallback uniform when either stratum has fewer than 8 records
        buf2 = agent.ReplayBuffer(capacity=100, obs_dim=1, k=4)
        for i in range(100):
            buf2.push(1, i, 29, np.array([float(i)], np.float32), 0, 0.05 if i < 20 and i % 5 == 0 else 0.0,
                      np.array([float(i + 1)], np.float32), i < 2, 1, "x")
        s1 = buf2.sample(64, rng=np.random.default_rng(11), stratify=True)[0]
        s2 = buf2.sample(64, rng=np.random.default_rng(11), stratify=False)[0]
        np.testing.assert_array_equal(s1, s2)
        # ring wrap: only last 30 frames retained, >=8 done + >=8 non-terminal reward present
        wrap = agent.ReplayBuffer(capacity=30, obs_dim=1, k=4)
        for i in range(50):
            wrap.push(1, i, 29, np.array([float(i)], np.float32), 0, 0.05 if i % 3 == 1 else 0.0,
                      np.array([float(i + 1)], np.float32), i % 3 == 0, 1, "x")
        sw, aw, rw, nsw, dw = wrap.sample(24, rng=np.random.default_rng(5), stratify=True)
        self.assertEqual(sw.shape, (24, 4)); self.assertTrue(np.isfinite(sw).all())
        self.assertGreaterEqual(int((dw > 0.5).sum()), 8)
        self.assertGreaterEqual(int(((dw <= 0.5) & (np.abs(rw) >= 0.01)).sum()), 8)
        # ReplayProxy defaults to uniform sampling and forwards n_step/gamma; stratify=True still works
        sp, ap, rp, nsp, dp = agent.ReplayProxy(buf).sample(64, rng=np.random.default_rng(3))
        self.assertEqual(sp.shape, (64, 4)); self.assertEqual(dp.shape, (64,))
        sp_s, _, rp_s, _, dp_s = agent.ReplayProxy(buf, stratify=True).sample(64, rng=np.random.default_rng(3))
        self.assertGreaterEqual(int((dp_s > 0.5).sum()), 8)
        self.assertGreaterEqual(int(((dp_s <= 0.5) & (np.abs(rp_s) >= 0.01)).sum()), 8)
        sn, an, rn, nsn, dn, gn = agent.ReplayProxy(buf).sample(16, rng=np.random.default_rng(3), n_step=4, gamma=0.995)
        self.assertEqual(sn.shape, (16, 4)); self.assertEqual(gn.shape, (16,))

    def test_nstep_exact_episode_id_done_and_ring_wrap_boundaries(self):
        g = 0.995
        buf = agent.ReplayBuffer(capacity=40, obs_dim=2, k=2)
        # Episode 1: 3 steps (done at step 2); Episode 2: 20 steps (done at step 19)
        for st in range(3):
            buf.push(1, st, 29, [1.0, float(st)], 1, 0.2 * (st + 1), [1.0, float(st + 1)], st == 2, 1, "scripted_anchor")
        for st in range(20):
            rew = -1.0 if st == 19 else (0.05 if st == 5 else 0.0)
            buf.push(2, st, 29, [2.0, float(st)], 2, rew, [2.0, float(st + 1)], st == 19, 2, "s2_anchor")

        # Ep 1 idx=0: only 3 steps before done=True -> stops at step 2 with zero leakage from Ep 2
        s0, r0, ns0, d0, disc0 = buf.nstep_at(0, n_step=15, gamma=g)
        self.assertAlmostEqual(r0, 0.2 + g * 0.4 + (g ** 2) * 0.6, places=6)
        self.assertEqual(d0, 1.0); self.assertEqual(disc0, 0.0)
        np.testing.assert_allclose(ns0, [1.0, 2.0, 1.0, 3.0])

        # Ep 2 idx=3 (step=0): full 15 steps (0..14), boots at step=15 stack with gamma**15
        s3, r3, ns3, d3, disc3 = buf.nstep_at(3, n_step=15, gamma=g)
        self.assertAlmostEqual(r3, (g ** 5) * 0.05, places=6)
        self.assertEqual(d3, 0.0); self.assertAlmostEqual(disc3, g ** 15, places=9)
        np.testing.assert_allclose(ns3, buf.stack_at(3 + 15)[0])

        # Ep 2 idx=13 (step=10): 10 steps to done=True at step=19 -> boot_done=1.0, discount=0.0
        _, r13, ns13, d13, disc13 = buf.nstep_at(13, n_step=15, gamma=g)
        self.assertAlmostEqual(r13, (g ** 9) * (-1.0), places=6)
        self.assertEqual(d13, 1.0); self.assertEqual(disc13, 0.0)
        np.testing.assert_allclose(ns13, [2.0, 19.0, 2.0, 20.0])

        # Ring wrap truncation: push 10 frames of ep=3 into cap=6 (ptr=4 -> oldest is idx=4 step=4, newest is idx=3 step=9)
        wrap = agent.ReplayBuffer(capacity=6, obs_dim=2, k=2)
        for st in range(10):
            wrap.push(3, st, 29, [3.0, float(st)], 0, 0.1, [3.0, float(st + 1)], False, 1, "a")
        # From idx=2 (step=8), only 1 forward step (idx=3 step=9) before ptr=4: must NOT wrap into idx=4 (step=4)!
        _, rw, nsw, dw, discw = wrap.nstep_at(2, n_step=15, gamma=g)
        self.assertAlmostEqual(rw, 0.1 + g * 0.1, places=6)
        self.assertEqual(dw, 0.0); self.assertAlmostEqual(discw, g ** 2, places=9)
        np.testing.assert_allclose(nsw, [3.0, 9.0, 3.0, 10.0])

        # step_idx gap: ep=4 jumps step 1 -> step 5, must stop at step 1
        gap = agent.ReplayBuffer(capacity=10, obs_dim=2, k=2)
        gap.push(4, 0, 29, [4.0, 0.0], 0, 0.2, [4.0, 1.0], False, 1, "a")
        gap.push(4, 1, 29, [4.0, 1.0], 0, 0.3, [4.0, 2.0], False, 1, "a")
        gap.push(4, 5, 29, [4.0, 5.0], 0, 9.0, [4.0, 6.0], True, 1, "a")
        _, rg, nsg, dg, discg = gap.nstep_at(0, n_step=15, gamma=g)
        self.assertAlmostEqual(rg, 0.2 + g * 0.3, places=6)
        self.assertEqual(dg, 0.0); self.assertAlmostEqual(discg, g ** 2, places=9)
        np.testing.assert_allclose(nsg, [4.0, 1.0, 4.0, 2.0])

    def test_double_dqn_gradients_finite_diff(self):
        dqn = agent.DoubleDQN(obs_dim=3, k=2, n_actions=4, hidden=(6, 5), gamma=0.999, seed=7)
        rng = np.random.default_rng(11)
        # Perturb target away from online so online!=target
        for tw, tb in dqn.target_params:
            tw += rng.normal(0.0, 0.2, size=tw.shape)
            tb += rng.normal(0.0, 0.1, size=tb.shape)
        s = rng.normal(0.0, 1.0, size=(5, 6))
        ns = rng.normal(0.0, 1.0, size=(5, 6))
        act = np.array([0, 2, 1, 3, 2])
        rew = np.array([0.1, -0.5, 1.0, 0.0, -0.15])
        dn = np.ones(5)  # fixed terminal targets verify exact semi-gradient MLP backprop

        _, grads, _ = dqn.compute_loss_and_grads(s, act, rew, ns, dn)
        eps = 1e-6
        for li in range(len(dqn.params)):
            for p_idx in (0, 1):
                arr = dqn.params[li][p_idx]
                g_num = np.zeros_like(arr)
                it = np.nditer(arr, flags=["multi_index"])
                while not it.finished:
                    ix = it.multi_index
                    orig = arr[ix]
                    arr[ix] = orig + eps
                    lp, _, _ = dqn.compute_loss_and_grads(s, act, rew, ns, dn)
                    arr[ix] = orig - eps
                    lm, _, _ = dqn.compute_loss_and_grads(s, act, rew, ns, dn)
                    arr[ix] = orig
                    g_num[ix] = (lp - lm) / (2.0 * eps)
                    it.iternext()
                np.testing.assert_allclose(grads[li][p_idx], g_num, atol=1e-5, rtol=1e-4)

    def test_double_dqn_step_bootstrap_and_target_sync(self):
        dqn = agent.DoubleDQN(obs_dim=2, k=2, n_actions=3, hidden=(16, 16), gamma=0.999, lr=1e-2,
                              target_sync_every=3, seed=3)
        buf = agent.ReplayBuffer(capacity=100, obs_dim=2, k=2)
        for ep in range(12):
            buf.push(ep, 0, 29, [1.0, 0.0], 2, 1.0, [0.0, 0.0], True, 1, "scripted_anchor")
            buf.push(ep, 1, 29, [1.0, 0.0], 0, -1.0, [0.0, 0.0], True, 1, "scripted_anchor")
            buf.push(ep, 2, 29, [-1.0, 0.0], 0, 1.0, [0.0, 0.0], True, 1, "scripted_anchor")
            buf.push(ep, 3, 29, [-1.0, 0.0], 2, -1.0, [0.0, 0.0], True, 1, "scripted_anchor")

        # Verify done=1 zeroes bootstrap: perturbing next_states changes nothing on terminal rows.
        s = np.array([[1.0, 0.0, 1.0, 0.0]])
        ns_a = np.array([[5.0, 5.0, 5.0, 5.0]])
        ns_b = np.array([[-9.0, 2.0, -9.0, 2.0]])
        l_a, _, _ = dqn.compute_loss_and_grads(s, [2], [1.0], ns_a, [1.0])
        l_b, _, _ = dqn.compute_loss_and_grads(s, [2], [1.0], ns_b, [1.0])
        self.assertAlmostEqual(l_a, l_b, places=12)

        # Verify Double-DQN decoupling: online selects argmax (a=1), target evaluates at a=1 (not max_a target).
        d_dec = agent.DoubleDQN(obs_dim=1, k=1, n_actions=3, hidden=(4, 4), gamma=0.999, seed=1)
        for w, b in d_dec.params:
            w.fill(0.0); b.fill(0.0)
        for w, b in d_dec.target_params:
            w.fill(0.0); b.fill(0.0)
        d_dec.params[-1][1][:] = [0.1, 0.9, 0.2]          # online argmax(s') = 1, Q_online(s, 0) = 0.1
        d_dec.target_params[-1][1][:] = [5.0, 0.4, 0.0]   # target[1] = 0.4 != max(target)=5.0
        expected_target = 0.0 + 0.999 * 0.4
        expected_loss = 0.5 * (0.1 - expected_target) ** 2
        got_loss, _, _ = d_dec.compute_loss_and_grads([[0.0]], [0], [0.0], [[0.0]], [0.0])
        self.assertAlmostEqual(got_loss, expected_loss, places=12)

        rng = np.random.default_rng(5)
        losses = [dqn.train_step(buf, batch_size=16, rng=rng)["loss"] for _ in range(50)]
        self.assertLess(losses[-1], losses[0] * 0.25)
        self.assertEqual(dqn.act(np.array([1.0, 0.0, 1.0, 0.0]), eps=0.0), 2)
        self.assertEqual(dqn.act(np.array([-1.0, 0.0, -1.0, 0.0]), eps=0.0), 0)

        # Target sync check at step 51 (divisible by 3)
        self.assertEqual(dqn.train_steps, 50)
        dqn.train_step(buf, batch_size=8, rng=rng)
        for (w, b), (tw, tb) in zip(dqn.params, dqn.target_params):
            np.testing.assert_allclose(w, tw)
            np.testing.assert_allclose(b, tb)

    def test_save_and_load_roundtrip(self):
        dqn = agent.DoubleDQN(obs_dim=agent.OBS_DIM, k=4, n_actions=agent.N_ACTIONS, gamma=0.995, n_step=15, seed=9)
        s = np.ones((4, agent.OBS_DIM * 4), dtype=np.float32) * 0.25
        ns = np.ones((4, agent.OBS_DIM * 4), dtype=np.float32) * 0.5
        dqn.update_batch(s, [0, 1, 2, 3], [0.1, -0.05, 1.0, -0.5], ns, [0.0, 0.0, 1.0, 1.0], discounts=[0.995**15, 0.995**15, 0.0, 0.0])

        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "ckpt.npz")
            dqn.save(p)
            loaded = agent.DoubleDQN.load(p)
            self.assertEqual(loaded.train_steps, 1)
            self.assertEqual(loaded.n_step, 15)
            self.assertAlmostEqual(loaded.gamma, 0.995)
            self.assertEqual(agent.learner_hash(dqn), agent.learner_hash(loaded))
            self.assertNotEqual(agent.learner_hash(dqn), agent.learner_hash(agent.DoubleDQN(obs_dim=agent.OBS_DIM, k=4, n_actions=agent.N_ACTIONS, gamma=0.995, n_step=1, seed=9)))
            np.testing.assert_allclose(dqn.q_values(s), loaded.q_values(s))
            np.testing.assert_allclose(dqn.q_values(s, target=True), loaded.q_values(s, target=True))

            # Backwards compatibility: legacy 5-element meta (S2 anchor) loads with n_step=1
            p5 = os.path.join(td, "s2_legacy.npz")
            with np.load(p) as z:
                d = {k: z[k] for k in z.files}
            d["meta"] = d["meta"][:5]
            np.savez(p5, **d)
            leg = agent.DoubleDQN.load(p5)
            self.assertEqual(leg.n_step, 1)


if __name__ == "__main__":
    unittest.main()