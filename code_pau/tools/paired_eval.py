"""Frozen two-game evaluation. Trainer commits only completed groups."""
from concurrent.futures import FIRST_EXCEPTION, wait
import hashlib
import json
import math
from pathlib import Path
import random

from league import agent, metrics, slots, train
from tools import baseline_runs, game_actor, s3_baseline as baseline


def _seed_for(slot):
    # game_actor builds random.Random(seed); choose_slots is its first draw.
    return next(s for s in range(100) if slots.choose_slots(random.Random(s))[0] == slot)


def _separate_clip(out, iid, episode):
    game = Path(out) / f'game-{iid}'
    for suffix in ('json', 'mp4'):
        src = game / 'clips' / f'{episode:06d}.{suffix}'
        if src.exists():
            dest = game / 'eval_clips'
            dest.mkdir(exist_ok=True)
            src.replace(dest / src.name)


class EvalMixin:
    def _eval_instances(self):
        ids = self.cfg['instances']
        if len(ids) != 2 or ids[0] == ids[1] or any(i not in self.workers for i in ids):
            raise train.IntegrityError('evaluation requires two distinct workers')
        if self._pending_transition or len(self.eval_rows) != self.state['eval_rows_n']:
            raise train.IntegrityError('evaluation requires a committed starting state')
        return ids

    def _eval_pair(self, jobs):
        pending = []
        before = agent.learner_hash(self.learner)
        for iid, ep, learner, opp, slot in jobs:
            seed = _seed_for(slot)
            fut = self.workers[iid].submit(game_actor.play, self.cfg, iid, ep, learner, opp,
                                           self._opp_policy(opp), 0., seed, self.out, False)
            pending.append((iid, ep, opp, slot, seed, fut))
        done, _ = wait([p[-1] for p in pending], return_when=FIRST_EXCEPTION)
        for future in done:
            future.result()
        if agent.learner_hash(self.learner) != before:
            raise train.IntegrityError('evaluation changed learner')
        rows = []
        for iid, ep, opp, slot, seed, future in pending:
            rec, trs = future.result()
            row = baseline_runs.match_row(self.cfg, iid, rec)
            if (trs != [] or rec['episode_id'] != ep or rec['opp_id'] != opp.opp_id
                    or rec['learner_slot'] != slot or rec['is_anchor'] != opp.is_anchor
                    or any(rec.get(k) != row[k] for k in ('option', 'run_name', 'game_instance',
                                                          'match_number', 'random_start'))
                    or rec['outcome'] not in metrics.VALID_OUTCOMES | {'aborted'}
                    or not abs(rec['disc_room_err']) < 1e-5 or not math.isfinite(rec['return_total'])):
                raise train.IntegrityError('invalid evaluation result')
            _separate_clip(self.out, iid, ep)
            row.update(config_hash=self.cfg['config_hash'], actor_seed=seed, eps=0., train=False, replay=False)
            rows.append(row)
        return rows

    def _eval_log(self, row):
        metrics.append_fsync(self.eval_path, row)
        self.eval_rows.append(row)

    def _candidate_group(self):
        instances = self._eval_instances()
        prev = self.pool.nearest_predecessor()
        cid = f'snap_m{self.pool.total_matches}'
        path = str(Path(self.out) / 'checkpoints' / f'cand_{cid}.npz')
        self.learner.save(path)
        wins = 0
        for i in range(0, train.K_EVAL, 2):
            first = 900000 + len(self.eval_rows) + 1
            jobs = [(iid, first+j, self.learner, prev, slots.choose_slots(self.rng)[0])
                    for j, iid in enumerate(instances)]
            for row in self._eval_pair(jobs):
                row.update(eval_type='candidate', candidate_id=cid, prev_id=prev.opp_id)
                self._eval_log(row)
                wins += int(row['outcome'] == 'win')
            if i+2 == train.K_EVAL//2:
                self._fault('mid_eval')
        self.pool.evaluate_candidate(cid, path, wins, eval_games=train.K_EVAL, prev_id=prev.opp_id)
        self._log(f"candidate {cid} wins={wins}/{train.K_EVAL} decision={self.pool.history[-1]['decision']}")
        self._pending_transition = None
        self._commit()

    def _baseline_segment(self):
        seq = int(self.state['baseline_seq'])
        segment = next(s for s in reversed(self.state['baseline_segments']) if s['status'] == 'pending')
        start = len(self.eval_rows)
        schedule = baseline.build_schedule(50, int(self.cfg['seed'])*1000 + seq)
        instances = self._eval_instances()
        # Subprocesses get copies. Carry the scripted action phase per game, not per submission.
        phase = {iid: baseline.ScriptedLearner().step for iid in instances}
        valid, attempts = [], 0
        for offset in range(0, len(schedule), 2):
            remaining = dict(zip(instances, schedule[offset:offset+2]))
            while remaining:
                jobs = []
                for iid, item in remaining.items():
                    if attempts >= 1000:
                        raise train.IntegrityError('baseline episode range exhausted')
                    attempts += 1
                    ep = 7000000 + seq*1000 + attempts
                    learner = baseline.ScriptedLearner()
                    learner.step = phase[iid]
                    jobs.append((iid, ep, learner, self.pool.members[item['anchor_id']], item['learner_slot']))
                for row in self._eval_pair(jobs):
                    iid = row['game_instance']
                    item = remaining[iid]
                    ok = row['outcome'] in metrics.VALID_OUTCOMES
                    row.update(eval_type='baseline', baseline_seq=seq, candidate_id=None, prev_id=None,
                               attempt=row['episode_id']-7000000-seq*1000, scripted_step_start=phase[iid],
                               valid_index=item['row'] if ok else None, scheduled_anchor=item['anchor_id'],
                               scheduled_learner_slot=item['learner_slot'])
                    self._eval_log(row)
                    phase[iid] += row['steps']
                    if ok:
                        valid.append(row)
                        del remaining[iid]
        if len(valid) != 50:
            raise train.IntegrityError('incomplete anchor schedule')
        summary = baseline.summarize_rows(valid, 50, attempts-50, schedule)
        canon = '\n'.join(json.dumps(r, sort_keys=True, separators=(',', ':')) for r in valid)
        summary.update(rows_sha256=hashlib.sha256(canon.encode()).hexdigest(), attempts=attempts,
                       anchors=self.cfg['anchors'], policy=dict(baseline.ScriptedLearner().info(),
                                                               weights_sha256=None, phase='per_game'))
        segment.update(status='complete', finished_at=metrics.now_iso(), rows_start=start+1,
                       rows_end=len(self.eval_rows), summary=summary, aborted_attempts=attempts-50)
        self.state['rebaseline_pending'] = False
        metrics.atomic_json(Path(self.out)/'baseline.json', dict(self.baseline, segments=self.state['baseline_segments']))
        self._log(f'rebaseline segment {seq} complete rows={start+1}..{len(self.eval_rows)}')
        self._pending_transition = None
        self._commit()
