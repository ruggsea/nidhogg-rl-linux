"""All games of a round sample one frozen policy. Commit the round in episode order or not at all."""
import json
from concurrent.futures import FIRST_EXCEPTION, wait
from pathlib import Path

import numpy as np

from league import agent, fsm, metrics, train
from tools import baseline_runs, game_actor, sword_obs
from tools.paired_eval import EvalMixin, actor_config, check_positions


def require(ok, message):
    if not ok:
        raise train.IntegrityError(message)


def validate(cfg, iid, episode, opp, result, *, out=None, attempt=None):
    rec, trs = result
    require(rec.get('config_hash') and rec['config_hash'] == cfg['config_hash'], 'wrong actor config hash')
    row = baseline_runs.match_row(cfg, iid, rec)
    require(all(row[k] == rec[k] for k in ('option', 'run_name', 'game_instance', 'match_number', 'random_start')),
            'wrong actor identity')
    require(rec['episode_id'] == episode and rec['opp_id'] == opp.opp_id and rec['is_anchor'] == opp.is_anchor,
            'wrong episode or opponent')
    require(rec['outcome'] in metrics.VALID_OUTCOMES and len(trs) == rec['steps'] > 0, 'invalid episode')
    require(abs(rec['disc_room_err']) < 1e-5, 'progress reward mismatch')
    require(rec['learner_slot'] in (1, 2) and all(type(rec[k]) is int and 0 <= rec[k] <= len(trs)
            for k in ('kills_ours', 'kills_theirs')), 'invalid slot or counts')
    direction = rec['dir_of'][str(rec['learner_slot'])]
    require(direction in (-1, 1) and rec['room_seq'][-1] in fsm.ARENA_ROOMS, 'invalid direction or final room')
    for j, (ep, step, room, obs, action, reward, nxt, done, slot, opponent) in enumerate(trs):
        require(ep == episode and step == j and type(done) is bool and done == (j == len(trs)-1)
                and slot == rec['learner_slot'] and opponent == opp.opp_id, 'episode boundary mismatch')
        require(np.shape(obs) == np.shape(nxt) == (cfg['obs_dim'],) and room in fsm.ARENA_ROOMS
                and isinstance(action, (int, np.integer)) and 0 <= action < cfg['actions']
                and np.isfinite(obs).all() and np.isfinite(nxt).all() and np.isfinite(reward), 'invalid transition')
        require(not j or np.array_equal(obs, trs[j-1][6]), 'observation discontinuity')
    require(out and attempt, 'missing position attempt')
    check_positions(out, attempt, cfg, row, trs)
    require(abs(sum(t[5] for t in trs) - rec['return_total']) < 1e-6, 'episode return mismatch')
    return row, trs


def group_ids(cfg, n):
    """Games of the round after n matches. Rounds never cross an alarm, snapshot or target boundary."""
    ids = cfg['instances']
    size = min(len(ids), 100 - n % 100, train.SNAPSHOT_EVERY - n % train.SNAPSHOT_EVERY, cfg['matches_target'] - n)
    require(size > 0, 'training target reached')
    offset = n % len(ids)
    return (ids[offset:] + ids[:offset])[:size]


class Paired(EvalMixin, train.Trainer):
    def __init__(self, out, option, start, workers, width=2, geometry_obs=False, **kwargs):
        self.settings = baseline_runs.settings(option, start, width)
        geometry_obs = bool(geometry_obs)
        if geometry_obs and not self.settings.get('sword_obs'):
            raise train.ConfigError('geometry_obs requires sword_obs')
        self.geometry_obs = geometry_obs
        self.workers = workers
        super().__init__(out, seed=start, env=workers, v11=True, config_factory=self._config, **kwargs)
        require(len(self.matches) == self.valid_n == self.global_match == len(self.state['transitions'])
                and self.pool.total_matches == self.valid_n <= self.cfg['matches_target'], 'incomplete history')
        n = 0
        while n < self.valid_n:
            ids = group_ids(self.cfg, n)
            require(n + len(ids) <= self.valid_n, 'incomplete round')
            for iid in ids:
                row, item = self.matches[n], self.state['transitions'][n]
                n += 1
                require(row['config_hash'] == self.cfg['config_hash'] and row['episode_id'] == item['global_match'] == n
                        and row['game_instance'] == iid, 'wrong resumed match')
        self._publish_pending()

    def _publish_pending(self):
        # A crash can land between the state replacement and either file rename.
        for row in self.matches + self.eval_rows:
            if not game_actor.clips.save_reason(row):
                continue
            game = Path(self.out) / f"game-{row['game_instance']}"
            stem = f"{row['episode_id']:06d}"
            dest = game / ('eval_clips' if row.get('eval_type') else 'clips')
            if not all((dest/f'{stem}.{ext}').is_file() for ext in ('mp4', 'json')):
                game_actor.publish(self.out, row)

    def _commit(self):
        super()._commit()
        self._publish_pending()

    def _config(self, *args):
        cfg = train.build_config(*args)
        cfg.pop('config_hash')
        cfg.update(self.settings, kind='paired_training', updates='one per transition after episode when replay ready')
        if cfg['matches_target'] % 2:
            raise train.ConfigError('paired training needs an even target')
        if cfg.get('sword_obs'):
            cfg['sword_obs'] = True
            cfg['obs_dim'] = sword_obs.DIM
            cfg['code_sha256']['../tools/sword_obs.py'] = metrics.file_sha256(Path(__file__).with_name('sword_obs.py'))
            if self.geometry_obs:
                cfg['geometry_obs'] = True
                cfg['obs_dim'] = sword_obs.DIM_GEOMETRY
                cfg['code_sha256']['../league/geometry.py'] = metrics.file_sha256(Path(__file__).parent.parent / 'league' / 'geometry.py')
            cfg['initial_learner_sha256'] = agent.learner_hash(train.make_learner(cfg))
        for file in ('baseline_runs', 'game_actor', 'paired_train', 'paired_eval', 'clip_recorder',
                     'v11_watch', 'combat', 'death_detector', 'p1_impact_probe', 'identity', 's0_measure'):
            cfg['code_sha256'][f'../tools/{file}.py'] = metrics.file_sha256(Path(__file__).with_name(file+'.py'))
        cfg['config_hash'] = metrics.canonical_hash(cfg)
        return cfg

    def _pending_episodes(self):
        return self._pending_transition or []

    def _collect(self):
        policy_hash = agent.learner_hash(self.learner)
        jobs = []
        for i, iid in enumerate(group_ids(self.cfg, self.valid_n)):
            episode = self.global_match + i + 1
            eps = metrics.epsilon_for(self.valid_n + i)
            opp = self.pool.sample_opponent(rng=self.rng)
            rng_seed = self.rng.getrandbits(63)
            cfg = actor_config(self.cfg)
            fut = self.workers[iid].submit(game_actor.play, cfg, iid, episode, self.learner, opp,
                                           self._opp_policy(opp), eps, rng_seed, self.out, True)
            jobs.append((iid, episode, opp, eps, rng_seed, cfg['_position_attempt'], fut))
        done, _ = wait([j[-1] for j in jobs], return_when=FIRST_EXCEPTION)
        for f in done:
            f.result()
        require(agent.learner_hash(self.learner) == policy_hash, 'actor changed parent model')
        batch = []
        for iid, episode, opp, eps, rng_seed, attempt, fut in jobs:
            row, trs = validate(self.cfg, iid, episode, opp, fut.result(), out=self.out, attempt=attempt)
            row.update(global_match=episode, eps=eps, actor_seed=rng_seed, policy_sha256=policy_hash,
                       opp_sha256=self._opp_sha(opp),
                       reportable=not self.state['mutual_pacifism_active'])
            batch.append((row, trs))
        return batch

    def _learn(self, row, trs):
        row.update(train_steps_start=self.learner.train_steps, replay_ready=len(self.replay) >= train.BATCH)
        for tr in trs:
            self.replay.push(*tr)
        updates = len(trs) if len(self.replay) >= train.BATCH else 0
        losses = []
        for _ in range(updates):
            step = self.learner.train_step(self.replay, batch_size=train.BATCH, rng=self.np_rng)
            require(all(np.isfinite(v) for v in step.values()), 'non-finite update')
            losses.append(step['loss'])
        for group in (self.learner.params, self.learner.target_params, self.learner._m, self.learner._v):
            require(all(np.isfinite(x).all() for layer in group for x in layer), 'non-finite learner')
        row.update(agent.match_diagnostics(self.learner, trs))
        row.update(train_steps_end=self.learner.train_steps, train_delta=updates, train_skips=0,
                   train_opportunities=updates, mean_loss=float(np.mean(losses)) if losses else None,
                   finished_at=metrics.now_iso())
        json.dumps(row, allow_nan=False)
        self.pool.record_match(row['opp_id'], row['outcome'])
        self.valid_n += 1
        self.global_match += 1
        self.matches.append(row)
        metrics.append_fsync(self.matches_path, row)
        self._log(f"match gm={self.global_match} iid={row['game_instance']} outcome={row['outcome']} delta={updates}")
        self._fault('after_episode')

    def _match_once(self):
        batch = self._collect()
        self._pending_transition = [(r['episode_id'], trs) for r, trs in batch]
        for row, trs in batch:
            self._learn(row, trs)
        self._fault('jsonl_fsync')
        if self.valid_n % 100 == 0:
            self._update_alarms()
        self._commit()
