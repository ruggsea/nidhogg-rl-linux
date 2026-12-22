import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np
from league import agent, metrics, train
from league.train_test import make_baseline, valid_rec
from tools import paired_train as paired
from tools.paired_eval_test import write_positions


class PairTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.base = make_baseline(str(self.root / 'base'))
        parent = str(self.root / 'parent.npz')
        agent.DoubleDQN(seed=27).save(parent)
        stack.enter_context(patch.multiple(train, V10_PATH=parent, V10_SHA=metrics.file_sha256(parent)))
        self.workers = {i: stack.enter_context(ThreadPoolExecutor(1)) for i in range(17) if i != 8}
        self.first = 0
        self.events = {}
        self.corrupt = None
        self.log_fault = None
        self.event_test = False
        self.seen = []
        stack.enter_context(patch.object(paired.game_actor, 'play', self.play))

    def trainer(self, name='run', option='base-death-cost', start=0, **kwargs):
        cls = kwargs.pop('cls', paired.Paired)
        return cls(str(self.root / name), option, start, self.workers,
                   baseline_path=self.base, baseline_sha=metrics.file_sha256(self.base),
                   git_commit='test', **kwargs)

    def play(self, cfg, iid, episode_id, learner, opp, policy, eps, rng_seed, out, training=True):
        event = self.events.setdefault((out, (episode_id-1)//2), threading.Event())
        if iid % 2 != self.first:
            self.assertTrue(event.wait(3))
        self.seen.append((iid, episode_id, agent.learner_hash(learner), rng_seed))
        event.set()
        n = 201 if self.event_test else 66
        obs = np.full(agent.OBS_DIM, .5, dtype=np.float32)
        trs = [(episode_id, j, 29, obs, j % agent.N_ACTIONS, -1. if j == n-1 else 0., obs, j == n-1, 1, opp.opp_id)
               for j in range(n)]
        row = dict(valid_rec(episode_id, 'timeout', opp=opp.opp_id), episode_id=episode_id,
                   learner_slot=1, steps=n, return_total=-1., disc_room_err=0., game_instance=iid,
                   kills_ours=0, kills_theirs=0, dir_of={'1': 1, '2': -1}, room_seq=[29],
                   run_name=cfg['run_name'], option=cfg['option'], random_start=cfg['seed'], match_number=episode_id)
        row['config_hash'] = cfg['config_hash']
        events = {1: (2,), 10: (1,), n: (1, 2)} if self.event_test else {}
        for step, victims in events.items():
            t = trs[step-1]
            bonus = (2 in victims)*cfg['r_kill'] + (1 in victims)*cfg['r_death']
            trs[step-1] = (*t[:5], t[5]+bonus, *t[6:])
            row['kills_ours'] += int(2 in victims)
            row['kills_theirs'] += int(1 in victims)
            row['return_total'] += bonus
        path = write_positions(cfg, out, row, events)
        frames = [np.array(json.loads(line)['obs'], dtype=np.float32) for line in path.read_text().splitlines()]
        trs = [(*t[:3], frames[j], *t[4:6], frames[j+1], *t[7:]) for j,t in enumerate(trs)]
        if self.log_fault and iid % 2:
            self.log_fault(path)
        if self.corrupt and iid % 2:
            self.corrupt(row, trs)
        return row, trs

    def migrate(self):
        old = self.trainer()
        old._match_once()
        scale = dict(after_valid=2, previous_config_hash=old.cfg['config_hash'])
        class Scaled(paired.Paired):
            def _config(self, *args):
                cfg = super()._config(*args)
                cfg.pop('config_hash')
                cfg['scale'] = scale
                cfg['config_hash'] = metrics.canonical_hash(cfg)
                return cfg
        # Only the launcher writes migration metadata. Preserve all learner files.
        cfg = dict(old.cfg, instances=[0, 1, 9, 10], scale=scale)
        cfg.pop('config_hash')
        cfg['config_hash'] = metrics.canonical_hash(cfg)
        metrics.atomic_json(old.cfg_path, cfg)
        metrics.atomic_json(old.state_path, dict(old.state, config_hash=cfg['config_hash']))
        def resume(**kw):
            return self.trainer(cls=Scaled, width=4, **kw)
        return old, resume

    def test_migration_reverse_completion_and_resume(self):
        old, resume = self.migrate()
        tr = resume()
        self.assertEqual(agent.learner_hash(tr.learner), agent.learner_hash(old.learner))
        self.assertEqual(tr.rng.getstate(), old.rng.getstate())
        self.assertEqual(tr.state['np_rng_state'], old.state['np_rng_state'])
        self.assertEqual(len(tr.replay), 132)
        order = []
        ready = {i: threading.Event() for i in range(3, 8)}
        ready[7].set()
        def reverse(*args):
            ep = args[2]
            result = self.play(*args)
            self.assertTrue(ready[ep+1].wait(3))
            order.append(ep)
            ready[ep].set()
            return result
        with patch.object(paired.game_actor, 'play', reverse):
            tr._match_once()
        self.assertEqual(order, [6, 5, 4, 3])
        after = resume()
        self.assertEqual([r['game_instance'] for r in after.matches], [0,1,0,1,9,10])
        self.assertEqual([r['config_hash'] for r in after.matches],
                         [old.cfg['config_hash']]*2+[tr.cfg['config_hash']]*4)
        self.assertEqual(len({r['policy_sha256'] for r in after.matches[2:]}), 1)
        self.assertEqual((after.state['commit_seq'], after.learner.train_steps, len(after.replay)), (2,396,396))
        self.assertEqual(agent.learner_hash(tr.learner), agent.learner_hash(after.learner))
        for i, key, wrong in [(0,'config_hash',tr.cfg['config_hash']), (1,'game_instance',10),
                              (2,'config_hash',old.cfg['config_hash']), (4,'game_instance',0)]:
            with patch.dict(after.matches[i], {key: wrong}), self.assertRaises(train.IntegrityError):
                after._check_history()
        after.matches = after.matches[:4]
        after.state['transitions'] = after.state['transitions'][:4]
        after.valid_n = after.global_match = after.pool.total_matches = 4
        with self.assertRaisesRegex(train.IntegrityError, 'incomplete'):
            after._check_history()

    def test_wide_group_boundaries_rotate_without_skipping(self):
        cfg = dict(instances=[0,1,9,10], scale={'after_valid':22}, matches_target=1002)
        for n, ids in [(22,[0,1,9,10]), (98,[0,1]), (100,[9,10,0,1]),
                       (248,[9,10]), (250,[0,1,9,10]), (298,[0,1]),
                       (300,[9,10,0,1]), (1000,[9,10])]:
            self.assertEqual(paired.group_ids(cfg, n), ids)
        n, used = 22, []
        while n < 1002:
            ids = paired.group_ids(cfg, n)
            self.assertIn(len(ids), (2,4))
            self.assertFalse(any(i%100 == 0 or i%250 == 0 for i in range(n+1,n+len(ids))))
            used.extend(ids)
            n += len(ids)
        self.assertEqual(used, [0,1,9,10]*245)

    def test_alarms_snapshot_and_target_shorten_actual_submission(self):
        _, resume = self.migrate()
        tr = resume()
        tr.cfg['matches_target'] = 1002
        for n, ids in [(98, [0,1]), (100, [9,10,0,1]), (248, [9,10]), (250, [0,1,9,10]),
                       (298, [0,1]), (300, [9,10,0,1]), (1000, [9,10])]:
            tr.valid_n = tr.global_match = n
            batch = tr._collect()
            self.assertEqual([(r['game_instance'], r['episode_id']) for r, _ in batch],
                             [(iid, n+i+1) for i, iid in enumerate(ids)])

    def test_reject_bad_scale_metadata_and_invalid_worker_types(self):
        _, resume = self.migrate()
        tr = resume()
        for change in (dict(after_valid=1), dict(after_valid=4), dict(after_valid=False),
                       dict(previous_config_hash=tr.cfg['config_hash'])):
            with patch.dict(tr.cfg['scale'], change), self.assertRaises(train.IntegrityError):
                tr._check_history()
        with patch.dict(tr.matches[0], game_instance=False), self.assertRaises(train.IntegrityError):
            tr._check_history()

    def test_bad_fourth_result_and_mid_commit_rollback(self):
        old, resume = self.migrate()
        tr = resume()
        def bad_last(*args):
            row, trs = self.play(*args)
            if args[2] == 6:
                row['config_hash'] = old.cfg['config_hash']
            return row, trs
        with patch.object(paired.game_actor, 'play', bad_last), self.assertRaises(train.IntegrityError):
            tr._match_once()
        self.assertEqual((tr.valid_n, tr.learner.train_steps, len(tr.replay)), (2,132,132))
        for fault in ('after_episode', 'transition', 'checkpoint', 'state_replace'):
            tr = resume(fault_at=fault)
            with self.assertRaisesRegex(RuntimeError, 'fault injected'):
                tr._match_once()
            restored = resume()
            n = 6 if fault == 'state_replace' else 2
            self.assertEqual((restored.valid_n, len(restored.replay), restored.learner.train_steps), (n,66*n,66*n))
            if n == 2:
                self.assertEqual(agent.learner_hash(restored.learner), agent.learner_hash(old.learner))
                self.assertEqual(restored.rng.getstate(), old.rng.getstate())

    def test_actor_config_and_event_alignment_before_learning(self):
        def move(row, trs):
            a, b = trs[:2]
            trs[:2] = [(*a[:5], b[5], *a[6:]), (*b[:5], a[5], *b[6:])]
        self.event_test = True
        for i, corrupt in enumerate((move, lambda r,t: r.update(kills_theirs=200),
                                     lambda r,t: r.pop('config_hash'), lambda r,t: r.update(config_hash='wrong'))):
            self.corrupt = corrupt
            tr = self.trainer(str(i), option='base-death-free')
            with self.subTest(case=i):
                with self.assertRaises(train.IntegrityError): tr._match_once()
                self.assertEqual((tr.learner.train_steps, len(tr.replay), tr.matches), (0, 0, []))
        self.corrupt = None
        for option in ('base-death-free', 'base-death-cost'):
            tr = self.trainer(option, option=option)
            self.assertEqual([(r['kills'],r['deaths']) for r, _ in tr._collect()], [(2,2)]*2)

    def test_wrong_go_or_relative_owner_prevents_both_updates(self):
        self.event_test = True
        for key in ('go', 'obs'):
            def wrong(path):
                lines = path.read_text().splitlines()
                r = json.loads(lines[2])
                if key == 'go':
                    r['go'] = 3 - r['go']
                else:
                    r['obs'][7] *= -1
                lines[2] = json.dumps(r)
                path.write_text('\n'.join(lines)+'\n')
            self.log_fault = wrong
            tr = self.trainer(key)
            with self.assertRaisesRegex(train.IntegrityError, 'GO owner'):
                tr._match_once()
            self.assertEqual((tr.learner.train_steps, len(tr.replay), tr.matches), (0, 0, []))

    def test_no_missing_partial_or_substituted_position_log(self):
        def wrong(path):
            lines = path.read_text().splitlines()
            lines[1] = json.dumps(dict(json.loads(lines[1]), attempt='previous'))
            path.write_text('\n'.join(lines)+'\n')
        for i, fault in enumerate((lambda p: p.rename(p.with_name('m00002-previous.jsonl')),
                                   lambda p: p.write_bytes(p.read_bytes()[:-6]), wrong,
                                   lambda p: p.write_text(p.read_text().split('\n', 1)[1]))):
            self.log_fault = fault
            tr = self.trainer(str(i))
            with self.subTest(case=i):
                with self.assertRaises(train.IntegrityError): tr._match_once()
                self.assertFalse(tr.matches)
                self.assertEqual(tr.learner.train_steps, 0)

    def test_missing_position_never_becomes_progress(self):
        from unittest.mock import Mock
        from league import league, roll
        from league.roll_test import MockMatchEnv, _StubResetSess
        from tools.live_positions_test import rec
        from tools.paired_eval import check_positions
        tr = self.trainer()
        for ep, end in enumerate((True, False), 1):
            env = MockMatchEnv([{'room':28}, {}, {}, {}, {'room':26}, {'room':20}])
            env.position_dir = str(Path(tr.out)/'game-0/positions')
            Path(env.position_dir).mkdir(parents=True, exist_ok=True)
            env.position_attempt = 'held'
            env.rebind = Mock(return_value=None)
            def fighters(_):
                a = rec(100001, 155, x=1900) if env.step < 3 else rec(100007, 155, x=740)
                if env.step == 4: a = dict(a, dw1=0)
                return {1:{'rec':a}, 2:{'rec':rec(100003, 244, x=820+env.step)}}
            env.read_fighters = fighters
            env.repin = lambda slot, rec: rec
            buf = agent.ReplayProxy(agent.ReplayBuffer(capacity=16))
            row = roll.run_match(env, _StubResetSess(env), Mock(), ep, tr.learner,
                                 tr.pool.members['scripted_anchor'], replay=buf, mirror=True,
                                 tick_fn=Mock(), gamma=.999, t_max=90. if end else .26)
            row['game_instance'] = 0
            prev = row['phi_0']
            for i in [0,1]:
                self.assertEqual(buf.trs[i][6][2], .5)
                self.assertAlmostEqual(buf.trs[i][5], -.001*prev, places=7)
            recovered = league.potential_cont(28, buf.trs[2][6][2], 1)
            self.assertAlmostEqual(buf.trs[2][5], .999*recovered-prev, places=7)
            self.assertAlmostEqual(row['phi_T'], 0 if end else recovered, places=7)
            self.assertAlmostEqual(row['disc_room_err'], 0., places=7)
            check_positions(tr.out, 'held', tr.cfg, row, buf.trs)
            log = Path(env.position_dir) / f'm{ep:05d}-held.jsonl'
            lines = log.read_text().splitlines()
            bad = json.loads(lines[4])
            victim = bad['players'][0]
            victim['valid'] = True
            victim['used']['x'] += 1
            log.write_text('\n'.join([*lines[:4],json.dumps(bad),*lines[5:]])+'\n')
            with self.assertRaisesRegex(train.IntegrityError, 'retired identity'):
                check_positions(tr.out, 'held', tr.cfg, row)
            log.write_text('\n'.join(lines)+'\n')
            t = buf.trs[0]
            buf.trs[0] = (*t[:5], .999*league.potential_cont(28,.5,1)-prev, *t[6:])
            with self.assertRaises(train.IntegrityError):
                check_positions(tr.out, 'held', tr.cfg, row, buf.trs)

    def test_actual_position_writer_and_slot_two(self):
        from league import roll, slots
        from league.roll_test import MockMatchEnv, _StubResetSess
        from tools.live_positions_test import rec
        tr = self.trainer()
        env = MockMatchEnv([{}, {}, {'room': 30}, {'room': 31}, {'room': 32}, {'room': 20}])
        env.position_dir = str(Path(tr.out)/'game-0/positions')
        Path(env.position_dir).mkdir(parents=True)
        env.position_attempt = '12345'
        env.read_fighters = lambda bindings: {
            1: {'rec': rec(100001 + int(env.step >= 2), 155, live=env.step != 1)},
            2: {'rec': rec(100003, 244)}}
        env.repin = lambda slot, r: r
        env.rebind = lambda slot, bindings, **kw: rec(100010+slot, bindings['type_of'][slot], 200*slot)
        proxy = agent.ReplayProxy(agent.ReplayBuffer(capacity=10))
        opp = tr.pool.members['scripted_anchor']
        row = roll.run_match(env, _StubResetSess(env), slots.SlotDispatcher(1, send_fn=lambda cmds: None),
                             1, tr.learner, opp, replay=proxy, rng=roll.random.Random(0), eps=0.,
                             gamma=.999, r_kill=.05, r_death=-.05, terminal=tr.cfg['terminal'])
        self.assertEqual((row['learner_slot'], row['kills_ours'], row['kills_theirs']), (2, 1, 0))
        row = paired.baseline_runs.match_row(tr.cfg, 0, dict(row, config_hash=tr.cfg['config_hash']))
        result, _ = paired.validate(tr.cfg, 0, 1, opp, (row, proxy.trs), out=tr.out, attempt=env.position_attempt)
        self.assertEqual(result['position_sha256'], metrics.file_sha256(Path(tr.out)/result['position_log']))

    def test_reverse_completion_resume_and_replay(self):
        a = self.trainer()
        a._match_once()
        self.assertEqual(self.seen[0][2], self.seen[1][2])
        self.assertEqual(a.valid_n, 2)
        self.assertEqual(a.state['commit_seq'], 1)
        self.assertEqual([r['game_instance'] for r in a.matches], [0, 1])
        self.assertEqual([r['match_number'] for r in a.matches], [1, 2])
        self.assertEqual(a.learner.train_steps, 132)
        a._match_once()
        self.first = 1
        self.trainer('other')._match_once()
        b = self.trainer('other')
        self.assertEqual(self.seen[4][0], 1)
        self.assertEqual(len(b.replay), 132)
        self.assertEqual(b.replay.nstep_at(65, n_step=15)[3], 1.)
        b._match_once()
        self.assertEqual(agent.learner_hash(a.learner), agent.learner_hash(b.learner))
        self.assertEqual(a.state['np_rng_state'], b.state['np_rng_state'])
        self.assertEqual(a.rng.getstate(), b.rng.getstate())
        self.assertEqual(a.state['transitions'], b.state['transitions'])
        self.assertEqual(a.cfg['gamma'], .999)
        self.assertEqual(a.cfg['pbrs'], 'cont_trunc')
        self.assertEqual(a.cfg['r_death'], -.05)
        free = self.trainer('free', 'base-death-free')
        self.assertEqual(free.cfg['r_death'], 0.)
        self.assertEqual(a.cfg['initial_learner_sha256'], free.cfg['initial_learner_sha256'])
        with self.assertRaises(train.ConfigError):
            self.trainer(option='base-death-free')

    def test_crash_rolls_back_both_or_neither(self):
        for fault in ('after_episode', 'jsonl_fsync', 'transition', 'checkpoint', 'pool', 'state_replace'):
            with self.subTest(fault=fault):
                tr = self.trainer(fault, fault_at=fault)
                with self.assertRaisesRegex(RuntimeError, 'fault injected'):
                    tr._match_once()
                resumed = self.trainer(fault)
                n = 2 if fault == 'state_replace' else 0
                self.assertEqual((resumed.valid_n, len(resumed.matches), len(resumed.replay)), (n, n, 66*n))
                if not n:
                    resumed._match_once()
                self.assertEqual([r['episode_id'] for r in resumed.matches], [1, 2])
                self.assertEqual(len(resumed.state['transitions']), 2)

    def test_reject_bad_actor_before_learning(self):
        def change(index, value):
            def corrupt(row, trs):
                trs[0] = (*trs[0][:index], value, *trs[0][index+1:])
            return corrupt
        def redistribute(row, trs):
            trs[0] = (*trs[0][:5], 50., *trs[0][6:])
            trs[1] = (*trs[1][:5], -50., *trs[1][6:])
        for i, corrupt in enumerate((lambda r, t: r.update(game_instance=0),
                                     lambda r, t: r.update(kills_ours=-1),
                                     lambda r, t: r.update(learner_slot=3),
                                     change(4, .5), change(2, 900), change(7, 2), redistribute,
                                     change(6, np.zeros(agent.OBS_DIM)),
                                     lambda r, t: r.update(outcome='aborted'),
                                     lambda r, t: r.update(return_total=float('nan')),
                                     lambda r, t: t.pop(),
                                     lambda r, t: t.reverse(),
                                     lambda r, t: t[0][3].fill(float('inf')))):
            self.corrupt = corrupt
            tr = self.trainer(str(i))
            with self.assertRaises(train.IntegrityError):
                tr._match_once()
            self.assertEqual(tr.learner.train_steps, 0)
            self.assertEqual(json.loads(Path(tr.state_path).read_text())['valid_n'], 0)
