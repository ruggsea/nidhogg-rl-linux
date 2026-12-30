"""Frozen two-game evaluation. Trainer commits only completed groups."""
from concurrent.futures import FIRST_EXCEPTION, wait
import hashlib
import json
import math
from pathlib import Path
import random
from uuid import uuid4

from league import agent, fsm, league, metrics, slots, train
from tools.combat import Combat
from tools import baseline_runs, game_actor, live_positions, s3_baseline as baseline


def _seed_for(slot):
    # game_actor builds random.Random(seed); choose_slots is its first draw.
    return next(s for s in range(100) if slots.choose_slots(random.Random(s))[0] == slot)


def actor_config(cfg):
    # Submission identity is not a training hyperparameter. Never glob for the latest retry.
    return dict(cfg, _position_attempt=str(uuid4().int))


def _check_terminal(cfg, row, initial, prev, event):
    """Reconstruct the result from raw room observations and the reset spawn order."""
    room, polls = event['room'], event['polls']
    if (room not in (26, 32) or not polls or polls[0][0] != room or event['masked'] is not True
            or any(k in event for k in ('obs', 'players', 'death', 'kills_ours', 'kills_theirs'))):
        raise train.IntegrityError('invalid terminal event')
    spawn = initial['spawn_x']
    dirs, _, winners = slots.bind_match_dirs({i: spawn[str(i)] for i in (1, 2)})
    if row['dir_of'] != {str(i): d for i, d in dirs.items()}:
        raise train.IntegrityError('spawn direction mismatch')
    limit = cfg['T_max']
    previous = -1.
    for i, (seen, elapsed) in enumerate(polls):
        if (not math.isfinite(elapsed) or elapsed < 0 or elapsed <= previous or previous >= limit
                or (seen != room and not (seen == 20 and i == len(polls)-1))):
            raise train.IntegrityError('invalid terminal sequence')
        previous = elapsed
    if (round((initial['start_s']+polls[0][1])*1e9) < prev['monotonic_ns']
            or event['monotonic_ns'] != round((initial['start_s']+elapsed)*1e9)
            or row['duration_s'] != round(elapsed, 3)):
        raise train.IntegrityError('terminal timestamp mismatch')
    winner, outcome = None, 'timeout'
    cutoff = polls[0][1] + live_positions.STATS_WAIT_S
    if (cutoff < limit and elapsed >= cutoff) or (elapsed < limit and seen != 20):
        raise train.IntegrityError('unverified match stats')
    if elapsed < limit:
        winner = winners[room]
        outcome = 'win' if winner == row['learner_slot'] else 'loss'
    if event['winner'] != winner or event['outcome'] != outcome or row['outcome'] != outcome:
        raise train.IntegrityError('wrong terminal outcome')


def check_positions(out, attempt, cfg, row, trs=None):
    ep, iid, slot = row['episode_id'], row['game_instance'], row['learner_slot']
    relative = Path(f'game-{iid}')/'positions'/f'm{ep:05d}-{attempt}.jsonl'
    path = Path(out)/relative
    if any(type(row[k]) is not int or row[k] < 0 for k in ('steps', 'kills_ours', 'kills_theirs')):
        raise train.IntegrityError('invalid event counts')
    if row['outcome'] == 'aborted' and row['steps'] == 0 and not path.exists():
        if row['kills_ours'] or row['kills_theirs'] or row['return_total']:
            raise train.IntegrityError('events before initial position')
        return
    try:
        raw = path.read_bytes()
        lines = raw.splitlines()
        if not raw.endswith(b'\n') or len(lines) != row['steps']+1:
            raise train.IntegrityError('partial position log')
        kills = deaths = 0
        total = 0.
        direction = row['dir_of'][str(slot)]
        rooms = [29]
        detector = Combat()
        awaiting, retired = {}, set()
        owner = 0
        causes = {1: {}, 2: {}}
        timeline = []
        def room_event(room, elapsed):
            if not timeline or timeline[-1]['room'] != room:
                timeline.append(dict(room=room, name=fsm.ROOM_MAP[room], elapsed_s=round(elapsed, 6)))
        for step, line in enumerate(lines):
            record = json.loads(line)
            if (record['attempt'] != attempt or record['episode_id'] != ep or record['step'] != step
                    or record['learner_slot'] != slot):
                raise train.IntegrityError('wrong position attempt or step')
            if record.get('event') == 'terminal':
                if not step or step != row['steps']:
                    raise train.IntegrityError('misplaced terminal event')
                _check_terminal(cfg, row, initial, prev, record)
                for seen, elapsed in record['polls']:
                    room_event(seen, elapsed)
                rooms.append(record['room'])
                before = last_phi
                final = before if row['outcome'] == 'timeout' else 0.
                reward = cfg['gamma']*final - before + cfg['terminal'][row['outcome']]
                if trs is not None:
                    tr = trs[step-1]
                    if (tr[2] != prev['room'] or list(tr[3]) != prev['obs'] or tr[7] is not True
                            or list(tr[6]) != [0.]*cfg['obs_dim'] or not abs(tr[5]-reward) < 1e-7):
                        raise train.IntegrityError('terminal replay mismatch')
                total += reward
                continue
            if (record['room'] not in (27, 28, 29, 30, 31, 33) or len(record['obs']) != cfg['obs_dim']
                    or (step == row['steps'] and row['outcome'] in ('win', 'loss'))):
                raise train.IntegrityError('missing terminal event or invalid playable frame')
            if record['room'] != rooms[-1]:
                rooms.append(record['room'])
            players = record['players']
            if ([p['slot'] for p in players] != [1, 2] or any(type(p['death']) is not bool for p in players)):
                raise train.IntegrityError('invalid death evidence')
            if not step:
                initial = record
            room_event(record['room'], record['monotonic_ns']/1e9 - initial['start_s'])
            if step:
                for p, prior in zip(players, prev['players']):
                    pin, old = p['raw'], prior['used']
                    destroyed = (pin and pin.get('dw1') == 0 and pin['id'] == old['id'] and pin['type'] == old['type'])
                    if destroyed:
                        retired.add(old['id'])
                    if record['room'] != prev['room'] or destroyed:
                        awaiting[p['slot']] = old
                if any(p['valid'] and p['used']['id'] in retired for p in players):
                    raise train.IntegrityError('stale fighter: retired identity')
            if awaiting:
                for p in players:
                    if p['slot'] in awaiting and p['valid']:
                        old = awaiting.pop(p['slot'])
                        if all(p['used'][k] == old[k] for k in ('id', 'x', 'y')):
                            raise train.IntegrityError('stale fighter after crossing')
                # Include the first recovered frame, not just missing frames.
                visible = {p['slot']: p['used'] for p in players if p['slot'] not in awaiting}
                masked = slots.canonical_obs(slot, direction, visible.get(slot), visible.get(3-slot),
                                             record['room'], record['go'], record['obs'][8], 1.)
                if cfg.get('sword_obs'):  # 25-D obs; reconstruction target is the same base 10-D
                    if list(record['obs'][:10]) != list(masked): raise train.IntegrityError('stale crossing observation')
                elif list(masked) != record['obs']:
                    raise train.IntegrityError('stale crossing observation')
            expected = detector.step(record['room'], players, record['hud_owner'])
            if detector.owner:
                owner = detector.owner
            elif expected:
                owner = 3 - next(iter(expected)) if len(expected) == 1 else 0
            arrow_rel = 0. if not owner else 1. if owner == slot else -1.
            if record['go'] != owner or record['obs'][7] != arrow_rel:
                raise train.IntegrityError('GO owner differs from logged or observed value')
            for p in players:
                cause = expected.get(p['slot'])
                if p['cause'] != cause or p['death'] != (cause is not None):
                    raise train.IntegrityError('death event disagrees with player records')
                if cause:
                    counts = causes[p['slot']]
                    counts[cause] = counts.get(cause, 0) + 1
            victims = set(expected)
            kill, death = 3-slot in victims, slot in victims
            if step == 0:
                if kill or death:
                    raise train.IntegrityError('death before first transition')
                initial = prev = record
                last_phi = league.potential_cont(record['room'], record['obs'][2], direction)
                continue
            kills += kill
            deaths += death
            done = step == row['steps']
            measured = league.potential_cont(record['room'], record['obs'][2], direction, done=done, outcome=row['outcome'])
            phi = measured if players[slot-1]['valid'] else last_phi
            progress = cfg['gamma'] * phi - last_phi
            last_phi = phi
            reward = progress + (cfg['r_kill']*kill + cfg['r_death']*death)
            if done:
                reward += cfg['terminal'].get(row['outcome'], 0.)
            if trs is not None:
                tr = trs[step-1]
                if (tr[2] != prev['room'] or list(tr[3]) != prev['obs'] or list(tr[6]) != record['obs']
                        or not abs(tr[5]-reward) < 1e-7):
                    raise train.IntegrityError(f'position or reward mismatch at step {step}')
            total += reward
            prev = record
        if rooms != row['room_seq'] or timeline != row['room_events']:
            raise train.IntegrityError('position room sequence mismatch')
        if {int(k): v for k,v in row['deaths_by_slot'].items()} != causes:
            raise train.IntegrityError('death cause counts disagree')
        if (kills, deaths) != (row['kills_ours'], row['kills_theirs']) or not abs(total-row['return_total']) < 1e-6:
            raise train.IntegrityError('position event counts or return mismatch')
    except (OSError, ValueError, IndexError, KeyError, TypeError) as exc:
        raise train.IntegrityError(f'invalid position log: {relative}') from exc
    row.update(position_log=str(relative), position_sha256=hashlib.sha256(raw).hexdigest())


class EvalMixin:
    def _eval_instances(self):
        ids = self.cfg['instances']
        if len(ids) < 2 or len(set(ids)) != len(ids) or any(i not in self.workers for i in ids):
            raise train.IntegrityError('evaluation requires distinct workers')
        if self._pending_transition or len(self.eval_rows) != self.state['eval_rows_n']:
            raise train.IntegrityError('evaluation requires a committed starting state')
        return ids

    def _eval_pair(self, jobs):
        pending = []
        before = agent.learner_hash(self.learner)
        for iid, ep, learner, opp, slot in jobs:
            seed = _seed_for(slot)
            cfg = actor_config(self.cfg)
            fut = self.workers[iid].submit(game_actor.play, cfg, iid, ep, learner, opp,
                                           self._opp_policy(opp), 0., seed, self.out, False)
            pending.append((iid, ep, opp, slot, seed, cfg['_position_attempt'], fut))
        done, _ = wait([p[-1] for p in pending], return_when=FIRST_EXCEPTION)
        for future in done:
            future.result()
        if agent.learner_hash(self.learner) != before:
            raise train.IntegrityError('evaluation changed learner')
        rows = []
        for iid, ep, opp, slot, seed, attempt, future in pending:
            rec, trs = future.result()
            if not rec.get('config_hash') or rec['config_hash'] != self.cfg['config_hash']:
                raise train.IntegrityError('wrong evaluation config hash')
            row = baseline_runs.match_row(self.cfg, iid, rec)
            if (trs != [] or rec['episode_id'] != ep or rec['opp_id'] != opp.opp_id
                    or rec['learner_slot'] != slot or rec['is_anchor'] != opp.is_anchor
                    or any(rec.get(k) != row[k] for k in ('option', 'run_name', 'game_instance',
                                                          'match_number', 'random_start'))
                    or rec['outcome'] not in metrics.VALID_OUTCOMES | {'aborted'}
                    or not abs(rec['disc_room_err']) < 1e-5 or not math.isfinite(rec['return_total'])):
                raise train.IntegrityError('invalid evaluation result')
            check_positions(self.out, attempt, self.cfg, row)
            row.update(actor_seed=seed, eps=0., train=False, replay=False)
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
        for i in range(0, train.K_EVAL, len(instances)):
            first = 900000 + len(self.eval_rows) + 1
            jobs = [(iid, first+j, self.learner, prev, slots.choose_slots(self.rng)[0])
                    for j, iid in enumerate(instances[:train.K_EVAL-i])]
            for row in self._eval_pair(jobs):
                row.update(eval_type='candidate', candidate_id=cid, prev_id=prev.opp_id)
                self._eval_log(row)
                wins += int(row['outcome'] == 'win')
            if i < train.K_EVAL//2 <= i+len(instances):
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
        instances = self._eval_instances()[:2]  # The scripted phase is defined per game of a pair.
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
