"""Sword-obs live-path tests: 25-D obs through roll.run_match, offline. No game, no writes."""
from unittest import mock
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

from league import agent, fsm, league, metrics, roll, slots, train
from league.roll_test import MockMatchEnv, _StubResetSess
from tools import sword_obs


class FixedLearner:
    def __init__(self, obs_dim):
        self.obs_dim = obs_dim
        self.k = 3

    def act(self, obs, eps=0.0, rng=None):
        return 0


class SwordLiveEnv(MockMatchEnv):
    def read_fighters(self, bindings=None):
        out = super().read_fighters(bindings)
        for sl in (1, 2):
            r = out[sl]["rec"]
            r["dw1"] = fsm.LIVE_DW1
            r["dw98"] = 0
            r["spr"] = 300
            r["prev_x"] = r["x"] - 2.0
            r["prev_y"] = r["y"] - 1.5
            r["body"] = {"type": 74, "id": r["id"] + 1, "dw1": fsm.LIVE_DW1, "dw98": 0, "spr": 300,
                         "x": r["x"] + 2.0, "y": r["y"] + 1.0, "facing": r["facing"], "addr": 0x3000}
        return out


def _script():
    return [{'kill_slots': (2,)},
            {'kill_slots': (1,)},
            {'kill_slots': (1, 2)},
            {'room': 29},
            {'room': 29, 'dt_extra': 2}]


def _play(sword):
    env = SwordLiveEnv(_script())
    disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: None)
    opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
    learner = FixedLearner(sword_obs.DIM if sword else agent.OBS_DIM)
    replay = agent.ReplayBuffer(capacity=20, obs_dim=(sword_obs.DIM if sword else agent.OBS_DIM))
    row = roll.run_match(env, _StubResetSess(env), disp, 1, learner, opp,
                         replay=replay, rng=random.Random(1), mirror=True, train=True,
                         eps=0.0, t_max=1., batch_size=10_000, sword=sword)
    return row, replay


class SwordLiveTest(unittest.TestCase):
    def test_sword_obs_25d(self):
        row, replay = _play(True)
        _, plain_replay = _play(False)
        n = len(replay)
        self.assertEqual(row["outcome"], "timeout")
        self.assertEqual(n, len(plain_replay))
        self.assertGreater(n, 1)
        self.assertEqual(replay.obs.shape[1], sword_obs.DIM)
        self.assertEqual(replay.next_obs.shape[1], sword_obs.DIM)
        for i in range(n):
            self.assertTrue(np.isfinite(replay.obs[i]).all())
            self.assertTrue(np.isfinite(replay.next_obs[i]).all())
            self.assertTrue(np.array_equal(replay.obs[i][:10], plain_replay.obs[i]))
        for i in range(1, n):
            self.assertTrue(np.array_equal(replay.obs[i], replay.next_obs[i - 1]))
        learner_slot = row["learner_slot"]
        dir_of = {int(k): v for k, v in row["dir_of"].items()}
        d_me, d_opp = dir_of[learner_slot], dir_of[2 - learner_slot]
        for i in range(n):
            obs = replay.obs[i]
            self.assertEqual(obs[10], -2.)
            self.assertEqual(obs[11], 0.)
            self.assertAlmostEqual(obs[12], d_me * 0.25, places=6)
            self.assertAlmostEqual(obs[13], 0.1875, places=6)
            self.assertEqual(obs[14], 0.)
            self.assertEqual(obs[15], 0.)
            self.assertEqual(obs[16], -2.)
            self.assertEqual(obs[17], 0.)
            self.assertAlmostEqual(obs[18], d_opp * 0.25, places=6)
            self.assertAlmostEqual(obs[19], 0.1875, places=6)
            self.assertEqual(obs[22], 0.)
            self.assertEqual(obs[23], 0.)
            self.assertEqual(obs[24], 0.)


class SwordWarmStartTest(unittest.TestCase):
    def test_warm_start_grown_25d(self):
        parent = agent.DoubleDQN(obs_dim=agent.OBS_DIM, k=3, n_actions=agent.N_ACTIONS,
                                 hidden=(16,), seed=17)
        with tempfile.TemporaryDirectory() as td:
            p = str(Path(td) / 'v10.npz')
            parent.save(p)
            cfg = {"seed": 17, "numpy_seed": 17, "n_step": 1, "k": 3, "actions": agent.N_ACTIONS,
                   "gamma": 0.999, "obs_dim": sword_obs.DIM, "sword_obs": True,
                   "network": {"hidden": [16], "lr": 1e-4, "grad_clip": 10.0,
                               "batch_size": 4, "target_sync_every": 5000},
                   "warm_start": {"path": p, "sha256": metrics.file_sha256(p), "weights_only": True}}
            with mock.patch.object(train, 'V10_PATH', p), \
                 mock.patch.object(train, 'V10_SHA', metrics.file_sha256(p)):
                learner = train.make_learner(cfg)
            self.assertEqual(learner.obs_dim, sword_obs.DIM)
            self.assertEqual(learner.params[0][0].shape, (3 * sword_obs.DIM, 16))
            np.testing.assert_allclose(
                learner.params[0][0].reshape(3, sword_obs.DIM, 16)[:, :10],
                parent.params[0][0].reshape(3, agent.OBS_DIM, 16), atol=1e-12)
            self.assertTrue(np.all(learner.params[0][0].reshape(3, sword_obs.DIM, 16)[:, 10:] == 0.))
            np.testing.assert_array_equal(learner.params[0][1], parent.params[0][1])




def _plain_play():
    env = SwordLiveEnv(_script())
    disp = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: None)
    opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
    learner = FixedLearner(agent.OBS_DIM)
    replay = agent.ReplayBuffer(capacity=20, obs_dim=agent.OBS_DIM)
    row = roll.run_match(env, _StubResetSess(env), disp, 1, learner, opp,
                         replay=replay, rng=random.Random(1), mirror=True, train=True,
                         eps=0.0, t_max=1., batch_size=10_000)
    return row, replay


class SwordDefaultFalseTest(unittest.TestCase):
    def test_explicit_false_equals_default(self):
        row_a, replay_a = _play(False)
        row_b, replay_b = _plain_play()
        self.assertEqual(row_a, row_b)
        self.assertEqual(replay_a.obs.shape, replay_b.obs.shape)
        np.testing.assert_array_equal(replay_a.obs, replay_b.obs)
        np.testing.assert_array_equal(replay_a.next_obs, replay_b.next_obs)
        np.testing.assert_array_equal(replay_a.action, replay_b.action)
        np.testing.assert_array_equal(replay_a.reward, replay_b.reward)
        np.testing.assert_array_equal(replay_a.done, replay_b.done)


class SwordMirrorInvarianceTest(unittest.TestCase):
    def test_25d_mirror_invariance(self):
        X_MAX = fsm.X_MAX

        def rec(i, x, prev_x, facing, spr=300):
            return {"type": 155 if i == 100001 else 244, "id": int(i), "dw1": fsm.LIVE_DW1, "dw98": 0,
                    "spr": spr, "x": x, "y": 192.0, "facing": facing, "addr": 0x1000 + i,
                    "prev_x": prev_x, "prev_y": 190.5,
                    "body": {"type": 74, "id": i + 1, "dw1": fsm.LIVE_DW1, "dw98": 0, "spr": 300,
                             "x": x + 2.0, "y": 193.0, "facing": facing, "addr": 0x3000 + i,
                             "prev_x": x, "prev_y": 192.0}}

        me = rec(100001, 936.7, 934.7, 1.0)
        them = rec(100002, 1063.0, 1065.0, -1.0)
        blade = {"type": 65, "id": 100003, "dw1": fsm.LIVE_DW1, "dw98": 0, "spr": 211,
                 "x": 969.7, "y": 192.0, "facing": 0.0, "prev_x": 934.7, "prev_y": 192.0, "addr": 0x5000}

        def mir(r):
            m = dict(r)
            m["x"], m["prev_x"] = X_MAX - r["x"], X_MAX - r["prev_x"]
            m["facing"] = -r["facing"]
            b = dict(r["body"])
            b["x"], b["prev_x"] = X_MAX - b["x"], X_MAX - b["prev_x"]
            b["facing"] = -b["facing"]
            m["body"] = b
            return m

        m_blade = dict(blade)
        m_blade["x"], m_blade["prev_x"] = X_MAX - blade["x"], X_MAX - blade["prev_x"]

        me_b, them_b = mir(me), mir(them)
        base_a = agent.obs_vector(1, 1, me, them, 30, arrow_owner=1, t_remaining=45.0, t_max=90.0)
        base_b = agent.obs_vector(2, -1, me_b, them_b, 28, arrow_owner=2, t_remaining=45.0, t_max=90.0)
        rows_a = [me, them, me["body"], them["body"], blade]
        rows_b = [me_b, them_b, me_b["body"], them_b["body"], m_blade]
        obs_a = sword_obs.extend(base_a, rows_a, 155, 244, 1)
        obs_b = sword_obs.extend(base_b, rows_b, 155, 244, -1)
        np.testing.assert_allclose(base_a, base_b, atol=1e-6)
        np.testing.assert_allclose(obs_a, obs_b, atol=1e-6)
        # the sword features genuinely participate: guard/held/pose/action offsets are in-range constants,
        # velocity sign flips with the winder, and the blade lands at opposite dx correctly
        self.assertGreater(abs(obs_a[12]), 0.)
        self.assertGreater(abs(obs_a[18]), 0.)
        self.assertAlmostEqual(obs_a[22], 0.0825, places=6)


if __name__ == '__main__':
    unittest.main()
