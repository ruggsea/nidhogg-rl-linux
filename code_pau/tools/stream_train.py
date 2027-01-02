"""Train without rounds: every session starts its next match at once with the newest network.

Differences from paired_train.Paired:
- a finished match is learned from when it arrives; its session continues with a fresh copy of the learner;
- option `selfplay`: every COPY_EVERY matches a frozen copy joins the opponents, half of the matches are against
  copies, and in those matches the copy's side is learned from as well (`other_side`);
- option `fixed`: only the scripted bot and the S2 model, for comparison; `forward...`: the same with other rewards;
- progress is measured by separate test matches without random moves, equal for both options;
- a match with an unreadable fighter, or one the game ran too slowly for, is dropped and counted, not fatal;
- a session that fails four times in a row, is stuck for 15 minutes, or whose window is gone, leaves the run; the others go on.
"""
import copy
import json
import time
from concurrent.futures import FIRST_COMPLETED, wait
from pathlib import Path

import numpy as np

from league import agent, fsm, league, metrics, slots, train
from tools import baseline_runs, game_actor, sword_obs
from tools.paired_eval import _seed_for, actor_config, check_positions
from tools.paired_train import Paired, require, validate

COPY_EVERY, COPY_SHARE = 100, 0.5
SELFPLAY_OPTS = ('selfplay', 'selfplay-forward', 'selfplay-recent-forward', 'selfplay-recent-progress', 'selfplay-recent-progress-anc25', 'selfplay-recent-progress-hold4', 'selfplay-recent-apex', 'selfplay-recent-decay', 'selfplay-forward-sword', 'selfplay-best-long-sword', 'selfplay-best-long-sword-rdeath')
TEST_EVERY, TEST_PER_OPPONENT = 250, 20
COMMIT_EVERY = 5
MIN_HZ = 13.5
# The game draws 60 pictures per second at full speed, but the count misses a few. In 69 matches fighters ran at full speed
# (about 0.07 rooms per second) from a count of 53 on, 5% slower at 50-53, and 17% slower in the one match under 45.
MIN_FRAMES = 50
MAX_DROP_SHARE = 0.25  # keeps MIN_HZ=13.5 strict while absorbing shared-host rebind-scan drop bursts
STUCK_S = 15 * 60  # a match with a normal restart takes under 4 minutes
STUCK = 'stuck session'
UNREADABLE = 'position unavailable for 90 consecutive reads'
# Room 20 (rMatchStats) with no playable history is an unreadable end screen too: the game reached
# its end screen without leaving an arena room, so the match cannot be scored. Drop it, per the rule that
# BAD_END-style failures retire the match instead of killing the run.
BAD_END = ('end room without match stats', 'unexpected end sequence', 'unexpected room 20 without playable history')  # the game's end screen could not be read
CLOSED = ('game disappeared or was replaced', 'ambiguous game or display mismatch', 'missing native game window')
TEST_EPISODES = 900_000  # added to the episode id of a test match
OTHER_SIDE = 10_000_000  # added to the episode id, so stacks and n-step sums never mix the two sides


def slow_picture(rec):
    """Why the game ran too slowly in this match, or None. Matches under 10 s may end before the first measurement."""
    if 'frames_per_s' not in rec:
        return None
    if not rec['frames_per_s']:
        return 'frame rate not measured' if rec['duration_s'] > 10 else None
    middle = float(np.median(rec['frames_per_s']))
    return f'slow game: {middle:.0f} pictures per second' if middle < MIN_FRAMES else None


def steps_per_s(rec):
    """Speed of the fight itself. duration_s of a won or lost match also counts the end screens."""
    end = next((e['elapsed_s'] for e in rec.get('room_events', ()) if e['room'] in (26, 32)), rec['duration_s'])
    return rec['steps'] / end if end > 5 else None


class FastReplay(agent.ReplayBuffer):
    """Same sampling as ReplayBuffer (tested bit for bit) without a Python loop per moment."""

    def _stacks(self, idx):
        full = self._size == self.capacity
        back = (idx - self._ptr) % self.capacity if full else idx
        ep, step = self.episode_id[idx], self.step_idx[idx]
        frames = np.empty((len(idx), self.k), dtype=np.int64)
        frames[:, -1] = last = idx
        ok = np.ones(len(idx), dtype=bool)
        for off in range(1, self.k):
            j = (idx - off) % self.capacity
            ok = ok & (off <= back) & (self.episode_id[j] == ep) & (self.step_idx[j] == step - off)
            last = np.where(ok, j, last)
            frames[:, self.k - 1 - off] = last
        now = self.obs[frames]
        after = np.concatenate([now[:, 1:], self.next_obs[idx][:, None]], axis=1)
        return now.reshape(len(idx), -1), after.reshape(len(idx), -1)

    def sample(self, batch_size, rng=None, stratify=False, n_step=1, gamma=agent.DEFAULT_GAMMA):
        if stratify or n_step <= 1 or not isinstance(rng, np.random.Generator) or not self._size:
            return super().sample(batch_size, rng=rng, stratify=stratify, n_step=n_step, gamma=gamma)
        idx = rng.integers(0, self._size, size=int(batch_size))
        full = self._size == self.capacity
        ahead = (self._ptr - 1 - idx) % self.capacity if full else self._size - 1 - idx
        ep, step = self.episode_id[idx], self.step_idx[idx]
        total, factor = np.zeros(len(idx)), np.ones(len(idx))
        ended, alive, last = np.zeros(len(idx), dtype=bool), np.ones(len(idx), dtype=bool), idx
        for h in range(int(n_step)):
            j = (idx + h) % self.capacity
            alive = alive & (h <= ahead) & (self.episode_id[j] == ep) & (self.step_idx[j] == step + h)
            if not alive.any():
                break
            total = np.where(alive, total + factor * self.reward[j].astype(np.float64), total)
            factor = np.where(alive, factor * float(gamma), factor)
            last = np.where(alive, j, last)
            over = alive & (self.done[j] > .5)
            ended |= over
            alive = alive & ~over
        return (self._stacks(idx)[0].astype(np.float32), self.action[idx], total.astype(np.float32),
                self._stacks(last)[1].astype(np.float32), ended.astype(np.float32),
                np.where(ended, 0., factor).astype(np.float32))


def sample_recent(pool, rng, recent_k=5, recent_share=0.80):
    """Draw from non-anchor copies only: recent_share from the newest recent_k, rest from older copies."""
    copies = pool.active_non_anchors()
    require(bool(copies), 'recent sampling requires at least one saved copy')
    newest, older = copies[-recent_k:], copies[:-recent_k]
    if not older or rng.random() < recent_share:
        return newest[rng.randrange(len(newest))]
    return older[rng.randrange(len(older))]


def sample_mixed(pool, rng, recent_k=5, recent_share=0.80, train_anchor_share=0.0):
    """Draw train_anchor_share uniformly from active anchors, else sample_recent from non-anchor copies."""
    require(0. <= train_anchor_share <= 1., 'invalid train_anchor_share')
    if train_anchor_share > 0 and rng.random() < train_anchor_share:
        anchors = pool.active_anchors()
        require(bool(anchors), 'anchor sampling requires at least one active anchor')
        return anchors[rng.randrange(len(anchors))]
    return sample_recent(pool, rng, recent_k, recent_share)


def forward_weight(cfg, valid_n):
    """Forward-reward weight for match valid_n (decays linearly from r_forward to 0 over decay_matches when set)."""
    r_fwd = float(cfg['r_forward'])
    decay = cfg.get('decay_matches')
    return r_fwd * max(0., 1. - valid_n / decay) if decay else r_fwd

def win_speed(trs, outcome, steps_per_match, bonus):
    """A win pays `bonus` more the sooner it comes: the last reward of a won match gets bonus * (1 - steps / steps_per_match)."""
    if not bonus or outcome != 'win' or not trs:
        return trs
    extra = bonus * max(0., 1. - len(trs) / steps_per_match)
    return trs[:-1] + [(*trs[-1][:5], trs[-1][5] + extra, *trs[-1][6:])]


def gate_score(outcomes):
    """Score of the learner in check matches against the best copy: win 1, timeout 0, loss 0."""
    return sum({'win': 1.}.get(o, 0.) for o in outcomes) / len(outcomes)


def sample_gated(pool, rng, best_id, best_share, older_share):
    """best_share of matches against the best copy, older_share against any other saved copy, the rest against the anchors."""
    r = rng.random()
    if r < best_share:
        return pool.members[best_id]
    others = [m for m in pool.active_non_anchors() if m.opp_id != best_id]
    if r < best_share + older_share and others:
        return others[rng.randrange(len(others))]
    anchors = pool.active_anchors()
    return anchors[rng.randrange(len(anchors))]


def is_copy(opp_id):
    return opp_id.startswith(('copy_', 'best_'))


def _load_continuation(self_obj):
    """Seed learner (weights, target, Adam moments, train_steps) and copy pool from a pinned checkpoint."""
    cont = self_obj.cfg['continue_from']
    ckpt, pool_path = cont['ckpt_path'], cont['pool_path']
    require(metrics.file_sha256(ckpt) == cont['ckpt_sha256'], 'continue_from checkpoint hash mismatch')
    require(metrics.file_sha256(pool_path) == cont['pool_sha256'], 'continue_from pool hash mismatch')
    loaded = agent.DoubleDQN.load(ckpt)
    want = self_obj.learner
    if self_obj.cfg.get('sword_obs'):
        geometry = bool(self_obj.cfg.get('geometry_obs'))
        want_dim = sword_obs.DIM_GEOMETRY if geometry else sword_obs.DIM
        require(loaded.obs_dim == agent.OBS_DIM and want.obs_dim == want_dim, 'continue_from learner shape mismatch')
        loaded = sword_obs.load(ckpt, sword=True, geometry=geometry)
    require((loaded.obs_dim, loaded.k, loaded.n_actions, loaded.hidden, loaded.gamma, loaded.lr,
             loaded.target_sync_every, loaded.grad_clip, loaded.n_step) ==
            (want.obs_dim, want.k, want.n_actions, want.hidden, want.gamma, want.lr,
             want.target_sync_every, want.grad_clip, want.n_step), 'continue_from learner shape mismatch')
    for group in (loaded.params, loaded.target_params, loaded._m, loaded._v):
        require(all(np.isfinite(x).all() for layer in group for x in layer), 'non-finite continue_from learner')
    saved = league.LeaguePool.load(pool_path)
    copies = [saved.members[oid] for oid in saved._order if not saved.members[oid].is_anchor]
    require(bool(copies), 'continue_from pool has no saved copies')
    self_obj.learner = loaded
    for m in copies:
        self_obj.pool.add_member(league.Opponent(opp_id=m.opp_id, kind=m.kind, path=m.path,
                                                 is_anchor=False, active=m.active, created_match=m.created_match))


def forward(trs, r_forward):
    """Add r_forward for each room of progress, paid only while the fighter owns the GO arrow.

    Progress is the room plus the place in it, seen from the fighter's own direction (obs 6 and 2).
    While the fighter cannot be seen, its last place counts. The sum over a match is
    r_forward times the net progress, so walking back and forth pays nothing. The gate on obs[7] (the
    arrow-rel flag, +1 when this fighter owns the GO arrow) means running past a crouching opponent to the
    camera tether pays nothing: the learner is only paid for real arrow-owned progress.
    """
    if not r_forward or not trs:
        return trs
    places = []
    for t in trs:
        obs = t[3]
        missing = obs[9] < 0 or (obs[2] == .5 and obs[3] == np.float32(192. / fsm.Y_MAX) and obs[0] == 0)
        places.append(places[-1] if missing and places else 3 * float(obs[6]) + float(obs[2]))
    places.append(places[-1])  # a finished match has no next place
    return [(*t[:5], t[5] + (r_forward * (after - before) if float(t[3][7]) > .5 and float(t[6][7]) > .5 else 0.), *t[6:])
            for t, before, after in zip(trs, places, places[1:])]


class Held:
    """A network that chooses a move every `hold` steps and keeps it in between. It sees the frames of its last choices."""

    def __init__(self, net, hold):
        self.net, self.hold, self.k, self.obs_dim = net, hold, net.k, net.obs_dim
        self.step, self.frames, self.move = 0, [], None

    def act(self, stacked_obs, eps=0.0, rng=None):
        now, before = stacked_obs[-self.obs_dim:], stacked_obs[-2*self.obs_dim:-self.obs_dim]
        if np.array_equal(now, before):  # only the first step of a match has no earlier frame: the clock is in it
            self.step, self.frames = 0, []
        if self.step % self.hold == 0:
            self.frames = (self.frames + [np.array(now)])[-self.k:]
            self.move = self.net.act(agent.stack_obs(self.frames, k=self.k, obs_dim=self.obs_dim), eps=eps, rng=rng)
        self.step += 1
        return self.move


def choices(trs, hold):
    """One transition per choice: the move, the reward summed until the next choice, and what was seen then."""
    if hold == 1:
        return trs
    out = []
    for i in range(0, len(trs), hold):
        part = trs[i:i + hold]
        require(all(t[4] == part[0][4] for t in part), 'the move changed while it was held')
        out.append((part[0][0], i // hold, *part[0][2:5], sum(t[5] for t in part), *part[-1][6:]))
    return out


def side(cfg, row, records, slot, policy, episode):
    """Transitions of fighter `slot`, rebuilt from the position log of a match.

    For the learner's own slot this gives exactly the logged observations and rewards (tested on real logs).
    `policy` must be the network that played this fighter without random moves."""
    direction = row['dir_of'][str(slot)]
    outcome = row['outcome']
    if slot != row['learner_slot']:
        outcome = {'win': 'loss', 'loss': 'win'}.get(outcome, outcome)
    frames, rooms, rewards = [], [], []
    sword = bool(cfg.get('sword_obs'))
    # A slot's fighter type is fixed for the whole match, but which slot gets which type is
    # chosen by the game at spawn time (the reset only proves the pair {155, 244}), so the
    # recorded type of each slot wins. A slot whose current record is unreadable never leaves
    # the table as a different fighter: the last recorded type is used instead.
    known_types = {}
    awaiting, prev, phi = {}, None, None
    for step, r in enumerate(records):
        done = step == row['steps']
        if r.get('event') == 'terminal':
            final = phi if outcome == 'timeout' else 0.
            rewards.append(cfg['gamma'] * final - phi + cfg['terminal'][outcome])
            frames.append(np.zeros(cfg['obs_dim'], dtype=np.float32))
            break
        players = r['players']
        if prev:
            for p, before in zip(players, prev['players']):
                pin, old = p['raw'], before['used']
                gone = pin and pin.get('dw1') == 0 and pin['id'] == old['id'] and pin['type'] == old['type']
                if r['room'] != prev['room'] or gone:
                    awaiting[p['slot']] = old
        for p in players:
            if p['valid']:
                awaiting.pop(p['slot'], None)
        for p in players:
            if p.get('used') and p['used'].get('type'):
                known_types[p['slot']] = p['used']['type']
        seen = {p['slot']: p['used'] for p in players if p['slot'] not in awaiting}
        me_rec, them_rec = seen.get(slot), seen.get(3 - slot)
        obs = slots.canonical_obs(slot, direction, me_rec, them_rec, r['room'], r['go'], r['obs'][8], 1.)
        if sword:
            # Rebuild the 25-D frame from the logged records, exactly as pair_frames does.
            rows = [r for r in (me_rec, them_rec) if r]
            rows += [r['body'] for r in rows if r.get('body')]
            me, them = (me_rec.get('type') if me_rec else None) or known_types.get(slot), \
                       (them_rec.get('type') if them_rec else None) or known_types.get(3 - slot)
            if me is None or them is None:
                raise ValueError('no recorded fighter type for slot %d or %d' % (slot, 3 - slot))
            geometry = bool(cfg.get('geometry_obs'))
            obs = sword_obs.extend(obs, rows, me, them, direction, room_id=r['room'] if geometry else None)
        now = league.potential_cont(r['room'], float(obs[2]), direction, done=done and step > 0, outcome=outcome)
        if prev and not players[slot - 1]['valid']:
            now = phi
        if prev:
            dead = {p['slot'] for p in players if p['death']}
            reward = cfg['gamma'] * now - phi + cfg['r_kill'] * (3 - slot in dead) + cfg['r_death'] * (slot in dead)
            rewards.append(reward + (cfg['terminal'].get(outcome, 0.) if done else 0.))
        phi, prev = now, r
        frames.append(obs)
        rooms.append(r['room'])
    n = len(rewards)
    require(n == row['steps'] == len(frames) - 1 <= len(rooms), 'incomplete position log')
    k = policy.k
    hold = cfg.get('hold', 1)
    stacks = np.stack([np.concatenate([frames[max(0, i - (k - 1 - j) * hold)] for j in range(k)]) for i in range(0, n, hold)])
    actions = np.repeat(policy.q_values(stacks).argmax(axis=1), hold)[:n]
    return [(episode, i, rooms[i], frames[i], int(actions[i]), rewards[i], frames[i + 1], i == n - 1, slot, 'learner')
            for i in range(n)]


class Stream(Paired):
    def __init__(self, out, option, start, workers, width, geometry_obs=False, **kwargs):
        self.settings = baseline_runs.settings(option, start, width)
        geometry_obs = bool(geometry_obs)
        if geometry_obs and not self.settings.get('sword_obs'):
            raise train.ConfigError('geometry_obs requires sword_obs')
        self.geometry_obs = geometry_obs
        self.workers = workers
        train.Trainer.__init__(self, out, seed=start, env=workers, v11=True, config_factory=self._config, **kwargs)
        require(len(self.matches) == self.valid_n == self.global_match == len(self.state['transitions'])
                and self.pool.total_matches == self.valid_n <= self.cfg['matches_target'], 'incomplete history')
        require([r['global_match'] for r in self.matches] == list(range(1, self.valid_n + 1))
                and all(r['config_hash'] == self.cfg['config_hash'] for r in self.matches), 'wrong resumed match')
        self.pool.anchor_share = 1 - COPY_SHARE
        self.replay.__class__ = FastReplay
        self.state.setdefault('next_episode', 1)
        self.jobs, self.tests, self.failed_in_a_row = {}, [], {}
        # The list of dropped matches is never rolled back: count them all, and never use one of their numbers again.
        path = Path(self.out) / 'dropped.jsonl'
        earlier = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        self.dropped = len(earlier)
        self.state['next_episode'] = max([self.state['next_episode']] + [
            d['episode_id'] - TEST_EPISODES * d['test'] + 1 for d in earlier])
        self.sessions = [i for i in self.cfg['instances'] if i in workers]
        self._check_sessions()
        self.pending = []
        self._publish_pending()
        if not self.valid_n:
            if self.cfg.get('continue_from'):
                _load_continuation(self)
            init_path = str(Path(self.out) / 'checkpoints' / 'test_m0.npz')
            self.learner.save(init_path)
            if self.cfg.get('recent_k') and not self.cfg.get('continue_from'):
                copy0 = str(Path(self.out) / 'checkpoints' / 'copy_m0.npz')
                self.learner.save(copy0)
                self.pool.add_member(league.Opponent(opp_id='copy_m0', kind='snapshot', path=copy0, is_anchor=False, created_match=0))
        self._queue_tests()

    def _config(self, *args):
        cfg = super()._config(*args)
        cfg.pop('config_hash')
        is_sp = cfg['option'] in SELFPLAY_OPTS
        cfg.update(kind='stream_training', anchor_share=1 - COPY_SHARE, snapshot_every=COPY_EVERY,
                   stream=dict(copy_every=COPY_EVERY if is_sp else None,
                               test_every=TEST_EVERY, test_per_opponent=TEST_PER_OPPONENT, commit_every=COMMIT_EVERY,
                               min_hz=MIN_HZ, min_frames=MIN_FRAMES, both_sides=is_sp),
                   updates='one per own transition after the match when replay ready')
        cfg['code_sha256']['../tools/stream_train.py'] = metrics.file_sha256(Path(__file__))
        cfg['initial_learner_sha256'] = agent.learner_hash(train.make_learner(cfg))  # n_step may differ per option
        cfg['config_hash'] = metrics.canonical_hash(cfg)
        return cfg

    def _apply_consequences(self, status, window_id):
        """Mirror the league trainer's alarm consequences: promotion freeze, mutual pacifism, regression, pool collapse."""
        s = self.state
        s['freeze_promotion'] = self.cfg.get('timeout_freezes_promotion', True) and bool(status['timeouts']['active'])
        if status['mutual_pacifism']['active']:
            if not s['mutual_pacifism_active']:
                s['pre_pacifism_anchor_share'] = float(self.pool.anchor_share); self.pool.anchor_share = 1.0
                s['mutual_pacifism_active'] = True
            if window_id not in s['unreportable_windows']: s['unreportable_windows'].append(int(window_id))
        elif s['mutual_pacifism_active']:
            s['mutual_pacifism_active'] = False
            self.pool.anchor_share = 0.50 if s['pool_collapse_active'] else float(s['pre_pacifism_anchor_share'])
        s['regression_active'] = bool(status['kills_or_rooms_collapse']['active'])
        if s['regression_active'] and window_id not in s['regression_windows']: s['regression_windows'].append(int(window_id))
        pc = bool(status['pool_collapse']['active'])
        if pc and not s['pool_collapse_active']:
            s['pool_collapse_active'] = True; self.pool.anchor_share = 0.50; s['baseline_seq'] += 1
            s['baseline_segments'].append({'baseline_seq': int(s['baseline_seq']), 'window_id': int(window_id), 'valid_n': int(self.valid_n), 'started_at': metrics.now_iso(), 'status': 'pending', 'policy': 'scripted_learner_v1', 'n_baseline': 50})
            s['rebaseline_pending'] = True
        elif not pc: s['pool_collapse_active'] = False
        if s['mutual_pacifism_active']: self.pool.anchor_share = 1.0
        elif s['pool_collapse_active']: self.pool.anchor_share = max(self.pool.anchor_share, 0.50)
        s['pool_anchor_share'] = float(self.pool.anchor_share)

    def _pending_episodes(self):
        return self.pending

    # What to play next -------------------------------------------------------------------------------
    def _queue_tests(self):
        """Test matches still missing for every test point reached, also after a restart."""
        self.tests = []
        have = {}
        for r in self.eval_rows:
            key = (r['test_point'], r['opp_id'], r['learner_slot'])
            have[key] = have.get(key, 0) + 1
        for point in range(0, self.valid_n + 1, TEST_EVERY):
            for opp in self.pool.active_anchors():
                for slot in (1, 2):
                    missing = TEST_PER_OPPONENT // 2 - have.get((point, opp.opp_id, slot), 0)
                    running = sum(j.get('test') == (point, opp.opp_id, slot) for j in self.jobs.values())
                    self.tests += [(point, opp.opp_id, slot)] * max(0, missing - running)
        gate = self.cfg.get('gate')
        if gate:
            done, opps = self.state.setdefault('gate_done', {}), self.state.setdefault('gate_opp', {})
            for point in range(gate['every'], self.valid_n + 1, gate['every']):
                if str(point) in done:
                    continue
                opp = opps.setdefault(str(point), 'copy_m0')  # gate rows are locked to the fixed copy_m0 baseline
                for slot in (1, 2):
                    have = sum(r['test_point'] == point and r.get('eval_type') == 'gate' and r['opp_id'] == opp
                               and r['learner_slot'] == slot for r in self.eval_rows)
                    running = sum(j.get('test') == (point, opp, slot, 'gate') for j in self.jobs.values())
                    self.tests += [(point, opp, slot, 'gate')] * max(0, gate['n'] // 2 - have - running)

    def _submit(self, iid):
        training = sum(not j.get('test') for j in self.jobs.values())
        job = dict(iid=iid, episode=self.state['next_episode'])
        if self.tests:
            job['test'] = self.tests.pop(0)
            point, opp_id, slot = job['test'][:3]
            learner = agent.DoubleDQN.load(str(Path(self.out) / 'checkpoints' / f'test_m{point}.npz'))
            job.update(opp=self.pool.members[opp_id], eps=0., rng_seed=_seed_for(slot))
            job['episode'] += TEST_EPISODES
        elif self.valid_n + training < self.cfg['matches_target']:
            # The executor pickles its arguments later, while this process keeps learning: hand over a copy.
            learner = copy.deepcopy(self.learner)
            if self.cfg.get('gate'):
                gate = self.cfg['gate']
                opp = sample_gated(self.pool, self.rng, self.state.setdefault('best', 'copy_m0'), gate['best_share'], gate['older_share'])
            elif self.cfg.get('train_anchor_share'):
                opp = sample_mixed(self.pool, self.rng, self.cfg['recent_k'], self.cfg['recent_share'],
                                   self.cfg['train_anchor_share'])
            elif self.cfg.get('recent_k'):
                opp = sample_recent(self.pool, self.rng, self.cfg['recent_k'], self.cfg['recent_share'])
            else:
                opp = self.pool.sample_opponent(rng=self.rng)
            eps_list = self.cfg.get('session_eps')
            if eps_list is not None:
                require(len(eps_list) == len(self.cfg['instances']), 'session_eps length mismatch')
                eps = eps_list[self.cfg['instances'].index(iid)]
            else:
                eps = metrics.epsilon_for(self.cfg.get('match_offset', 0) + self.valid_n)
            job.update(opp=opp, eps=eps, rng_seed=self.rng.getrandbits(63))
        else:
            return
        self.state['next_episode'] += 1
        job.update(policy_sha256=agent.learner_hash(learner), policy_match=self.valid_n)
        if 'test' in job:
            require({r['policy_sha256'] for r in self.eval_rows if r['test_point'] == point} <= {job['policy_sha256']},
                    'the saved network of a test point changed')
        rival = self._opp_policy(job['opp'])
        if self.cfg['hold'] > 1:
            learner = Held(learner, self.cfg['hold'])
            if is_copy(job['opp'].opp_id):
                rival = Held(rival, self.cfg['hold'])
        cfg = actor_config(self.cfg)
        job['attempt'] = cfg['_position_attempt']
        future = self.workers[iid].submit(game_actor.play, cfg, iid, job['episode'], learner, job['opp'],
                                          rival, job['eps'], job['rng_seed'], self.out, 'test' not in job)
        self.jobs[future] = dict(job, since=time.monotonic())

    def _check_sessions(self):
        require(2 * len(self.sessions) >= len(self.cfg['instances']), 'more than half of the sessions are gone')

    def _retire(self, iid, reason):
        self.sessions.remove(iid)
        self._log(f'session {iid} leaves the run: {reason}')
        print(metrics.now_iso(), 'SESSION_LEFT', iid, reason, flush=True)
        self._check_sessions()

    # What to do with a finished match ------------------------------------------------------------------
    def _drop(self, job, reason):
        iid = job['iid']
        self.dropped += 1
        self.failed_in_a_row[iid] = self.failed_in_a_row.get(iid, 0) + 1
        metrics.append_fsync(str(Path(self.out) / 'dropped.jsonl'), dict(
            ts=metrics.now_iso(), game_instance=iid, episode_id=job['episode'], opp_id=job['opp'].opp_id, reason=reason,
            test=bool(job.get('test')), test_point=job['test'][0] if job.get('test') else None, valid_n=self.valid_n,
            policy_sha256=job['policy_sha256']))
        if job.get('test'):
            self.tests.insert(0, job['test'])
        if reason in (STUCK, *CLOSED) or self.failed_in_a_row[iid] >= 4:
            self._retire(iid, reason)
        require(self.dropped <= 20 + MAX_DROP_SHARE * (self.valid_n + len(self.eval_rows) + self.dropped), 'more than a quarter of the matches could not be used')

    def _finish(self, future):
        job = self.jobs.pop(future)
        try:
            rec, trs = future.result()
        except RuntimeError as exc:
            if UNREADABLE in str(exc):
                return self._drop(job, 'unreadable fighter')
            if str(exc).startswith(BAD_END):
                return self._drop(job, 'unreadable end screen')
            if str(exc) in CLOSED:
                return self._drop(job, str(exc))
            raise
        if rec['outcome'] == 'aborted':
            return self._drop(job, 'aborted')
        if reason := slow_picture(rec):
            return self._drop(job, reason)
        if (hz := steps_per_s(rec)) is not None and hz < MIN_HZ:
            return self._drop(job, f'slow game: {hz:.1f} steps per second')
        self.failed_in_a_row[job['iid']] = 0
        if job.get('test'):
            return self._record_test(job, rec, trs)
        row, trs = validate(self.cfg, job['iid'], job['episode'], job['opp'], (rec, trs), out=self.out, attempt=job['attempt'])
        row.update(global_match=self.global_match + 1, eps=job['eps'], actor_seed=job['rng_seed'],
                   policy_sha256=job['policy_sha256'], policy_match=job['policy_match'], opp_sha256=self._opp_sha(job['opp']),
                   reportable=not self.state['mutual_pacifism_active'])
        extra = []
        if is_copy(job['opp'].opp_id):
            with (Path(self.out) / row['position_log']).open() as src:
                extra = side(self.cfg, row, [json.loads(line) for line in src], 3 - row['learner_slot'],
                             self._opp_policy(job['opp']), job['episode'] + OTHER_SIDE)
        self._learn_match(row, trs, extra)

    def _record_test(self, job, rec, trs):
        row = baseline_runs.match_row(self.cfg, job['iid'], rec)
        require(trs == [] and rec['config_hash'] == self.cfg['config_hash'] and rec['episode_id'] == job['episode']
                and rec['opp_id'] == job['opp'].opp_id and rec['learner_slot'] == job['test'][2], 'invalid test match')
        check_positions(self.out, job['attempt'], self.cfg, row)
        row.update(eval_type='gate' if len(job['test']) == 4 else 'test', test_point=job['test'][0], actor_seed=job['rng_seed'], eps=0., train=False, replay=False,
                   policy_sha256=job['policy_sha256'], finished_at=metrics.now_iso())
        self._eval_log(row)
        if len(job['test']) == 4:
            self._gate_check(job['test'][0])

    def _gate_check(self, point):
        """After all check matches of a test point: the learner of that point becomes the best copy if it scored above the threshold."""
        gate, opp = self.cfg['gate'], self.state['gate_opp'][str(point)]
        rows = [r for r in self.eval_rows if r['test_point'] == point and r.get('eval_type') == 'gate' and r['opp_id'] == opp]
        if len(rows) < gate['n'] or str(point) in self.state['gate_done']:
            return
        score = gate_score([r['outcome'] for r in rows])
        frozen = bool(self.state.get('freeze_promotion'))
        promoted = score > gate['threshold'] and not frozen
        if promoted:
            oid = f'best_m{point}'
            path = str(Path(self.out) / 'checkpoints' / f'test_m{point}.npz')
            self.pool.add_member(league.Opponent(opp_id=oid, kind='snapshot', path=path, is_anchor=False, created_match=point))
            self.state['best'] = oid
        entry = dict(point=point, against=opp, n=len(rows), score=score, promoted=promoted, best=self.state['best'],
                     frozen=frozen,
                     outcomes={o: sum(r['outcome'] == o for r in rows) for o in ('win', 'loss', 'timeout')}, ts=metrics.now_iso())
        self.state['gate_done'][str(point)] = entry
        metrics.append_fsync(str(Path(self.out) / 'gates.jsonl'), entry)
        self._log(f"gate point={point} against={opp} score={score:.3f} promoted={promoted} best={self.state['best']}")

    def _learn_match(self, row, trs, extra):
        steps = len(trs)
        r_fwd = forward_weight(self.cfg, self.valid_n)
        bonus, per_match = self.cfg.get('win_speed_bonus', 0.), self.cfg['T_max'] * self.cfg['step_hz']
        other = {'win': 'loss', 'loss': 'win'}.get(row['outcome'], row['outcome'])
        trs = win_speed(trs, row['outcome'], per_match, bonus)
        extra = win_speed(extra, other, per_match, bonus)
        trs, extra = (choices(forward(x, r_fwd), self.cfg['hold']) for x in (trs, extra))
        if self.cfg.get('decay_matches'):
            row['r_forward_used'] = r_fwd
        row.update(return_trained=float(sum(t[5] for t in trs)), train_steps_start=self.learner.train_steps, replay_ready=len(self.replay) >= train.BATCH,
                   other_side_steps=len(extra))
        for tr in trs + extra:
            self.replay.push(*tr)
        # 0.25 UTD (Pi Chief ruling, 2027-01-01): the per-match update count is the old
        # hold-aware count scaled by 1/4 (hold=1: 1 update per 4 raw steps; the held modes keep
        # their /2-when-held scaling, so hold>1: 1 update per 8 raw steps).
        updates = (steps if self.cfg['hold'] == 1 else steps // 2) // 4 if len(self.replay) >= train.BATCH else 0
        losses = []
        for _ in range(updates):
            step = self.learner.train_step(self.replay, batch_size=train.BATCH, rng=self.np_rng, stratify=True)
            require(all(np.isfinite(v) for v in step.values()), 'non-finite update')
            losses.append(step['loss'])
        for group in (self.learner.params, self.learner.target_params, self.learner._m, self.learner._v):
            require(all(np.isfinite(x).all() for layer in group for x in layer), 'non-finite learner')
        row.update(agent.match_diagnostics(self.learner, trs))
        row.update(train_steps_end=self.learner.train_steps, train_delta=updates, train_skips=0, train_opportunities=updates,
                   mean_loss=float(np.mean(losses)) if losses else None, finished_at=metrics.now_iso())
        json.dumps(row, allow_nan=False)
        self.pool.record_match(row['opp_id'], row['outcome'])
        self.valid_n += 1
        self.global_match += 1
        self.matches.append(row)
        self.pending.append((self.global_match, trs + extra))
        metrics.append_fsync(self.matches_path, row)
        self._log(f"match gm={self.global_match} iid={row['game_instance']} opp={row['opp_id']} outcome={row['outcome']} delta={updates}")
        self._fault('after_episode')
        self._milestones()

    def _milestones(self):
        n, folder = self.valid_n, Path(self.out) / 'checkpoints'
        if n % 100 == 0:
            self._update_alarms()
        if self.cfg['option'] in SELFPLAY_OPTS and n % COPY_EVERY == 0:
            cm = self.cfg.get('match_offset', 0) + n
            path = str(folder / f'copy_m{cm}.npz')
            self.learner.save(path)
            self.pool.add_member(league.Opponent(opp_id=f'copy_m{cm}', kind='snapshot', path=path, is_anchor=False, created_match=cm))
        if n % TEST_EVERY == 0:
            self.learner.save(str(folder / f'test_m{n}.npz'))
            self._queue_tests()
        if n % COMMIT_EVERY == 0 or n % 100 == 0 or n % TEST_EVERY == 0 or n == self.cfg['matches_target']:
            self._save()

    def _save(self):
        self._commit()
        self.pending = []

    def run(self):
        try:
            for iid in self.sessions:
                self._submit(iid)
            while self.jobs:
                done, _ = wait(self.jobs, timeout=min(60, STUCK_S), return_when=FIRST_COMPLETED)
                for future in sorted(done, key=lambda f: self.jobs[f]['episode']):
                    iid = self.jobs[future]['iid']
                    self._finish(future)
                    if iid in self.sessions:
                        self._submit(iid)
                for future in [f for f, j in self.jobs.items() if time.monotonic() - j['since'] > STUCK_S and not f.done()]:
                    self._drop(self.jobs.pop(future), STUCK)
                # A session without work (end of the run) may be needed again for a dropped match or a test.
                busy = {j['iid'] for j in self.jobs.values()}
                for iid in self.sessions:
                    if iid not in busy:
                        self._submit(iid)
            require(self.valid_n == self.cfg['matches_target'] and not self.tests, 'run ended early')
            self._save()
            return self._summary(False, None)
        except Exception as exc:
            self._summary(True, exc)
            raise
