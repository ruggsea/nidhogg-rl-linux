import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np
from league import agent, league, metrics, roll, slots, train
from league.train_test import make_baseline
from tools import baseline_runs, stream_train as stream
from tools.paired_train_test import PairTests


def fill(buf, rng, episodes, longest=60):
    for ep in range(episodes):
        n = int(rng.integers(1, longest))
        for j in range(n):
            buf.push(ep, j, 29, rng.random(10), int(rng.integers(9)), float(rng.normal()), rng.random(10), j == n-1, 1, 'x')


class ReplayTests(unittest.TestCase):
    def test_same_batches_as_the_slow_version(self):
        for capacity, episodes in ((5000, 40), (400, 40), (37, 9)):  # not full, wrapped many times, tiny
            fast, slow = stream.FastReplay(capacity=capacity), agent.ReplayBuffer(capacity=capacity)
            for buf in (fast, slow):
                fill(buf, np.random.default_rng(3), episodes)
            a, b = np.random.default_rng(5), np.random.default_rng(5)
            for _ in range(30):
                for x, y in zip(fast.sample(64, rng=a, n_step=15, gamma=.999), slow.sample(64, rng=b, n_step=15, gamma=.999)):
                    np.testing.assert_array_equal(x, y)
                    self.assertEqual(x.dtype, y.dtype)

    def test_rng_state_stays_the_same(self):
        fast, slow = stream.FastReplay(capacity=300), agent.ReplayBuffer(capacity=300)
        for buf in (fast, slow):
            fill(buf, np.random.default_rng(1), 20)
        a, b = np.random.default_rng(5), np.random.default_rng(5)
        fast.sample(64, rng=a, n_step=15), slow.sample(64, rng=b, n_step=15)
        self.assertEqual(a.bit_generator.state, b.bit_generator.state)


class SideTests(unittest.TestCase):
    def test_both_sides_match_what_was_played(self):
        """A match through the real match code: the log must give back both players' inputs, moves and rewards."""
        from league.roll_test import MockMatchEnv, _StubResetSess
        from tools.live_positions_test import rec
        cfg = dict(gamma=.999, obs_dim=10, r_kill=.05, r_death=-.02, terminal={'win': 1., 'loss': -1., 'timeout': -1.})
        learner, copy = agent.DoubleDQN(seed=1), agent.DoubleDQN(seed=2)
        for seed in range(6):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                end = {'room': 32 if seed % 2 else 26}
                env = MockMatchEnv([{}, {}, {'room': 30}, {}, {'room': 29}, {}, {}, {}] + [end, {'room': 20}])
                env.position_dir, env.position_attempt = tmp, '7'
                env.read_fighters = lambda b, env=env: {
                    1: {'rec': rec(100001 + int(env.step >= 2), 155, x=900 + 9*env.step, live=env.step != 1)},
                    2: {'rec': rec(100003, 244, x=1000 - 7*env.step)}}
                env.repin = lambda slot, r: r
                env.rebind = lambda slot, b, **kw: rec(100010+slot, b['type_of'][slot], 200*slot)
                sent, seen = Mock(), agent.ReplayProxy(agent.ReplayBuffer(capacity=50))
                opp = league.Opponent(opp_id='copy_m100', kind='snapshot')
                given = []
                act = copy.act
                with patch.object(copy, 'act', lambda s, **kw: (given.append(s), act(s, **kw))[1]):
                    row = roll.run_match(env, _StubResetSess(env), sent, 1, learner, opp, opp_policy=copy, replay=seen,
                                         rng=roll.random.Random(seed), eps=0., tick_fn=Mock(), gamma=.999, r_kill=.05,
                                         r_death=-.02, terminal=cfg['terminal'])
                records = [json.loads(x) for x in next(Path(tmp).glob('*.jsonl')).open()]
                own, other = row['learner_slot'], 3 - row['learner_slot']
                for a, b in zip(stream.side(cfg, row, records, own, learner, 1), seen.trs, strict=True):
                    self.assertEqual((*a[:3], a[4], *a[7:9]), (*b[:3], b[4], *b[7:9]))
                    np.testing.assert_array_equal(a[3], b[3]); np.testing.assert_array_equal(a[6], b[6])
                    self.assertAlmostEqual(a[5], b[5], places=6)
                theirs = stream.side(cfg, row, records, other, copy, 5)
                played = [c.args[0][other] for c in sent.apply.call_args_list]
                self.assertEqual([t[4] for t in theirs], played[:len(theirs)])
                self.assertEqual(len(theirs), row['steps'])
                for k, t in enumerate(theirs):
                    np.testing.assert_array_equal(t[3], given[k][-10:])
                if row['outcome'] != 'timeout':
                    self.assertGreater((1 if row['outcome'] == 'loss' else -1) * theirs[-1][5], .5)

    def test_sword_frames_match_what_was_played(self):
        """25-D sword path: the log reconstructs both sides exactly, like the 10-D test."""
        from league.roll_test import MockMatchEnv, _StubResetSess
        cfg = dict(gamma=.999, obs_dim=25, sword_obs=True, r_kill=.05, r_death=-.02, terminal={'win': 1., 'loss': -1., 'timeout': -1.})

        def sword_rec(rid, kind, x):
            body = dict(addr=rid*512+1, id=rid+1, type=74, x=x, y=192.0, facing=1.0, spr=255, dw1=0x6FFF)
            return dict(addr=rid*512, id=rid, type=kind, x=x, y=192.0, facing=1.0, spr=255,
                        dw1=0x6FFF, prev_x=x-1.0, prev_y=192.0, body=body)

        learner, copy = agent.DoubleDQN(obs_dim=25, seed=1), agent.DoubleDQN(obs_dim=25, seed=2)
        for seed in range(3):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                end = {'room': 32 if seed % 2 else 26}
                env = MockMatchEnv([{}, {}, {'room': 30}, {}, {'room': 29}, {}, {}, {}] + [end, {'room': 20}])
                env.position_dir, env.position_attempt = tmp, '7'
                env.read_fighters = lambda b, env=env: {
                    1: {'rec': sword_rec(100001 + int(env.step >= 2), 155, x=900 + 9*env.step)},
                    2: {'rec': sword_rec(100003, 244, x=1000 - 7*env.step)}}
                env.repin = lambda slot, r: r
                env.rebind = lambda slot, b, **kw: sword_rec(100010+slot, b['type_of'][slot], 200*slot)
                sent = Mock()
                seen = agent.ReplayProxy(agent.ReplayBuffer(capacity=50, obs_dim=25))
                opp = league.Opponent(opp_id='copy_m100', kind='snapshot')
                given = []
                act = copy.act
                with patch.object(copy, 'act', lambda s, **kw: (given.append(s), act(s, **kw))[1]):
                    row = roll.run_match(env, _StubResetSess(env), sent, 1, learner, opp, opp_policy=copy,
                                         replay=seen, rng=roll.random.Random(seed), eps=0., tick_fn=Mock(),
                                         gamma=.999, r_kill=.05, r_death=-.02, terminal=cfg['terminal'], sword=True)
                records = [json.loads(x) for x in next(Path(tmp).glob('*.jsonl')).open()]
                own, other = row['learner_slot'], 3 - row['learner_slot']
                for a, b in zip(stream.side(cfg, row, records, own, learner, 1), seen.trs, strict=True):
                    np.testing.assert_array_equal(a[3], b[3]); np.testing.assert_array_equal(a[6], b[6])
                    np.testing.assert_array_equal(a[3].shape, (25,))
                    self.assertEqual(a[4], b[4]); self.assertAlmostEqual(a[5], b[5], places=6)
                theirs = stream.side(cfg, row, records, other, copy, 5)
                played = [c.args[0][other] for c in sent.apply.call_args_list]
                self.assertEqual([t[4] for t in theirs], played[:len(theirs)])
                self.assertEqual(len(theirs), row['steps'])
                for k, t in enumerate(theirs):
                    np.testing.assert_array_equal(t[3], given[k][-25:])

    def test_geometry_frames_match_what_was_played(self):
        """29-D geometry path: the log reconstructs both sides exactly, like the sword test."""
        from league.roll_test import MockMatchEnv, _StubResetSess
        cfg = dict(gamma=.999, obs_dim=29, sword_obs=True, geometry_obs=True, r_kill=.05, r_death=-.02, terminal={'win': 1., 'loss': -1., 'timeout': -1.})

        def sword_rec(rid, kind, x):
            body = dict(addr=rid*512+1, id=rid+1, type=74, x=x, y=192.0, facing=1.0, spr=255, dw1=0x6FFF)
            return dict(addr=rid*512, id=rid, type=kind, x=x, y=192.0, facing=1.0, spr=255,
                        dw1=0x6FFF, prev_x=x-1.0, prev_y=192.0, body=body)

        learner, copy = agent.DoubleDQN(obs_dim=29, seed=1), agent.DoubleDQN(obs_dim=29, seed=2)
        for seed in range(3):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                end = {'room': 32 if seed % 2 else 26}
                env = MockMatchEnv([{}, {}, {'room': 30}, {}, {'room': 29}, {}, {}, {}] + [end, {'room': 20}])
                env.position_dir, env.position_attempt = tmp, '7'
                env.read_fighters = lambda b, env=env: {
                    1: {'rec': sword_rec(100001 + int(env.step >= 2), 155, x=900 + 9*env.step)},
                    2: {'rec': sword_rec(100003, 244, x=1000 - 7*env.step)}}
                env.repin = lambda slot, r: r
                env.rebind = lambda slot, b, **kw: sword_rec(100010+slot, b['type_of'][slot], 200*slot)
                sent = Mock()
                seen = agent.ReplayProxy(agent.ReplayBuffer(capacity=50, obs_dim=29))
                opp = league.Opponent(opp_id='copy_m100', kind='snapshot')
                given = []
                act = copy.act
                with patch.object(copy, 'act', lambda s, **kw: (given.append(s), act(s, **kw))[1]):
                    row = roll.run_match(env, _StubResetSess(env), sent, 1, learner, opp, opp_policy=copy,
                                         replay=seen, rng=roll.random.Random(seed), eps=0., tick_fn=Mock(),
                                         gamma=.999, r_kill=.05, r_death=-.02, terminal=cfg['terminal'],
                                         sword=True, geometry=True)
                records = [json.loads(x) for x in next(Path(tmp).glob('*.jsonl')).open()]
                own, other = row['learner_slot'], 3 - row['learner_slot']
                for a, b in zip(stream.side(cfg, row, records, own, learner, 1), seen.trs, strict=True):
                    np.testing.assert_array_equal(a[3], b[3]); np.testing.assert_array_equal(a[6], b[6])
                    self.assertEqual(a[3].shape, (29,))
                    self.assertEqual(a[4], b[4]); self.assertAlmostEqual(a[5], b[5], places=6)
                played = [c.args[0][other] for c in sent.apply.call_args_list]
                theirs = stream.side(cfg, row, records, other, copy, 5)
                self.assertEqual(len(theirs), row['steps'])
                self.assertEqual([t[4] for t in theirs], played[:len(theirs)])
                for k, t in enumerate(theirs):
                    np.testing.assert_array_equal(t[3], given[k][-29:])
                    self.assertEqual(t[3].shape, (29,))

    def test_sword_side_unreadable_other_slot_uses_last_seen_type(self):
        """A swapped match whose other fighter goes unreadable mid-match still builds frames.

        The reset table is fixed {1: 155, 2: 244}; the game picks the actual binding per match,
        so a match with slot 1 = 244 and slot 2 = 155 must not crash when slot 2's record is
        unreadable -- the recorded type of that slot is used instead.
        """
        cfg = dict(gamma=.999, obs_dim=25, sword_obs=True, r_kill=.05, r_death=-.02,
                   terminal={'win': 1., 'loss': -1., 'timeout': -1.})

        def players(slot1_type, slot2_type, live1=True, live2=True):
            def player(slot, kind, x, live):
                rid = 1000 + slot * 100 + int(round(x))
                body = {'id': rid + 1, 'type': 74, 'x': x, 'y': 190.0, 'facing': 1.0, 'spr': 255,
                        'dw1': 0x6FFF, 'prev_x': x - 1, 'prev_y': 190.0}
                used = {'id': rid, 'type': kind, 'x': x, 'y': 190.0, 'facing': 1.0, 'spr': 512,
                        'dw1': 0x6FFF, 'dw98': 0xFF, 'prev_x': x - 1, 'prev_y': 190.0,
                        'addr': rid * 512, 'body_spr': 465, 'facing_ok': True, 'body': body} if live else None
                return {'slot': slot, 'valid': live, 'gap': 0, 'reason': None, 'still': 0,
                        'raw': dict(used) if live else None, 'used': used, 'death': False, 'cause': None}
            return [player(1, slot1_type, 900.0, live1), player(2, slot2_type, 1023.0, live2)]

        records = [
            {'episode_id': 7, 'attempt': 'a', 'step': 0, 'room': 29, 'learner_slot': 1, 'go': 30,
             'hud_owner': 1, 'obs': [0.1] * 8 + [0.2], 'spawn_x': {'1': 900.0, '2': 1023.0},
             'players': players(244, 155, True, True)},
            {'episode_id': 7, 'attempt': 'a', 'step': 1, 'room': 30, 'learner_slot': 1, 'go': 30,
             'hud_owner': 1, 'obs': [0.1] * 8 + [0.2], 'spawn_x': {'1': 900.0, '2': 1023.0},
             'players': players(244, 155, True, False)},
            {'episode_id': 7, 'attempt': 'a', 'step': 2, 'room': 30, 'learner_slot': 1, 'go': 30,
             'hud_owner': 1, 'obs': [0.1] * 8 + [0.2], 'spawn_x': {'1': 900.0, '2': 1023.0},
             'players': players(244, 155, True, False)},
            {'episode_id': 7, 'attempt': 'a', 'step': 3, 'room': 30, 'learner_slot': 1, 'go': 30,
             'hud_owner': 1, 'obs': [0.1] * 8 + [0.2], 'spawn_x': {'1': 900.0, '2': 1023.0},
             'players': players(244, 155, True, True)},
        ]
        row = {'learner_slot': 1, 'outcome': 'timeout', 'dir_of': {'1': 1, '2': -1},
               'steps': 3, 'episode_id': 7, 'opp_id': 'copy_m100'}
        captured = []
        real_extend = stream.sword_obs.extend

        def spy(obs, rows, me, them, direction, room_id=None, rooms=None):
            captured.append((me, them))
            return real_extend(obs, rows, me, them, direction, room_id=room_id, rooms=rooms)

        with patch.object(stream.sword_obs, 'extend', spy):
            trs = stream.side(cfg, row, records, 2, agent.DoubleDQN(obs_dim=25, seed=1), 7)
        self.assertEqual(len(trs), 3)
        self.assertEqual({me for me, _ in captured}, {155})
        self.assertEqual({them for _, them in captured}, {244})


class StreamTests(PairTests):
    """Reuse the fixtures only; the inherited tests belong to paired_train."""
    def setUp(self):
        super().setUp()
        stack = ExitStack(); self.addCleanup(stack.close)
        self.workers = {i: stack.enter_context(ThreadPoolExecutor(1)) for i in range(38, 272)}
        stack.enter_context(patch.object(stream.game_actor, 'play', self.quick))
        stack.enter_context(patch.object(stream, 'side', self.fake_side))
        from tools.paired_eval_test import write_positions
        self.local = threading.local()
        stack.enter_context(patch.object(stream.game_actor.clips, 'save_reason', lambda *a, **k: None))  # no video here
        def write(cfg, out, row, events):
            row['learner_slot'] = self.local.slot
            return write_positions(cfg, out, row, events)
        stack.enter_context(patch('tools.paired_train_test.write_positions', write))
        class Whichever:  # no waiting for a partner game
            def __ne__(self, other): return False
        self.first = Whichever()
        self.nap = .002
        self.fail, self.lock, self.running, self.together = {}, threading.Lock(), 0, 0

    def fake_side(self, cfg, row, records, slot, policy, episode):
        obs = np.full(10, .25, dtype=np.float32)
        self.assertIsNotNone(policy)
        return [(episode, j, 29, obs, 1, 0., obs, j == row['steps']-1, slot, 'learner') for j in range(row['steps'])]

    def quick(self, cfg, iid, episode_id, learner, opp, policy, eps, rng_seed, out, training=True):
        from tools.paired_eval import slots as s
        with self.lock:
            self.running += 1; self.together = max(self.together, self.running)
        try:
            time.sleep(self.nap * (1 + iid % 3))
            wrong = self.fail.pop(episode_id, None)
            if isinstance(wrong, Exception):
                raise wrong
            slot = 1 if training else s.choose_slots(roll.random.Random(rng_seed))[0]
            self.local.slot = slot
            hold = getattr(learner, 'hold', 1)
            row, trs = PairTests.play(self, cfg, iid, episode_id, getattr(learner, 'net', learner), opp, policy, eps, rng_seed, out, training)
            trs = [(*t[:4], t[1] // hold % agent.N_ACTIONS, *t[5:]) for t in trs]
            row.update(learner_slot=slot, opp_id=opp.opp_id, is_anchor=opp.is_anchor, duration_s=4.4)
            if wrong == 'slow':
                row['duration_s'] = 90.
            row['frames_per_s'] = [30., 31., 60.] if wrong == 'slow picture' else [] if wrong == 'unmeasured' else [60., 59., 20.]
            if wrong == 'unmeasured':
                row['duration_s'] = 20.
            if wrong == 'aborted':
                row['outcome'] = 'aborted'
            return row, trs if training else []
        finally:
            with self.lock:
                self.running -= 1

    def run_stream(self, name='run', option='selfplay', target=1000, width=8, **kw):
        kw.setdefault('matches_target', target)
        return stream.Stream(str(self.root/name), option, 0, self.workers, width, baseline_path=self.base,
                             baseline_sha=metrics.file_sha256(self.base), git_commit='test', **kw)


for name in dir(PairTests):  # do not run paired_train's own tests a second time
    if name.startswith('test_'):
        setattr(StreamTests, name, None)


class GeometryLaunchTests(StreamTests):
    def test_geometry_obs_init_wires_29_dim_learner_and_config(self):
        a = self.run_stream('geominit', 'selfplay-forward-sword', geometry_obs=True)
        self.assertTrue(a.geometry_obs)
        self.assertTrue(a.cfg['geometry_obs'])
        self.assertTrue(a.cfg['sword_obs'])
        self.assertEqual(a.cfg['obs_dim'], stream.sword_obs.DIM_GEOMETRY)
        self.assertEqual(a.learner.obs_dim, stream.sword_obs.DIM_GEOMETRY)
        self.assertEqual(a.replay.obs_dim, stream.sword_obs.DIM_GEOMETRY)

    def test_geometry_obs_requires_sword_obs(self):
        with self.assertRaisesRegex(train.ConfigError, 'geometry_obs'):
            stream.Stream(str(self.root/'nosword'), 'forward-notime', 0, self.workers, 8,
                          baseline_path=self.base, baseline_sha=metrics.file_sha256(self.base),
                          git_commit='test', matches_target=1000, geometry_obs=True)


class Runs(StreamTests):
    def small(self):
        """A complete run in seconds: 40 matches, a copy every 10, tests every 20."""
        stack = ExitStack(); self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(stream, COPY_EVERY=10, TEST_EVERY=20, TEST_PER_OPPONENT=4))
        build = train.build_config
        def config(*a):
            a = list(a); target, a[6] = a[6], 1000
            cfg = build(*a); cfg['matches_target'] = target
            return cfg
        stack.enter_context(patch.object(train, 'build_config', config))

    def test_full_run_selfplay_and_fixed(self):
        self.small()
        for option in ('selfplay', 'selfplay-forward', 'fixed', 'forward', 'progress', 'forward-notime'):
            with self.subTest(option=option):
                self.together, self.nap = 0, .04
                a = self.run_stream(option, option, target=40)
                result = a.run()
                self.assertEqual((result['valid_training_matches'], result['partial']), (40, False))
                self.assertEqual((a.valid_n, len(a.matches), len(a.state['transitions'])), (40, 40, 40))
                self.assertEqual(self.together, 8)
                self.assertEqual(sum(r['train_delta'] for r in a.matches), 40*(66 // 4))
                copies = [m for m in a.pool.members if m.startswith('copy_')]
                against = [r for r in a.matches if r['opp_id'].startswith('copy_')]
                if option in ('selfplay', 'selfplay-forward'):
                    self.assertEqual(copies, ['copy_m10', 'copy_m20', 'copy_m30', 'copy_m40'])
                    self.assertTrue(against and all(r['other_side_steps'] == 66 for r in against))
                    self.assertGreaterEqual(min(int(r['opp_id'][6:]) for r in against), 10)
                else:
                    self.assertEqual((copies, against), ([], []))
                self.assertEqual(len(a.replay), 66*(40+len(against)))
                self.assertEqual(sorted({r['test_point'] for r in a.eval_rows}), [0, 20, 40])
                self.assertEqual(len(a.eval_rows), 3*2*4)
                self.assertEqual({r['policy_sha256'] for r in a.eval_rows if r['test_point'] == 40},
                                 {agent.learner_hash(a.learner)})
                self.assertGreater(len({r['policy_match'] for r in a.matches}), 5)  # no shared rounds
                b = self.run_stream(option, option, target=40)
                self.assertEqual(agent.learner_hash(a.learner), agent.learner_hash(b.learner))
                self.assertEqual((len(b.replay), b.tests, b.pool.anchor_share), (len(a.replay), [], .5))
                for k in ('obs', 'reward', 'episode_id', 'step_idx'):
                    np.testing.assert_array_equal(getattr(a.replay, k), getattr(b.replay, k))

    def test_held_runs_learn_from_choices(self):
        self.small()
        for option, hold in (('hold4', 4), ('hold8', 8)):
            with self.subTest(option=option):
                a = self.run_stream(option, option, target=40)
                a.run()
                self.assertEqual((a.valid_n, a.learner.n_step, len(a.eval_rows)), (40, 4, 3*2*4))
                each = -(-66//hold)  # choices per match; learning starts when a batch of 64 is stored
                self.assertEqual([r['train_delta'] for r in a.matches], [(66 // 2) // 4 if each*i >= 64 else 0 for i in range(1, 41)])
                self.assertEqual(len(a.replay), 40*each)
                b = self.run_stream(option, option, target=40)
                self.assertEqual(agent.learner_hash(a.learner), agent.learner_hash(b.learner))
                for k in ('obs', 'action', 'reward', 'episode_id', 'step_idx'):
                    np.testing.assert_array_equal(getattr(a.replay, k), getattr(b.replay, k))

    def test_crash_and_resume_finishes_with_every_match_once(self):
        self.small()
        for fault in ('after_episode', 'transition', 'checkpoint', 'pool', 'state_replace'):
            with self.subTest(fault=fault):
                a = self.run_stream(fault, target=40)
                count = [0]
                def late(point, a=a, fault=fault):
                    count[0] += point == fault
                    if point == fault and count[0] == 4:
                        raise RuntimeError('fault injected')
                a._fault = late
                with self.assertRaisesRegex(RuntimeError, 'fault injected'):
                    a.run()
                b = self.run_stream(fault, target=40)
                self.assertEqual(b.valid_n % 5, 0)
                b.run()
                self.assertEqual([r['global_match'] for r in b.matches], list(range(1, 41)))
                self.assertEqual(len({r['episode_id'] for r in b.matches}), 40)
                self.assertEqual(len(b.eval_rows), 3*2*4)

    def test_unusable_matches_are_dropped_and_replaced(self):
        self.small()
        self.fail = {20: RuntimeError(stream.UNREADABLE), 22: RuntimeError(stream.BAD_END[0]), 25: 'slow', 30: 'aborted', 32: 'slow picture', 34: 'unmeasured', 900003: RuntimeError(stream.UNREADABLE)}
        a = self.run_stream(target=40)
        a.run()
        dropped = [json.loads(x) for x in (Path(a.out)/'dropped.jsonl').open()]
        self.assertEqual(sorted(d['reason'].split(':')[0] for d in dropped),
                         ['aborted', 'frame rate not measured', 'slow game', 'slow game', 'unreadable end screen', 'unreadable fighter', 'unreadable fighter'])
        self.assertEqual((a.valid_n, len(a.eval_rows)), (40, 3*2*4))
        self.assertFalse({r['episode_id'] for r in a.matches} & {20, 22, 25, 30, 32, 34})
        self.assertEqual([d['test_point'] for d in dropped if d['test']], [0])
        b = self.run_stream(target=40)
        self.assertEqual(b.dropped, 7)  # a restart does not forget them

    def test_room_20_is_a_clean_drop_not_a_crash(self):
        """A match that reaches the end screen (room 20) with no playable history is
        dropped as an unreadable end screen, not a crash that kills the run."""
        self.small()
        self.fail = {20: RuntimeError('unexpected room 20 without playable history')}
        a = self.run_stream(target=40)
        a.run()  # must complete, not raise
        dropped = [json.loads(x) for x in (Path(a.out)/'dropped.jsonl').open()]
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]['reason'], 'unreadable end screen')
        self.assertEqual(dropped[0]['episode_id'], 20)
        self.assertEqual(a.valid_n, 40)
        self.assertFalse(any(r['episode_id'] == 20 for r in a.matches))

    def test_the_number_of_a_dropped_match_is_not_used_again(self):
        self.small()
        a = self.run_stream(target=40)
        metrics.append_fsync(str(Path(a.out)/'dropped.jsonl'), dict(episode_id=77, test=False, reason='aborted'))
        metrics.append_fsync(str(Path(a.out)/'dropped.jsonl'), dict(episode_id=900080, test=True, reason='aborted'))
        self.assertEqual(self.run_stream(target=40).state['next_episode'], 81)

    def test_a_test_point_never_mixes_two_networks(self):
        self.small()
        a = self.run_stream(target=40)
        a.eval_rows.append(dict(test_point=0, policy_sha256='another network'))
        with self.assertRaisesRegex(RuntimeError, 'test point changed'):
            a._submit(64)

    def test_other_errors_stop_the_run(self):
        self.small()
        for i, exc in enumerate((RuntimeError('something else'), train.IntegrityError('bad log'))):
            self.fail = {20: exc}
            with self.assertRaisesRegex(RuntimeError, str(exc)):
                self.run_stream(str(i), target=40).run()

    def test_broken_sessions_leave_and_the_run_finishes(self):
        self.small()
        play = self.quick
        def broken(bad, message):
            def f(cfg, iid, *a, **k):
                if iid in bad:
                    raise RuntimeError(message)
                return play(cfg, iid, *a, **k)
            return patch.object(stream.game_actor, 'play', f)
        for name, message in (('unread', stream.UNREADABLE), ('closed', stream.CLOSED[0])):
            with broken({66}, message):
                a = self.run_stream(name, target=40)
                a.run()
            self.assertEqual((a.valid_n, len(a.eval_rows), len(a.sessions)), (40, 3*2*4, 7))
            self.assertNotIn(66, {r['game_instance'] for r in a.matches})
        with broken(set(range(64, 69)), stream.CLOSED[0]), self.assertRaisesRegex(train.IntegrityError, 'half of the sessions'):
            self.run_stream('many', target=40).run()

    def test_a_stuck_session_leaves(self):
        self.small()
        play, free = self.quick, threading.Event()
        self.addCleanup(free.set)
        def stuck(cfg, iid, *a, **k):
            if iid == 66 and a[0] < 900000:
                free.wait(20)
                raise RuntimeError('paired attempt cancelled')
            return play(cfg, iid, *a, **k)
        with patch.object(stream.game_actor, 'play', stuck), patch.object(stream, 'STUCK_S', 1.):
            a = self.run_stream(target=40)
            a.run()
            free.set()
        self.assertEqual((a.valid_n, len(a.eval_rows), a.sessions.count(66)), (40, 3*2*4, 0))
        self.assertIn('stuck session', (Path(a.out)/'dropped.jsonl').read_text())

    def test_the_player_gets_a_copy_not_the_network_being_trained(self):
        self.small()
        a = self.run_stream(target=40)
        given = []
        pool = Mock(); pool.submit = lambda fn, *args: given.append(args[3]) or Mock()
        a.workers = {i: pool for i in a.cfg['instances']}
        a.tests = []
        a._submit(64)
        self.assertIsNot(given[0], a.learner)
        self.assertFalse(np.shares_memory(given[0].params[0][0], a.learner.params[0][0]))


class HeldTests(unittest.TestCase):
    def test_a_move_is_held_and_chosen_from_the_frames_of_the_choices(self):
        import pickle
        for hold in (1, 4, 8):
            net, rng = agent.DoubleDQN(seed=1), np.random.default_rng(2)
            for _ in range(2):  # the second match starts afresh, also with the same object
                held = pickle.loads(pickle.dumps(stream.Held(net, hold)))
                frames = [rng.random(10).astype(np.float32) for _ in range(30)]
                got = [held.act(agent.stack_obs(frames[:i+1], k=net.k, obs_dim=10)) for i in range(30)]
                want = [net.act(agent.stack_obs(frames[:i+1][i % hold::hold], k=net.k, obs_dim=10)) for i in range(0, 30, hold)]
                self.assertEqual(got, [want[i // hold] for i in range(30)])

    def test_random_moves_are_held_too(self):
        held, rng = stream.Held(agent.DoubleDQN(seed=1), 4), roll.random.Random(3)
        frames = [np.full(10, i, dtype=np.float32) for i in range(40)]
        got = [held.act(agent.stack_obs(frames[:i+1], k=held.k, obs_dim=10), eps=1., rng=rng) for i in range(40)]
        self.assertTrue(all(len(set(got[i:i+4])) == 1 for i in range(0, 40, 4)))
        self.assertGreater(len(set(got)), 3)

    def test_choices_keep_the_reward_and_the_end(self):
        frames = [np.full(10, i, dtype=np.float32) for i in range(11)]
        trs = [(7, i, 29, frames[i], i // 4, float(i), frames[i+1], i == 9, 1, 'x') for i in range(10)]
        got = stream.choices(trs, 4)
        self.assertEqual([(t[1], t[4], t[5], t[7]) for t in got], [(0, 0, 6., False), (1, 1, 22., False), (2, 2, 17., True)])
        self.assertEqual([(t[3][0], t[6][0]) for t in got], [(0, 4), (4, 8), (8, 10)])
        self.assertIs(stream.choices(trs, 1), trs)
        with self.assertRaisesRegex(Exception, 'the move changed'):
            stream.choices(trs, 8)


class NumbersTests(unittest.TestCase):
    def test_a_quick_win_is_not_a_slow_game(self):
        win = dict(steps=300, duration_s=29., room_events=[dict(room=31, elapsed_s=9.), dict(room=32, elapsed_s=20.), dict(room=20, elapsed_s=29.)])
        self.assertEqual(stream.steps_per_s(win), 15.)
        self.assertEqual(stream.steps_per_s(dict(steps=900, duration_s=90., room_events=[dict(room=29, elapsed_s=0.)])), 10.)
        self.assertIsNone(stream.steps_per_s(dict(steps=0, duration_s=0.)))

    def test_pictures_per_second(self):
        frames = np.zeros((240, 4, 5), np.uint8)
        frames[:, 1, 2] = np.arange(240) // 4 % 2 * 200  # a new picture every fourth capture: 30 per second at 120
        self.assertEqual(stream.game_actor.pictures_per_s(frames.tobytes() + b'xx', 5, 4, 2), 29.5)
        self.assertIsNone(stream.slow_picture(dict(duration_s=90., frames_per_s=[60., 50., 20.])))
        self.assertIsNone(stream.slow_picture(dict(duration_s=5., frames_per_s=[])))
        self.assertIn('49', stream.slow_picture(dict(duration_s=90., frames_per_s=[49., 49., 60.])))

    def test_sessions_do_not_overlap(self):
        ids = [i for o in ('selfplay', 'fixed') for s in range(3) for i in baseline_runs.settings(o, s, 21)['instances']]
        self.assertEqual(len(set(ids)), 126)
        self.assertTrue(min(ids) == 64 and max(ids) < 192)
        self.assertEqual(baseline_runs.folder('selfplay', 1, 21), 'selfplay-w21-s1')
        ids = [i for o in baseline_runs.STREAM if o not in ('selfplay', 'selfplay-forward', 'selfplay-forward-sword', 'selfplay-recent-forward', 'selfplay-recent-progress', 'selfplay-recent-progress-anc25', 'selfplay-recent-progress-hold4', 'selfplay-recent-apex', 'selfplay-recent-decay', 'selfplay-best-long-sword', 'selfplay-best-long-sword-rdeath') for s in range(3) for i in baseline_runs.settings(o, s, 8)['instances']]
        self.assertEqual(sorted(ids), [*range(38, 62), *range(64, 184)])
        sp_fwd = baseline_runs.settings('selfplay-forward', 0, 80)
        self.assertEqual(sp_fwd['instances'], list(range(192, 272)))
        self.assertEqual(sp_fwd['r_forward'], 1.)
        self.assertEqual(baseline_runs.folder('selfplay-forward', 0, 80), 'selfplay-forward-w80-s0')
        with self.assertRaises(ValueError):
            baseline_runs.settings('selfplay-forward', 1, 80)
        sp_rec = baseline_runs.settings('selfplay-recent-forward', 0, 80)
        self.assertEqual((sp_rec['instances'], sp_rec['r_forward'], sp_rec['r_kill'], sp_rec['recent_k'], sp_rec['recent_share']),
                         (list(range(192, 272)), 1., 0.05, 5, 0.80))
        self.assertEqual(baseline_runs.folder('selfplay-recent-forward', 0, 80), 'selfplay-recent-forward-w80-s0')
        sp_prg = baseline_runs.settings('selfplay-recent-progress', 0, 80)
        self.assertEqual((sp_prg['instances'], sp_prg['r_forward'], sp_prg['r_kill'], sp_prg['terminal']['timeout'], sp_prg['recent_k'], sp_prg['recent_share']),
                         (list(range(192, 272)), 1., 0., 0., 5, 0.80))
        self.assertEqual(baseline_runs.folder('selfplay-recent-progress', 0, 80), 'selfplay-recent-progress-w80-s0')
        sp_apx = baseline_runs.settings('selfplay-recent-apex', 0, 80)
        want_eps = [0.4 ** (1 + 7 * i / 79) for i in range(80)]
        self.assertEqual((sp_apx['instances'], sp_apx['r_forward'], sp_apx['r_kill'], sp_apx['r_death'],
                          sp_apx['terminal'], sp_apx['recent_k'], sp_apx['recent_share'], sp_apx['session_eps']),
                         (list(range(192, 272)), 1., 0., 0., {'win': 1., 'loss': -1., 'timeout': 0.}, 5, 0.80, want_eps))
        self.assertEqual(len(sp_apx['session_eps']), 80)
        self.assertAlmostEqual(sp_apx['session_eps'][0], 0.4)
        self.assertAlmostEqual(sp_apx['session_eps'][-1], 0.4 ** 8)
        self.assertEqual(baseline_runs.folder('selfplay-recent-apex', 0, 80), 'selfplay-recent-apex-w80-s0')
        self.assertNotIn('session_eps', sp_prg)
        sp_dec = baseline_runs.settings('selfplay-recent-decay', 0, 80)
        self.assertEqual((sp_dec['instances'], sp_dec['r_forward'], sp_dec['r_kill'], sp_dec['r_death'],
                          sp_dec['terminal'], sp_dec['recent_k'], sp_dec['recent_share'],
                          sp_dec['match_offset'], sp_dec['decay_matches']),
                         (list(range(192, 272)), 1., 0.05, 0., {'win': 1., 'loss': -1., 'timeout': -1.}, 5, 0.80, 5000, 1000))
        self.assertNotIn('session_eps', sp_dec)
        self.assertEqual(sp_dec['continue_from']['ckpt_sha256'], '01378a712adcebf750d3f671cb7a0fa27d4aa479e95cb231fa7f197b7e4836ae')
        self.assertEqual(baseline_runs.folder('selfplay-recent-decay', 0, 80), 'selfplay-recent-decay-w80-s0')
        sp_a25 = baseline_runs.settings('selfplay-recent-progress-anc25', 0, 80)
        self.assertEqual((sp_a25['instances'], sp_a25['r_forward'], sp_a25['r_kill'], sp_a25['r_death'],
                          sp_a25['terminal'], sp_a25['recent_k'], sp_a25['recent_share'], sp_a25['train_anchor_share']),
                         (list(range(192, 272)), 1., 0., 0., {'win': 1., 'loss': -1., 'timeout': 0.}, 5, 0.80, 0.25))
        for bad_key in ('session_eps', 'match_offset', 'decay_matches', 'continue_from'):
            self.assertNotIn(bad_key, sp_a25)
        self.assertEqual(baseline_runs.folder('selfplay-recent-progress-anc25', 0, 80), 'selfplay-recent-progress-anc25-w80-s0')
        sp_h4 = baseline_runs.settings('selfplay-recent-progress-hold4', 0, 80)
        self.assertEqual((sp_h4['instances'], sp_h4['r_forward'], sp_h4['r_kill'], sp_h4['r_death'],
                          sp_h4['terminal'], sp_h4['recent_k'], sp_h4['recent_share'], sp_h4['hold'], sp_h4['n_step']),
                         (list(range(192, 272)), 1., 0., 0., {'win': 1., 'loss': -1., 'timeout': 0.}, 5, 0.80, 4, 4))
        for bad_key in ('train_anchor_share', 'session_eps', 'match_offset', 'decay_matches', 'continue_from'):
            self.assertNotIn(bad_key, sp_h4)
        self.assertEqual(baseline_runs.folder('selfplay-recent-progress-hold4', 0, 80), 'selfplay-recent-progress-hold4-w80-s0')
        self.assertIn('selfplay-recent-progress-hold4', stream.SELFPLAY_OPTS)
        sp_sword = baseline_runs.settings('selfplay-forward-sword', 0, 80)
        self.assertEqual((sp_sword['instances'], sp_sword['r_forward'], sp_sword['r_kill'], sp_sword['sword_obs']),
                         (list(range(192, 272)), 1., 0.05, True))
        self.assertEqual(baseline_runs.folder('selfplay-forward-sword', 0, 80), 'selfplay-forward-sword-w80-s0')
        self.assertIn('selfplay-forward-sword', stream.SELFPLAY_OPTS)

    def test_recent_progress_hold4_wraps_and_samples_copies_only(self):
        import random
        pool = league.LeaguePool(anchor_share=0.50)
        pool.register_s2_anchor(path='s2.npz', created_match=0)
        pool.add_member(league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0))
        cfg = baseline_runs.settings('selfplay-recent-progress-hold4', 0, 80)
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg = dict(cfg, matches_target=5000, config_hash='h')
        obj.valid_n, obj.jobs, obj.eval_rows, obj.state, obj.rng = 100, {}, [], {'next_episode': 1}, random.Random(3)
        obj.sessions, obj.pool = list(cfg['instances']), pool
        obj.learner = agent.DoubleDQN(obs_dim=10, k=4, n_actions=9, hidden=(8,), seed=0, n_step=4)
        obj._opp_policy = lambda opp: agent.DoubleDQN(obs_dim=10, k=4, n_actions=9, hidden=(8,), seed=1, n_step=4) if opp.opp_id.startswith('copy_') else None
        seen = []
        class _W:
            def submit(self, fn, *args):
                seen.append((args[3], args[4].opp_id, args[5], args[6]))
                return object()
        obj.workers = {iid: _W() for iid in cfg['instances']}
        with tempfile.TemporaryDirectory() as td:
            obj.out = td
            (Path(td) / 'checkpoints').mkdir()
            obj.learner.save(str(Path(td) / 'checkpoints' / 'test_m0.npz'))
            with patch('tools.stream_train.copy.deepcopy', side_effect=lambda x: x), \
                 patch('tools.stream_train.agent.learner_hash', return_value='sha'), \
                 patch('tools.stream_train.actor_config', return_value={'_position_attempt': 'a'}):
                obj.tests = [(0, 'scripted_anchor', 1)]
                obj._submit(192)
                for _ in range(20):
                    obj._submit(192)
        test_learner, test_opp, test_rival, test_eps = seen[0]
        self.assertIsInstance(test_learner, stream.Held)
        self.assertEqual(test_learner.hold, 4)
        self.assertEqual(test_opp, 'scripted_anchor')
        self.assertIsNone(test_rival)
        self.assertEqual(test_eps, 0.0)
        train_rows = seen[1:]
        self.assertTrue(all(opp == 'copy_m0' for _, opp, _, _ in train_rows))
        self.assertTrue(all(isinstance(l, stream.Held) and l.hold == 4 for l, _, _, _ in train_rows))
        self.assertTrue(all(isinstance(r, stream.Held) and r.hold == 4 for _, _, r, _ in train_rows))
        self.assertEqual({e for _, _, _, e in train_rows}, {stream.metrics.epsilon_for(100)})

    def test_drop_cap_allows_up_to_quarter_and_rejects_above(self):
        self.assertEqual((stream.MIN_HZ, stream.MIN_FRAMES, stream.MAX_DROP_SHARE), (13.5, 50, 0.25))
        with tempfile.TemporaryDirectory() as td:
            obj = stream.Stream.__new__(stream.Stream)
            obj.out, obj.valid_n, obj.eval_rows = td, 294, [{}] * 40
            obj.dropped, obj.failed_in_a_row, obj.tests, obj.sessions = 59, {}, [], [192]
            obj._drop(dict(iid=192, episode=1, opp=league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0), policy_sha256='sha'), 'slow game: 12.8 steps per second')
            self.assertEqual(obj.dropped, 60)  # 60 <= 20 + 0.25 * 394 = 118.5
            # Push past 20 + 0.25 * total (with valid=0, eval=0, dropped=27 -> 27 > 20 + 6.75 = 26.75).
            obj.valid_n, obj.eval_rows, obj.dropped, obj.failed_in_a_row = 0, [], 26, {}
            with self.assertRaisesRegex(stream.train.IntegrityError, 'more than a quarter'):
                obj._drop(dict(iid=192, episode=2, opp=league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0), policy_sha256='sha'), 'slow game: 12.8 steps per second')

    def test_sample_mixed_anc25_and_submit(self):
        import random
        pool = league.LeaguePool(anchor_share=0.50)
        pool.register_s2_anchor(path='s2.npz', created_match=0)
        for m in range(0, 1001, 100):
            pool.add_member(league.Opponent(opp_id=f'copy_m{m}', kind='snapshot', path=f'{m}.npz', is_anchor=False, created_match=m))
        rng = random.Random(7)
        draws = [stream.sample_mixed(pool, rng, 5, 0.80, 0.25) for _ in range(20000)]
        self.assertEqual(pool.anchor_share, 0.50)  # never mutated/reused
        self.assertEqual(pool.anchor_cursor, 0)
        f_scr = sum(d.opp_id == 'scripted_anchor' for d in draws) / len(draws)
        f_s2 = sum(d.opp_id == 's2_anchor' for d in draws) / len(draws)
        newest = {f'copy_m{m}' for m in range(600, 1001, 100)}
        copies = [d for d in draws if not d.is_anchor]
        f_new_given_copy = sum(d.opp_id in newest for d in copies) / len(copies)
        self.assertTrue(0.115 < f_scr < 0.135, f_scr)
        self.assertTrue(0.115 < f_s2 < 0.135, f_s2)
        self.assertTrue(0.78 < f_new_given_copy < 0.82, f_new_given_copy)
        with self.assertRaisesRegex(stream.train.IntegrityError, 'train_anchor_share'):
            stream.sample_mixed(pool, rng, 5, 0.80, 1.5)
        # Stream._submit uses train_anchor_share (ignoring pool.anchor_share=1.0) and shared epsilon_for(valid_n).
        cfg = baseline_runs.settings('selfplay-recent-progress-anc25', 0, 80)
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg = dict(cfg, matches_target=5000, hold=1, config_hash='h')
        obj.valid_n, obj.jobs, obj.tests, obj.state, obj.rng = 500, {}, [], {'next_episode': 1}, random.Random(1)
        obj.sessions, obj.out, obj.pool = list(cfg['instances']), '/nonexistent', pool
        obj.pool.anchor_share = 1.0  # must NOT affect train_anchor_share=0.25
        obj.learner, obj._opp_policy = object(), lambda opp: object()
        seen = []
        class _W:
            def submit(self, fn, *args):
                seen.append((args[4].opp_id, args[6]))
                return object()
        obj.workers = {iid: _W() for iid in cfg['instances']}
        with patch('tools.stream_train.copy.deepcopy', side_effect=lambda x: x), \
             patch('tools.stream_train.agent.learner_hash', return_value='sha'), \
             patch('tools.stream_train.actor_config', return_value={'_position_attempt': 'a'}):
            for _ in range(200):
                obj._submit(192)
        self.assertEqual({e for _, e in seen}, {stream.metrics.epsilon_for(500)})
        anc_frac = sum(o in ('scripted_anchor', 's2_anchor') for o, _ in seen) / len(seen)
        self.assertTrue(0.15 < anc_frac < 0.35, anc_frac)

    def test_decay_schedule_shared_eps_and_continuation(self):
        import random
        cfg = baseline_runs.settings('selfplay-recent-decay', 0, 80)
        # Linear forward decay 1.0 -> 0.0 over 1000 matches, then 0.0 for the 2000-match tail.
        self.assertAlmostEqual(stream.forward_weight(cfg, 0), 1.0)
        self.assertAlmostEqual(stream.forward_weight(cfg, 250), 0.75)
        self.assertAlmostEqual(stream.forward_weight(cfg, 500), 0.50)
        self.assertAlmostEqual(stream.forward_weight(cfg, 999), 0.001)
        self.assertEqual(stream.forward_weight(cfg, 1000), 0.0)
        self.assertEqual(stream.forward_weight(cfg, 2999), 0.0)
        self.assertEqual(stream.forward_weight({'r_forward': 1.0}, 1500), 1.0)
        # Shared eps=0.05 (NOT Ape-X), eps=0 on tests, copy_m5100+ avoids colliding with copy_m0..5000.
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg = dict(cfg, matches_target=3000, hold=1, config_hash='h')
        obj.valid_n, obj.jobs, obj.tests, obj.state, obj.rng = 0, {}, [], {'next_episode': 1}, random.Random(0)
        obj.sessions, obj.out, obj.pool = list(cfg['instances']), '/nonexistent', league.LeaguePool()
        obj.pool.add_member(league.Opponent(opp_id='copy_m5000', kind='snapshot', path='5000.npz', is_anchor=False, created_match=5000))
        obj.pool.register_s2_anchor(path='s2.npz', created_match=0)
        obj.learner, obj._opp_policy = object(), lambda opp: object()
        submitted = []
        class _W:
            def __init__(self, iid): self.iid = iid
            def submit(self, fn, *args):
                submitted.append((self.iid, args[6]))
                return object()
        obj.workers = {iid: _W(iid) for iid in cfg['instances']}
        with patch('tools.stream_train.copy.deepcopy', side_effect=lambda x: x), \
             patch('tools.stream_train.agent.learner_hash', return_value='sha'), \
             patch('tools.stream_train.actor_config', return_value={'_position_attempt': 'a'}):
            for iid in (192, 230, 271):
                obj._submit(iid)
            obj.tests = [(0, 's2_anchor', 1)]
            obj.eval_rows = []
            with patch('tools.stream_train.agent.DoubleDQN.load', return_value=object()):
                obj._submit(192)
        self.assertEqual([e for _, e in submitted], [0.05, 0.05, 0.05, 0.0])
        # Continuation loader preserves full learner (incl. train_steps/Adam) and copies while resetting total_matches=0.
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = agent.DoubleDQN(obs_dim=10, k=4, n_actions=9, hidden=(128, 128), gamma=0.999, lr=1e-4,
                                  target_sync_every=5000, grad_clip=10.0, seed=0, n_step=15)
            src.train_steps = 6697424
            src._m[0][0][0, 0] = 0.25
            ckpt = td / 's001000.npz'
            src.save(str(ckpt))
            sp = league.LeaguePool()
            sp.register_s2_anchor(path='s2.npz', created_match=0)
            for m in (0, 100, 5000):
                sp.add_member(league.Opponent(opp_id=f'copy_m{m}', kind='snapshot', path=str(td/f'c{m}.npz'),
                                              is_anchor=False, created_match=m))
            sp.total_matches = 5000
            pp = td / 'pool_s001000.json'
            sp.save(str(pp))
            cont = dict(ckpt_path=str(ckpt), ckpt_sha256=stream.metrics.file_sha256(str(ckpt)),
                        pool_path=str(pp), pool_sha256=stream.metrics.file_sha256(str(pp)))
            dst = stream.Stream.__new__(stream.Stream)
            dst.cfg = dict(cfg, continue_from=cont, matches_target=3000)
            dst.learner = agent.DoubleDQN(obs_dim=10, k=4, n_actions=9, hidden=(128, 128), gamma=0.999, lr=1e-4,
                                          target_sync_every=5000, grad_clip=10.0, seed=1, n_step=15)
            dst.pool = league.LeaguePool()
            dst.pool.register_s2_anchor(path='s2.npz', created_match=0)
            stream._load_continuation(dst)
            self.assertEqual(dst.learner.train_steps, 6697424)
            self.assertEqual(float(dst.learner._m[0][0][0, 0]), 0.25)
            self.assertEqual(dst.pool.total_matches, 0)
            self.assertEqual([m.opp_id for m in dst.pool.active_non_anchors()], ['copy_m0', 'copy_m100', 'copy_m5000'])
            # Planted fault: tampered checkpoint hash must fail loudly.
            bad = stream.Stream.__new__(stream.Stream)
            bad.cfg = dict(dst.cfg, continue_from=dict(cont, ckpt_sha256='0' * 64))
            bad.learner, bad.pool = dst.learner, league.LeaguePool()
            with self.assertRaisesRegex(stream.train.IntegrityError, 'checkpoint hash'):
                stream._load_continuation(bad)
            # Milestone saves new copy as copy_m5100 (offset + valid_n), not colliding with copy_m100.
            dst.valid_n, dst.out = 100, str(td)
            dst._update_alarms = lambda: None
            dst._queue_tests = lambda: None
            dst._save = lambda: None
            dst._milestones()
            self.assertIn('copy_m5100', dst.pool.members)
            self.assertEqual(dst.pool.members['copy_m5100'].created_match, 5100)
            self.assertTrue((td / 'checkpoints' / 'copy_m5100.npz').exists())

    def test_apex_fixed_per_session_eps_and_zero_on_tests(self):
        import random
        cfg = baseline_runs.settings('selfplay-recent-apex', 0, 80)
        cfg.update(matches_target=5000, hold=1, config_hash='h')
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg, obj.valid_n, obj.jobs, obj.tests, obj.state, obj.rng = cfg, 0, {}, [], {'next_episode': 1}, random.Random(0)
        obj.sessions = list(cfg['instances'])
        obj.out, obj.pool = '/nonexistent', league.LeaguePool()
        obj.pool.add_member(league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0))
        obj.pool.register_s2_anchor(path='s2.npz', created_match=0)
        obj.learner, obj._opp_policy = object(), lambda opp: object()
        submitted = []
        class _W:
            def __init__(self, iid): self.iid = iid
            def submit(self, fn, *args):
                submitted.append((self.iid, args[6]))
                return object()
        obj.workers = {iid: _W(iid) for iid in cfg['instances']}
        with patch('tools.stream_train.copy.deepcopy', side_effect=lambda x: x), \
             patch('tools.stream_train.agent.learner_hash', return_value='sha'), \
             patch('tools.stream_train.actor_config', return_value={'_position_attempt': 'a'}):
            for iid in (192, 193, 230, 271):
                obj._submit(iid)
            obj.valid_n = 2500
            obj.sessions.remove(192)  # surviving session keeps its own index/eps
            for iid in (193, 230, 271):
                obj._submit(iid)
            obj.tests = [(0, 's2_anchor', 1)]
            obj.eval_rows = []
            with patch('tools.stream_train.agent.DoubleDQN.load', return_value=object()):
                obj._submit(193)
            # Wrong-length session_eps must fail loudly
            obj.tests = []
            obj.cfg = dict(cfg, session_eps=cfg['session_eps'][:-1])
            with self.assertRaisesRegex(stream.train.IntegrityError, 'session_eps length'):
                obj._submit(193)
        want = [0.4 ** (1 + 7 * i / 79) for i in range(80)]
        self.assertEqual([e for _, e in submitted[:4]], [want[0], want[1], want[38], want[79]])
        self.assertEqual([e for _, e in submitted[4:7]], [want[1], want[38], want[79]])
        self.assertEqual(submitted[7], (193, 0.))

    def test_sample_recent_80_20_and_no_anchors(self):
        import random
        pool = league.LeaguePool()
        pool.register_s2_anchor(path='s2.npz', created_match=0)
        for m in range(0, 1001, 100):  # 11 copies: 0..1000
            pool.add_member(league.Opponent(opp_id=f'copy_m{m}', kind='snapshot', path=f'{m}.npz', is_anchor=False, created_match=m))
        rng = random.Random(42)
        draws = [stream.sample_recent(pool, rng, 5, 0.80) for _ in range(10000)]
        self.assertTrue(all(not d.is_anchor for d in draws))
        newest = {f'copy_m{m}' for m in range(600, 1001, 100)}
        older = {f'copy_m{m}' for m in range(0, 501, 100)}
        frac_new = sum(d.opp_id in newest for d in draws) / len(draws)
        self.assertGreater(frac_new, 0.78)
        self.assertLess(frac_new, 0.82)
        self.assertEqual({d.opp_id for d in draws if d.opp_id in older}, older)
        # With <=5 copies, draws only from copies, never anchors
        small = league.LeaguePool()
        small.register_s2_anchor(path='s2.npz', created_match=0)
        small.add_member(league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0))
        self.assertEqual({stream.sample_recent(small, rng, 5, 0.80).opp_id for _ in range(50)}, {'copy_m0'})

    def test_forward_reward_pays_net_progress(self):
        def tr(room, pos, gone=False, y=.4, arrow=1.):
            obs = np.zeros(10, dtype=np.float32); obs[6], obs[2], obs[3], obs[9], obs[7] = room/3, pos, y, -1. if gone else 0., arrow
            return (1, 0, 29, obs, 1, .01, obs, False, 1, 'x')
        walk = [tr(0, .2), tr(0, .9), tr(1, .1), tr(1, .5, gone=True), tr(1, .3), tr(0, .95)]
        got = [t[5] - .01 for t in stream.forward(walk, 1.)]
        np.testing.assert_allclose(got, [.7, .2, 0, .2, -.35, 0], atol=1e-6)
        self.assertEqual(stream.forward(walk, 0.), walk)
        self.assertEqual([t[3] is u[3] and t[6:] == u[6:] for t, u in zip(walk, stream.forward(walk, 1.))], [True]*6)

    def test_forward_reward_pays_only_when_arrow_owned_on_both_steps(self):
        # t[3] is the current frame, t[6] the next one (as in the real stream); arrow_rel obs[7] > 0.5
        # means this fighter owns the GO arrow
        def tr(room, pos, arrow, arrow_next):
            cur = np.zeros(10, dtype=np.float32); cur[6], cur[2], cur[7] = room/3, pos, arrow
            nxt = cur.copy(); nxt[7] = arrow_next
            return (1, 0, 29, cur, 1, .01, nxt, False, 1, 'x')
        walk = [tr(0, .2, 1., 1.), tr(0, .9, 1., 1.), tr(1, .1, 1., 1.)]
        got = [t[5] - .01 for t in stream.forward(walk, 1.)]
        self.assertTrue(np.allclose(got, [.7, .2, 0], atol=1e-6), got)  # arrow-owned on both steps: pays net progress
        for other in (0., -1.):  # GO arrow absent or in the opponent's hand: no pay
            walk = [tr(0, .2, other, other), tr(0, .9, other, other), tr(1, .1, other, other)]
            got = [t[5] - .01 for t in stream.forward(walk, 1.)]
            self.assertTrue(np.allclose(got, [0, 0, 0], atol=1e-6), (other, got))
        # owned on the current frame only: the next step already hands it away, no pay
        walk = [tr(0, .2, 1., 0.), tr(0, .9, 1., 1.), tr(1, .1, 1., 1.)]
        got = [t[5] - .01 for t in stream.forward(walk, 1.)]
        self.assertTrue(np.allclose(got, [0, .2, 0], atol=1e-6), got)
        # owned on the next frame only: the current step already lost it, no pay
        walk = [tr(0, .2, 0., 1.), tr(0, .9, 0., 1.), tr(1, .1, 1., 1.)]
        got = [t[5] - .01 for t in stream.forward(walk, 1.)]
        self.assertTrue(np.allclose(got, [0, 0, 0], atol=1e-6), got)

    def test_reward_options(self):
        get = lambda o: baseline_runs.settings(o, 0, 8)
        self.assertEqual([(get(o)['r_forward'], get(o)['r_kill'], get(o)['terminal']['timeout']) for o in baseline_runs.STREAM],
                         [(0., .05, -1.), (0., .05, -1.), (1., .05, -1.), (1., 0., 0.), (1., .05, 0.), (1., .05, -1.), (1., .05, -1.), (1., .05, -1.), (1., .05, -1.), (1., 0., 0.), (1., 0., 0.), (1., 0., 0.), (1., 0., 0.), (1., .05, -1.), (1., .05, -1.), (8., .02, -3.), (4., .02, -3.)])
        self.assertEqual([(get(o)['hold'], get(o).get('n_step')) for o in ('forward', 'hold4', 'hold8', 'selfplay-recent-progress-hold4')], [(1, None), (4, 4), (8, 4), (4, 4)])

    def test_each_session_has_two_whole_cores(self):
        from tools import paired_launch as launch
        old = dict(games=[[0, 1]], displays=[[2]], actors=[[2]], learners=[[3]])
        idle = [c for core in range(4, 192) for c in (core, core + 192)]
        games, learners = list(range(64, 136)), list(range(32, 68, 4))
        new = launch.freja_groups(old, idle, games, learners)
        self.assertEqual((new['games'][0], new['learners'][0]), ([0, 1], [3]))
        for i in games:
            cpus = new['games'][i]
            self.assertEqual((len(cpus), len({c % 192 for c in cpus})), (4, 2))
            self.assertEqual((new['displays'][i], new['actors'][i]), (cpus, cpus))
        flat = [c for i in games for c in new['games'][i]] + [c for j in learners for c in new['learners'][j]]
        self.assertEqual((len(flat), len(set(flat)), {0, 1, 2, 3} & set(flat)), (297, 297, set()))
        with self.assertRaises(RuntimeError):
            launch.freja_groups(old, idle[:290], games, learners)

    def test_pairs_of_cores_stay_in_one_block(self):
        from tools import paired_launch as launch
        topology = {c: (c % 32, c % 32 // 8) for c in range(64)}  # 32 cores, 4 blocks of 8, 2 CPUs per core
        idle = {c: 1 - (c % 32) / 100 for c in topology}
        pairs, rest = launch.core_pairs(topology, {0, 41}, idle, spare=2)
        self.assertEqual(len(pairs), 3 + 3 + 4 + 4 - 2)
        for p in pairs:
            self.assertEqual((len(p), len({topology[c][0] for c in p}), len({topology[c][1] for c in p})), (4, 2, 1))
        self.assertFalse({0, 32, 9, 41} & {c for p in pairs for c in p} | {0, 32, 9, 41} & set(rest))
        self.assertEqual(len(rest), 2 + 2 + 8)
        self.assertEqual(len({c for p in pairs for c in p} | set(rest)), 60)

    def test_closed_games_give_their_cpus_back(self):
        from tools import paired_launch as launch
        old = dict(games=[[0], [1], [2], [3]], displays=[[4], [5], [6], [7]], actors=[[4], [5], [6], [7]], learners=[[8], [9]])
        new = launch.freja_release(old, {0, 1})
        self.assertEqual(new, dict(games=[[0], [1], [], []], displays=[[4], [5], [], []], actors=[[4], [5], [], []], learners=[[8], []]))
        self.assertEqual(old['games'][2], [2])


class BestLongSwordTests(unittest.TestCase):
    """selfplay-best-long-sword: faster wins pay more; promotion of the best copy."""

    def tr(self, i, reward):
        return (1, i, 29, np.zeros(25), 0, reward, np.zeros(25), False, 1, 'learner')

    def test_win_speed_pays_more_for_a_quick_win(self):
        trs = [self.tr(i, 0.) for i in range(675)]
        out = stream.win_speed(trs, 'win', 2700, 1.)
        self.assertAlmostEqual(out[-1][5], 0.75)
        self.assertEqual([t[5] for t in out[:-1]], [0.] * 674)
        self.assertEqual(stream.win_speed(trs, 'loss', 2700, 1.), trs)
        self.assertEqual(stream.win_speed(trs, 'timeout', 2700, 1.), trs)
        self.assertEqual(stream.win_speed(trs, 'win', 2700, 0.), trs)
        late = stream.win_speed([self.tr(i, 0.) for i in range(2700)], 'win', 2700, 1.)
        self.assertAlmostEqual(late[-1][5], 0.)

    def test_gate_score(self):
        # Timeouts score 0: only a real win promotes.
        self.assertAlmostEqual(stream.gate_score(['win'] * 10 + ['timeout'] * 20 + ['loss'] * 10), 0.25)
        self.assertGreater(stream.gate_score(['win'] * 23 + ['timeout'] * 17), 0.55)
        self.assertAlmostEqual(stream.gate_score(['win'] * 22 + ['timeout'] * 18), 0.55)
        self.assertEqual(stream.gate_score(['timeout'] * 40), 0.)
        self.assertEqual(stream.gate_score(['loss'] * 40), 0.)
        self.assertEqual(stream.gate_score(['win'] * 40), 1.)

    def test_sample_gated_shares(self):
        import random
        pool = league.LeaguePool(anchor_share=0.5)
        for oid, anchor in (('scripted_anchor', True), ('s2_anchor', True), ('copy_m0', False), ('copy_m100', False), ('best_m250', False)):
            pool.add_member(league.Opponent(opp_id=oid, kind='scripted' if oid == 'scripted_anchor' else 'snapshot', path=None, is_anchor=anchor, created_match=0))
        rng, n = random.Random(0), 20000
        got = [stream.sample_gated(pool, rng, 'best_m250', 0.5, 0.25).opp_id for _ in range(n)]
        self.assertAlmostEqual(got.count('best_m250') / n, 0.5, delta=0.02)
        self.assertAlmostEqual((got.count('copy_m0') + got.count('copy_m100')) / n, 0.25, delta=0.02)
        self.assertAlmostEqual((got.count('scripted_anchor') + got.count('s2_anchor')) / n, 0.25, delta=0.02)

    def test_settings(self):
        cfg = baseline_runs.settings('selfplay-best-long-sword', 0, 80)
        self.assertEqual((cfg['T_max'], cfg['win_speed_bonus'], cfg['gate']['n']), (180., 4., 40))
        self.assertEqual(cfg['instances'], list(range(192, 272)))
        self.assertEqual((cfg['r_forward'], cfg['r_kill'], cfg['terminal']['win'], cfg['sword_obs']), (8., 0.02, 20., True))
        self.assertIsNone(cfg['warm_start'])  # fresh learner, no v10 warm-start
        self.assertEqual(cfg['terminal']['timeout'], -3.)
        self.assertIn('selfplay-best-long-sword', stream.SELFPLAY_OPTS)
        self.assertTrue(stream.is_copy('best_m250') and stream.is_copy('copy_m0') and not stream.is_copy('s2_anchor'))
        self.assertFalse(cfg['timeout_freezes_promotion'])
        rd = baseline_runs.settings('selfplay-best-long-sword-rdeath', 0, 8)
        self.assertEqual((rd['r_death'], rd['r_forward'], rd['r_kill'], rd['sword_obs'], rd['terminal']['timeout'], rd['T_max'], rd['gate']['n']), (-0.5, 4., 0.02, True, -3., 180., 40))
        self.assertEqual(rd['instances'], list(range(192, 200)))
        self.assertIn('selfplay-best-long-sword-rdeath', stream.SELFPLAY_OPTS)

    def test_gate_freezes_on_alarm_and_locks_copy_m0(self):
        """Promotion is frozen by an active timeout alarm; gate rows always measure copy_m0, not the best copy."""
        import random
        cfg = baseline_runs.settings('selfplay-best-long-sword', 0, 8)
        cfg.update(matches_target=1000, hold=1, config_hash='h',
                   gate=dict(every=250, n=4, threshold=0.55, best_share=0.5, older_share=0.25))
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg = cfg
        obj.valid_n = 250
        obj.state = {'next_episode': 1, 'best': 'copy_m0', 'gate_opp': {}, 'gate_done': {},
                     'freeze_promotion': False, 'mutual_pacifism_active': False, 'unreportable_windows': [],
                     'regression_windows': [], 'pool_collapse_active': False, 'baseline_seq': 0,
                     'baseline_segments': [], 'rebaseline_pending': False}
        obj.pool = league.LeaguePool(anchor_share=0.5)
        obj.pool.add_member(league.Opponent(opp_id='copy_m0', kind='snapshot', path='0.npz', is_anchor=False, created_match=0))
        obj.jobs, obj.tests, obj.eval_rows = {}, [], []
        obj.rng = random.Random(0)
        with tempfile.TemporaryDirectory() as tmp:
            obj.out = tmp
            obj.log_path = str(Path(tmp) / 'run.log')
            # A promotion already happened at 250: the gate for 500 must still measure the locked copy_m0.
            obj.state['best'] = 'best_m250'
            obj._queue_tests()
            self.assertEqual([t[1] for t in obj.tests if len(t) == 4], ['copy_m0'] * 4)
            rows = [dict(test_point=250, eval_type='gate', opp_id='copy_m0', learner_slot=1 + i % 2, outcome=o) for i, o in enumerate(('win', 'win', 'win', 'timeout'))]
            obj.eval_rows = rows
            obj._gate_check(250)
            self.assertTrue(obj.state['gate_done']['250']['promoted'])
            self.assertFalse(obj.state['gate_done']['250']['frozen'])
            self.assertEqual(obj.state['best'], 'best_m250')
            # Forced promotion freeze: the same score does not promote and records why.
            obj.valid_n = 500
            obj.state['freeze_promotion'] = True
            obj.eval_rows = [dict(r, test_point=500) for r in rows]
            obj._queue_tests()
            # The 500 rows are already present, so the gate queues nothing new — the check runs from eval_rows.
            self.assertEqual(obj.state['gate_opp']['500'], 'copy_m0')
            obj._gate_check(500)
            self.assertFalse(obj.state['gate_done']['500']['promoted'])
            self.assertTrue(obj.state['gate_done']['500']['frozen'])

    def test_apply_consequences_mirrors_league(self):
        """The stream applies the same alarm consequences as the league trainer (freeze, mutual pacifism, pool collapse)."""
        cfg = baseline_runs.settings('selfplay-best-long-sword', 0, 8)
        cfg.update(matches_target=1000, hold=1, config_hash='h', timeout_freezes_promotion=True)
        obj = stream.Stream.__new__(stream.Stream)
        obj.cfg = cfg
        obj.valid_n = 300
        obj.state = {'valid_n': 300, 'freeze_promotion': False, 'mutual_pacifism_active': False,
                     'pre_pacifism_anchor_share': 0.5, 'unreportable_windows': [], 'regression_active': False,
                     'regression_windows': [], 'pool_collapse_active': False, 'baseline_seq': 0,
                     'baseline_segments': [], 'rebaseline_pending': False, 'pool_anchor_share': 0.5}
        obj.pool = league.LeaguePool(anchor_share=0.5)
        fire = {'timeouts': {'active': True}, 'mutual_pacifism': {'active': True},
                'kills_or_rooms_collapse': {'active': True}, 'pool_collapse': {'active': True}}
        obj._apply_consequences(fire, 3)
        self.assertTrue(obj.state['freeze_promotion'])
        self.assertTrue(obj.state['mutual_pacifism_active'])
        self.assertEqual(obj.pool.anchor_share, 1.0)
        self.assertEqual(obj.state['unreportable_windows'], [3])
        self.assertTrue(obj.state['regression_active'])
        self.assertEqual(obj.state['regression_windows'], [3])
        self.assertTrue(obj.state['pool_collapse_active'])
        self.assertEqual(obj.state['baseline_seq'], 1)
        self.assertTrue(obj.state['rebaseline_pending'])
        clean = {'timeouts': {'active': False}, 'mutual_pacifism': {'active': False},
                 'kills_or_rooms_collapse': {'active': False}, 'pool_collapse': {'active': False}}
        obj._apply_consequences(clean, 4)
        self.assertFalse(obj.state['freeze_promotion'])
        self.assertFalse(obj.state['mutual_pacifism_active'])
        self.assertFalse(obj.state['regression_active'])
        self.assertFalse(obj.state['pool_collapse_active'])
        self.assertEqual(obj.pool.anchor_share, 0.50)


if __name__ == '__main__':
    unittest.main()
