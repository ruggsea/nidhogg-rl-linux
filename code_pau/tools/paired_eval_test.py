"""Offline paired evaluation using real Trainer commits and simulated workers."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import random
import tempfile
import threading
import unittest
from unittest.mock import patch

from league import agent, metrics, slots, train
from league.train_test import FakeEnv, make_baseline, valid_rec
from tools import baseline_runs, game_actor, s3_baseline


def write_positions(cfg, out, row, events):
    iid, ep = row['game_instance'], row['episode_id']
    attempt = cfg.get('_position_attempt', 'fixture')
    path = Path(out)/f'game-{iid}'/'positions'/f'm{ep:05d}-{attempt}.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    from league import fsm
    row['room_events'] = [dict(room=29, name=fsm.ROOM_MAP[29], elapsed_s=0.)]
    row['deaths_by_slot'] = {1:{}, 2:{}}
    owner = 0
    with path.open('w') as f:
        for step in range(row['steps']+1):
            entry = dict(episode_id=ep, step=step, room=29, learner_slot=row['learner_slot'],
                         attempt=attempt, monotonic_ns=100000000000+step*66000000)
            if step == 0:
                entry.update(spawn_x={1:897., 2:1023.}, start_s=100.)
            if step == row['steps'] and row['outcome'] in ('win', 'loss'):
                winner = row['learner_slot'] if row['outcome'] == 'win' else 3-row['learner_slot']
                end = 32 if winner == 1 else 26
                row['room_seq'] = [29, end]
                row['room_events'].extend(dict(room=k, name=fsm.ROOM_MAP[k], elapsed_s=t) for k,t in [(end,31.),(20,40.)])
                entry.update(event='terminal', room=end, masked=True, outcome=row['outcome'], winner=winner,
                             polls=[[end, 31.], [20, 40.]], monotonic_ns=140000000000)
            else:
                players = []
                for s in (1, 2):
                    died = s in events.get(step, ())
                    marked = died or s in events.get(step+1, ())
                    rid = 100000 + s + 10*sum(s in v for k,v in events.items() if k < step)
                    rec = dict(id=rid, type=155 if s == 1 else 244, body_spr=297 if marked else 445, y=160)
                    players.append(dict(slot=s, valid=True, raw=rec, used=rec, gap=0, reason=None,
                                        death=died, cause='combat' if died else None))
                    if died:
                        counts = row['deaths_by_slot'][s]
                        counts['combat'] = counts.get('combat', 0) + 1
                victims = events.get(step, ())
                if victims:
                    owner = 3-victims[0] if len(victims)==1 else 0
                obs = [.5]*agent.OBS_DIM
                obs[7] = 0. if not owner else 1. if owner == row['learner_slot'] else -1.
                entry.update(players=players, hud_owner=0, go=owner, obs=obs)
            f.write(json.dumps(entry)+'\n')
    return path


class PairEvalTests(unittest.TestCase):
    def setUp(self):
        from tools.paired_eval import EvalMixin
        class Paired(EvalMixin, train.Trainer):
            pass
        self.cls = Paired
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.base = make_baseline(str(self.root/'base'))
        self.workers = {i: stack.enter_context(ThreadPoolExecutor(1)) for i in (6, 7)}
        self.barrier = threading.Barrier(2, timeout=2)
        self.seen = []
        self.bad = None
        self.abort = set()
        self.wins = 20
        stack.enter_context(patch.object(game_actor, 'play', self.simulate))

    def trainer(self):
        tr = self.cls(str(self.root/'run'), self.base, metrics.file_sha256(self.base), seed=1, env=FakeEnv())
        tr.cfg.update(baseline_runs.settings('base-death-free', 1))
        tr.workers = self.workers
        return tr

    def simulate(self, cfg, iid, ep, learner, opp, policy, eps, seed, out, training=True):
        self.assertEqual((training, eps), (False, 0.))
        self.assertEqual(policy is None, opp.kind == 'scripted')
        self.assertEqual(out, str(self.root/'run'))
        self.assertIs(type(seed), int)
        if self.barrier:
            self.barrier.wait()
        slot = slots.choose_slots(random.Random(seed))[0]
        self.seen.append((ep, iid, slot, opp.opp_id, getattr(learner, 'step', None)))
        if ep in self.abort:
            outcome = 'aborted'
        else:
            outcome = 'win' if (ep-1) % 20 < self.wins else 'timeout'
        rec = dict(valid_rec(ep, outcome, opp=opp.opp_id, anchor=opp.is_anchor), episode_id=ep, learner_slot=slot,
                   game_instance=iid, return_total=1., steps=10, disc_room_err=0., run_name=cfg['run_name'],
                   option=cfg['option'], random_start=cfg['seed'], match_number=ep, config_hash=cfg['config_hash'],
                   dir_of={'1': 1, '2': -1}, room_seq=[29], kills_ours=0, kills_theirs=0)
        rec['return_total'] = cfg['terminal'].get(outcome, 0.)
        write_positions(cfg, out, rec, {})
        if self.bad and iid == 7:
            return self.bad(rec)
        return rec, []

    def test_candidate_promotion_rng_resume_and_eviction(self):
        tr = self.trainer()
        expected = random.Random(); expected.setstate(tr.rng.getstate())
        before = agent.learner_hash(tr.learner)
        for n in (250, 500):
            tr.pool.total_matches = n
            tr._candidate_group()
            rows = tr.eval_rows[-20:]
            self.assertEqual([r['learner_slot'] for r in rows], [slots.choose_slots(expected)[0] for _ in range(20)])
            self.assertEqual(tr.rng.getstate(), expected.getstate())
            self.assertEqual([r['game_instance'] for r in rows], [6, 7]*10)
            self.assertTrue(all(not r['train'] and not r['replay'] and r['eval_type']=='candidate' for r in rows))
            self.assertEqual(tr.pool.nearest_predecessor().opp_id, f'snap_m{n}')
            tr = self.trainer()
        self.assertFalse(tr.pool.members['snap_m250'].active)
        self.assertEqual(len(tr.eval_rows), 40)
        self.assertEqual((tr.matches, tr.valid_n, len(tr.replay)), ([], 0, 0))
        self.assertEqual(agent.learner_hash(tr.learner), before)

    def test_mid_eval_resume_discards_uncommitted_rows(self):
        tr = self.trainer(); tr.pool.total_matches = 250; tr._commit()
        tr.fault_at = 'mid_eval'
        with self.assertRaisesRegex(RuntimeError, 'mid_eval'):
            tr._candidate_group()
        self.assertEqual(len(tr.eval_rows), 10)
        first = sorted(self.seen)
        tr = self.trainer()
        self.assertFalse(tr.eval_rows)
        self.seen.clear(); self.wins = 1
        tr._candidate_group()
        self.assertEqual(first, sorted(self.seen)[:10])
        self.assertEqual(tr.pool.history[-1]['decision'], 'discard')
        self.assertEqual(len(self.trainer().eval_rows), 20)

    def pending(self):
        tr = self.trainer()
        tr.state.update(rebaseline_pending=True, baseline_seq=1,
                        baseline_segments=[dict(status='pending', baseline_seq=1, n_baseline=50)])
        tr._commit()
        return tr

    def test_rebaseline_is_frozen_balanced_and_disjoint(self):
        tr = self.pending(); before = tr.rng.getstate()
        tr._baseline_segment()
        tr = self.trainer()
        rows = tr.eval_rows
        self.assertEqual(len(rows), 50)
        self.assertEqual(tr.rng.getstate(), before)
        self.assertFalse(tr.state['rebaseline_pending'])
        self.assertTrue(all(r['baseline_seq']==1 and r['eval_type']=='baseline' and r['kills']==0 for r in rows))
        self.assertEqual([(r['opp_id'],r['learner_slot']) for r in rows],
                         [(s['anchor_id'],s['learner_slot']) for s in s3_baseline.build_schedule(50, 1001)])
        self.assertEqual([s[-1] for s in sorted(self.seen)[:4]], [1,1,11,11])
        summary = json.loads((self.root/'run/baseline.json').read_text())['segments'][0]['summary']
        self.assertEqual(summary['valid_n'], 50)
        self.assertEqual(summary['anchor_counts'], {'scripted_anchor':25, 's2_anchor':25})
        self.assertEqual(summary['learner_slot_counts'], {'1':25, '2':25})
        tr.pool.total_matches = 250; tr._candidate_group()
        self.assertEqual(len({r['episode_id'] for r in tr.eval_rows}), 70)
        self.assertEqual(metrics.load_match_records(tr.matches_path), [])

    def test_rebaseline_retries_only_aborted_slot(self):
        self.barrier = None
        self.abort.add(7001001)
        tr = self.pending(); tr._baseline_segment()
        self.assertEqual(len(tr.eval_rows), 51)
        self.assertEqual(tr.state['baseline_segments'][0]['aborted_attempts'], 1)
        aborted, = [r for r in tr.eval_rows if r['valid_index'] is None]
        retried, = [r for r in tr.eval_rows if r['valid_index']==1]
        for key in ('learner_slot','opp_id','game_instance'):
            self.assertEqual(aborted[key], retried[key])

    def test_hard_stop_aborts_pair_and_restarts_pending_segment(self):
        def stop(rec):
            raise RuntimeError('position unavailable for 90 consecutive reads')
        tr = self.pending(); self.bad = stop
        with self.assertRaisesRegex(RuntimeError, '90 consecutive'):
            tr._baseline_segment()
        tr = self.trainer()
        self.assertTrue(tr.state['rebaseline_pending'])
        self.assertEqual(tr.eval_rows, [])
        self.bad = None
        tr._baseline_segment()
        self.assertEqual(len(self.trainer().eval_rows), 50)

    def test_wide_training_still_evaluates_only_the_first_pair(self):
        tr = self.pending()
        tr.cfg['instances'] = [6, 7, 15, 16]
        tr._baseline_segment()
        tr.pool.total_matches = 250
        tr._candidate_group()
        self.assertEqual([r['game_instance'] for r in tr.eval_rows], [6, 7]*35)
        self.assertEqual(len(tr.replay), 0)

    def test_reject_duplicate_instances_before_submission(self):
        tr = self.trainer()
        tr.cfg['instances'] = [6, 6]
        self.barrier = None
        with self.assertRaises(train.IntegrityError):
            tr._candidate_group()
        self.assertFalse(self.seen)

    def test_eval_clips_stay_private_until_commit(self):
        tr = self.trainer()
        game = self.root/'run/game-6'
        staged = game/'.pending'
        staged.mkdir(parents=True)
        for name in ('900001.mp4', '900001.json'):
            (staged/name).write_bytes(b'test')
        tr.pool.total_matches = 250
        tr.fault_at = 'mid_eval'
        with self.assertRaisesRegex(RuntimeError, 'mid_eval'):
            tr._candidate_group()
        self.assertFalse((game/'clips').exists())
        self.assertFalse((game/'eval_clips').exists())
        self.assertEqual(sorted(p.name for p in staged.iterdir()), ['900001.json', '900001.mp4'])

    def test_reject_eval_config_and_false_death_count(self):
        tr = self.trainer()
        for kind in ('missing', 'wrong', 'count'):
            def corrupt(r):
                if kind == 'missing': del r['config_hash']
                if kind == 'wrong': r['config_hash'] = 'wrong'
                if kind == 'count': r['kills_theirs'] = 2
                return r, []
            self.bad = corrupt
            with self.subTest(kind=kind), self.assertRaises(train.IntegrityError):
                tr._candidate_group()
            self.assertFalse(tr.eval_rows)
            self.assertFalse(tr.pool.history)

    def test_bad_worker_rejected_before_publication(self):
        tr = self.trainer()
        for bad in (lambda r: (r, [1]), lambda r: (dict(r, game_instance=6), []),
                    lambda r: (dict(r, learner_slot=3-r['learner_slot']), []),
                    lambda r: (dict(r, episode_id=42), []), lambda r: (dict(r, opp_id='wrong'), [])):
            self.bad = bad
            with self.assertRaises(train.IntegrityError):
                tr._candidate_group()
            self.assertFalse(tr.eval_rows)
            self.assertFalse(tr.pool.history)
