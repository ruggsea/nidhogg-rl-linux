"""Single-process S0-S3 self-play runner, including live S3 position diagnostics."""
from __future__ import annotations
import argparse, json, os, random, time
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")
from league import agent, fsm, league, metrics, reset, slots
from tools import live_positions

R_KILL, R_WIN, R_LOSS, R_TIMEOUT, REBIND_MISSES = 0.0, 1.0, -1.0, -1.0, (20, 45, 75)
T_MAX, STEP_HZ = agent.T_MAX, 15.0

class LiveMatchEnv:
    """Live pippi match environment wrapping reset.LiveResetEnv, fsm.Fighters, and SlotDispatcher."""
    def __init__(self, iid=0, frame_stream=None, col_of=None):
        self.iid, self.pid = int(iid), fsm.s.pid_of(int(iid))
        self.col_of = dict(col_of or {1: "yellow", 2: "orange"})
        self._slot_by_col = {v: k for k, v in self.col_of.items()}
        self.reset_env = reset.LiveResetEnv(self.iid, frame_stream=frame_stream, col_of=self.col_of)
        self.dispatcher = slots.SlotDispatcher(self.pid, hold_ms=slots.HOLD_MS)
        self.fs, self.ft = frame_stream, None
    def now(self): return time.monotonic()
    def sleep(self, sec): time.sleep(sec)
    def read_room(self, prev=None): return fsm.which_room(self.iid, prev=prev)
    def close(self): self.fs.close() if (self.fs is not None and hasattr(self.fs, "close")) else None
    def read_arrow_owner(self):
        res = self.fs.arrow_and_dir() if (self.fs is not None and hasattr(self.fs, "arrow_and_dir")) else None
        if isinstance(res, (tuple, list)) and res and res[0] in self._slot_by_col: return int(self._slot_by_col[res[0]])
        return int(res[0]) if (isinstance(res, (tuple, list)) and res and res[0] in (1, 2)) else 0
    def _init_fighters(self, bindings):
        self.ft = fsm.Fighters(self.pid)
        recs_b = bindings.get("recs") or {}
        if all(sl in recs_b and recs_b[sl].get("addr") for sl in (1, 2)):
            for sl in (1, 2):
                r = recs_b[sl]
                self.ft.pin(sl, r["addr"], r["id"], r["type"])
        else:
            from tools import identity as ident
            t_map, sp_x = bindings["type_of"], bindings.get("spawn_x") or {}
            recs = [r for r in ident.census(self.pid) if 50 <= r["y"] <= 250]
            for sl in (1, 2):
                cands = [r for r in recs if r["type"] == t_map[sl]]
                if not cands: return {}
                r = min(cands, key=lambda x: abs(x["x"] - sp_x[sl])) if sl in sp_x else max(cands, key=lambda x: x["id"])
                self.ft.pin(sl, r["addr"], r["id"], r["type"])
        self.ft.bind_bodies()
        return self.ft.read()
    def read_fighters(self, bindings=None):
        if self.ft is not None: return self.ft.read()
        return self._init_fighters(bindings) if bindings is not None else {}
    def repin(self, slot, rec):
        if self.ft is not None and rec is not None:
            prev_b = self.ft.pinned.get(slot, {}).get("body_addr")
            self.ft.pin(slot, rec["addr"], rec["id"], rec["type"], body_addr=prev_b)
            st1 = self.ft.read().get(slot, {}).get("rec")
            if not (st1 and st1.get("facing_ok")):
                self.ft.pinned[slot]["body_addr"] = None
                self.ft.bind_bodies(slots=(slot,))
                st1 = self.ft.read().get(slot, {}).get("rec")
            return st1
        return rec
    def rebind(self, slot, bindings, *, nearby_only=False, stale=None):
        if hasattr(self, 'position_dir'):
            return live_positions.find_live(self, slot, bindings, nearby_only=nearby_only, stale=stale)
        from tools import identity as ident; t = (bindings.get("type_of") or {}).get(slot)
        old = (self.ft.pinned.get(slot) or {}).get("addr") if self.ft is not None else None
        cands = ident.find_type_near(self.pid, old, t) if old else []
        if not cands:
            cands = [r for r in ident.find_type_anywhere(self.pid, t) if 50 <= r["y"] <= 250]
        if not cands: return None
        r = max(cands, key=lambda x: x["id"])
        if self.ft is None: self.ft = fsm.Fighters(self.pid)
        self.ft.pin(slot, r["addr"], r["id"], r["type"])
        self.ft.bind_bodies(slots=(slot,))
        return (self.ft.read().get(slot) or {}).get("rec")

def run_match(env, reset_sess, dispatcher, episode_id, learner, opp, opp_policy=None,
              replay=None, rng=None, mirror=False, train=True, eps=0.10, t_max=T_MAX,
              step_hz=STEP_HZ, gamma=agent.DEFAULT_GAMMA, batch_size=64, tick_fn=None, r_kill=R_KILL, pbrs="cont_trunc", terminal=None, *, r_death=None):
    """Run a verified match. Death costs the kill bonus unless explicitly overridden."""
    if terminal is None: terminal = {'win': R_WIN, 'loss': R_LOSS, 'timeout': R_TIMEOUT}
    r_death = -float(r_kill) if r_death is None else float(r_death)
    r = rng if rng is not None else random; learner_slot, opp_slot = slots.choose_slots(rng=r, mirror=mirror)
    bindings = reset_sess.reset_round()
    dir_of, end_room_slot = bindings["dir_of"], bindings["end_room_slot"]
    if hasattr(env, "ft"): env.ft = None
    if hasattr(env, 'position_dir'): live_positions.require_playable(env.read_room(prev=None), dispatcher)
    f0 = env.read_fighters(bindings)
    if not all(sl in f0 and f0[sl].get("rec") is not None for sl in (1, 2)):
        dispatcher.release_all()
        return {"episode_id": int(episode_id), "opp_id": opp.opp_id, "is_anchor": bool(opp.is_anchor), "learner_slot": int(learner_slot), "outcome": "aborted", "kills_ours": 0, "kills_theirs": 0, "room_transitions": 0, "net_rooms": 0, "duration_s": 0.0, "steps": 0, "read_drops": 1, "rebind_ms": 0.0, "return_total": 0.0, "disc_room_sum": 0.0, "phi_0": 0.0, "phi_T": 0.0, "disc_room_err": 0.0, "mean_loss": None, "room_seq": []}

    last_ids = {sl: f0[sl]["rec"]["id"] for sl in (1, 2)}; last_recs = {sl: f0[sl]["rec"] for sl in (1, 2)}
    tracker = live_positions.Positions(env, episode_id, last_recs, bindings) if hasattr(env, 'position_dir') else None
    t0, step_dt, cur_room, room_seq, arrow_owner = env.now(), 1.0 / float(step_hz), 29, [29], 0
    if tracker: tracker.start = t0
    kills_ours = kills_theirs = room_transitions = read_drops = step_idx = 0; rebind_ms = 0.0
    misses = {1: 0, 2: 0}
    me_hist, opp_hist, ep_trans, losses, prev, return_total, disc_room_sum, phi_0, phi_t = [], [], [], [], None, 0.0, 0.0, None, 0.0

    while True:
        t_step = env.now(); elapsed = t_step - t0
        rm = env.read_room(prev=None if tracker else cur_room)
        if tracker and (rm in live_positions.END_ROOMS or rm not in fsm.ARENA_ROOMS):
            outcome = tracker.finish(rm, dispatcher, step_idx, learner_slot, t0, t_max)
            room_seq.append(rm); room_transitions += 1
            before = league.potential_cont(cur_room, prev['obs'][2], dir_of[learner_slot])
            phi_t = before if outcome == 'timeout' else 0.
            progress = gamma * phi_t - before
            disc_room_sum += gamma ** prev['step_idx'] * progress
            reward = progress + terminal[outcome]; return_total += reward
            if train and replay is not None:
                ep_trans.append((episode_id, prev['step_idx'], cur_room, prev['obs'], prev['action'], reward,
                                 prev['obs'] * 0, True, learner_slot, opp.opp_id))
            break
        fighters = env.read_fighters(bindings)
        if tracker:
            died = tracker.update(rm, fighters, env.read_arrow_owner())
            last_recs = {s: None if tracker.awaiting[s] else rec for s, rec in tracker.last.items()}
            read_drops, rebind_ms = tracker.drops, tracker.rebind_ms
        else:
            died = {1: False, 2: False}
            for sl in (1, 2):
                rec = fighters.get(sl, {}).get("rec")
                if rec is None:
                    read_drops += 1; misses[sl] += 1
                    if misses[sl] in REBIND_MISSES and hasattr(env, "rebind"):
                        t_rb = time.perf_counter(); rec = env.rebind(sl, bindings); rebind_ms += (time.perf_counter() - t_rb) * 1000.0
                        if rec is not None: misses[sl] = 0
                else: misses[sl] = 0
                if rec is not None:
                    if rec["id"] != last_ids[sl]:
                        died[sl], last_ids[sl] = True, rec["id"]
                        rec = env.repin(sl, rec) or rec
                    last_recs[sl] = rec
        d_ours, d_theirs = int(died[opp_slot]), int(died[learner_slot])
        kills_ours, kills_theirs = kills_ours + d_ours, kills_theirs + d_theirs
        hud_arrow = tracker.events.owner if tracker else env.read_arrow_owner()
        if tracker and hud_arrow: arrow_owner = hud_arrow
        elif died[opp_slot] and not died[learner_slot]: arrow_owner = learner_slot
        elif died[learner_slot] and not died[opp_slot]: arrow_owner = opp_slot
        elif (died[learner_slot] and died[opp_slot]) or (arrow_owner == 0 and hud_arrow in (1, 2)): arrow_owner = hud_arrow
        if rm != cur_room and rm in fsm.ARENA_ROOMS:
            room_transitions += 1; cur_room = rm; room_seq.append(rm)
        winner = fsm.has_ended(room_seq + ([20] if rm == 20 else []), end_room_slot)
        if rm == 20 and winner in (1, 2): done, outcome = True, ("win" if winner == learner_slot else "loss")
        elif rm == 20: done, outcome = True, "aborted"
        elif elapsed >= t_max: done, outcome = True, "timeout"
        else: done, outcome = False, None
        t_rem = max(0.0, t_max - elapsed)
        obs_me = agent.obs_vector(learner_slot, dir_of[learner_slot], last_recs[learner_slot],
                                  last_recs[opp_slot], cur_room, arrow_owner=arrow_owner, t_remaining=t_rem, t_max=t_max)
        if tracker: tracker.log(step_idx, learner_slot, obs_me, arrow_owner)
        if phi_0 is None:
            phi_0 = league.potential_cont(cur_room, float(obs_me[2]), dir_of[learner_slot]) if pbrs == "cont_trunc" else slots.potential(cur_room, dir_of[learner_slot])
        if prev is not None:
            rn = cur_room if outcome == "timeout" else (20 if done else cur_room)
            r_room = (league.pbrs_cont_reward(prev["room"], float(prev["obs"][2]), rn, float(obs_me[2]), dir_of[learner_slot], done=done, outcome=outcome, gamma=gamma)
                      if pbrs == "cont_trunc" else slots.pbrs_room_reward(prev["room"], 20 if done else cur_room, dir_of[learner_slot], done=done, gamma=gamma))
            if done: phi_t = (league.potential_cont(rn, float(obs_me[2]), dir_of[learner_slot], done=True, outcome=outcome) if pbrs == "cont_trunc" else 0.0)
            r_t = terminal.get(outcome, 0.0) if done else 0.0
            reward = r_room + (float(r_kill) * d_ours + r_death * d_theirs) + r_t; return_total += reward
            disc_room_sum += (gamma ** prev["step_idx"]) * r_room
            if train and replay is not None and outcome != "aborted":
                ep_trans.append((episode_id, prev["step_idx"], prev["room"], prev["obs"], prev["action"], reward, obs_me, done, learner_slot, opp.opp_id))
        if done:
            dispatcher.release_all()
            if tracker: tracker.close()
            break
        me_hist.append(obs_me)
        a_me = learner.act(agent.stack_obs(me_hist, k=learner.k, obs_dim=learner.obs_dim), eps=(eps if train else 0.0), rng=r)
        obs_opp = agent.obs_vector(opp_slot, dir_of[opp_slot], last_recs[opp_slot],
                                   last_recs[learner_slot], cur_room, arrow_owner=arrow_owner, t_remaining=t_rem, t_max=t_max)
        opp_hist.append(obs_opp)
        a_opp = (slots.scripted_action(obs_opp, step_idx) if (opp.kind == "scripted" or opp_policy is None)
                 else opp_policy.act(agent.stack_obs(opp_hist, k=opp_policy.k, obs_dim=opp_policy.obs_dim), eps=0.0, rng=r))
        dispatcher.apply({learner_slot: a_me, opp_slot: a_opp}, dir_of, now=t_step)
        prev = {"obs": obs_me, "action": a_me, "room": cur_room, "step_idx": step_idx}
        step_idx += 1; deadline = t0 + step_idx * step_dt
        if tick_fn is not None: tick_fn(t_step, deadline, step_dt, replay)
        elif train and replay is not None and len(replay) >= batch_size:
            losses.append(learner.train_step(replay, batch_size=batch_size, rng=r)["loss"])
        if (rem := deadline - env.now()) > 0.: env.sleep(rem)
    if train and replay is not None and outcome != "aborted":
        for tr in ep_trans: replay.push(*tr)
    p0 = float(phi_0 or 0.0); err = float(disc_room_sum - ((gamma ** step_idx) * phi_t - p0))
    return {**(dict(room_events=tracker.rooms, deaths_by_slot=tracker.causes) if tracker else {}), "episode_id": int(episode_id), "opp_id": opp.opp_id, "is_anchor": bool(opp.is_anchor), "learner_slot": int(learner_slot),
            "dir_of": {str(k): int(v) for k, v in dir_of.items()}, "outcome": outcome, "kills_ours": int(kills_ours), "kills_theirs": int(kills_theirs),
            "room_transitions": int(room_transitions), "net_rooms": int(slots.arena_d(room_seq[-1], dir_of[learner_slot])),
            "duration_s": round(tracker.end_elapsed if tracker and tracker.end_elapsed is not None else env.now()-t0, 3), "steps": int(step_idx), "read_drops": int(read_drops), "rebind_ms": round(float(rebind_ms), 3),
            "return_total": round(float(return_total), 6), "disc_room_sum": round(float(disc_room_sum), 9), "phi_0": round(p0, 9), "phi_T": round(float(phi_t), 9),
            "disc_room_err": round(err, 9), "mean_loss": round(float(sum(losses) / len(losses)), 6) if losses else None, "room_seq": list(room_seq)}

class LeagueRunner:
    """Single-process S0-S3 training loop with JSONL streaming, alarms, and K=20 snapshot evals."""
    def __init__(self, env, reset_sess, dispatcher, out_dir, learner=None, pool=None,
                 replay=None, alarm_tracker=None, seed=0, t_max=T_MAX, step_hz=STEP_HZ):
        self.env, self.reset_sess, self.dispatcher, self.out_dir = env, reset_sess, dispatcher, out_dir
        self.matches_jsonl, self.eval_jsonl = os.path.join(out_dir, "matches.jsonl"), os.path.join(out_dir, "eval_matches.jsonl")
        self.pool_path, self.runner_state_path = os.path.join(out_dir, "pool.json"), os.path.join(out_dir, "runner_state.json")
        self.ckpt_dir = os.path.join(out_dir, "checkpoints"); os.makedirs(self.ckpt_dir, exist_ok=True)
        latest = os.path.join(self.ckpt_dir, "latest.npz")
        self.learner = learner or (agent.DoubleDQN.load(latest) if os.path.exists(latest) else agent.DoubleDQN(seed=seed))
        self.pool = pool or (league.LeaguePool.load(self.pool_path) if os.path.exists(self.pool_path) else league.LeaguePool())
        self.replay = replay or agent.ReplayBuffer()
        saved = None
        if os.path.exists(self.runner_state_path):
            with open(self.runner_state_path) as fh: saved = json.load(fh)
        self.alarm_tracker = alarm_tracker or (metrics.AlarmTracker.from_dict(saved["alarm_tracker"]) if saved and "alarm_tracker" in saved else metrics.AlarmTracker())
        self._last_alarm_window = int(saved.get("last_alarm_window", 0)) if (saved and alarm_tracker is None) else 0
        self.rng, self.t_max, self.step_hz, self._policy_cache = random.Random(seed), float(t_max), float(step_hz), {}
        matches_rows = metrics.load_match_records(self.matches_jsonl)
        eval_rows = metrics.load_match_records(self.eval_jsonl)
        ep_floor = max((int(r.get("episode_id", 0)) for r in (matches_rows + eval_rows)), default=0)
        self._ep_counter = max(ep_floor, int(saved.get("ep_counter", 0)) if saved else 0)
        valid_hist = [r for r in matches_rows if r.get("outcome") in metrics.VALID_OUTCOMES]
        max_win = len(valid_hist) // self.alarm_tracker.window
        while self._last_alarm_window < max_win:
            self._last_alarm_window += 1
            st = self.alarm_tracker.update(self._last_alarm_window, valid_hist[:self._last_alarm_window * self.alarm_tracker.window])
            if st["pool_collapse"]["active"]: self.pool.anchor_share = 0.50

    def _save_state(self):
        tmp = f"{self.runner_state_path}.tmp.{os.getpid()}"
        with open(tmp, "w") as fh:
            json.dump({"ep_counter": self._ep_counter, "last_alarm_window": self._last_alarm_window,
                       "alarm_tracker": self.alarm_tracker.to_dict()}, fh, indent=2)
        os.replace(tmp, self.runner_state_path)

    def _opp_policy(self, opp):
        if opp.kind == "scripted" or not opp.path: return None
        if opp.opp_id not in self._policy_cache: self._policy_cache[opp.opp_id] = agent.DoubleDQN.load(opp.path)
        return self._policy_cache[opp.opp_id]

    def _eval_candidate(self, cand_id, cand_path):
        prev = self.pool.nearest_predecessor()
        prev_pol, wins = (self._opp_policy(prev) if prev else None), 0
        for _ in range(league.EVAL_MATCHES):
            self._ep_counter += 1
            rec = run_match(self.env, self.reset_sess, self.dispatcher, self._ep_counter, self.learner, prev,
                            opp_policy=prev_pol, replay=None, rng=self.rng, train=False, eps=0.0, t_max=self.t_max, step_hz=self.step_hz)
            metrics.append_match_record(self.eval_jsonl, rec)
            wins += int(rec["outcome"] == "win")
        return self.pool.evaluate_candidate(cand_id, cand_path, wins, eval_games=league.EVAL_MATCHES, prev_id=(prev.opp_id if prev else None))

    def run(self, n_matches, eps_start=0.20, eps_end=0.05, batch_size=64, mirror=False):
        records = metrics.load_match_records(self.matches_jsonl)
        valid_n = sum(1 for r in records if r.get("outcome") in metrics.VALID_OUTCOMES)
        alarm_status = None
        for idx in range(int(n_matches)):
            eps = eps_start + (eps_end - eps_start) * (idx / max(1, int(n_matches) - 1))
            opp = self.pool.sample_opponent(rng=self.rng)
            self._ep_counter += 1
            rec = run_match(self.env, self.reset_sess, self.dispatcher, self._ep_counter, self.learner, opp,
                            opp_policy=self._opp_policy(opp), replay=self.replay, rng=self.rng, mirror=mirror,
                            train=True, eps=eps, t_max=self.t_max, step_hz=self.step_hz, gamma=self.learner.gamma, batch_size=batch_size)
            metrics.append_match_record(self.matches_jsonl, rec)
            records.append(rec)
            if rec["outcome"] in metrics.VALID_OUTCOMES:
                valid_n += 1
                self.pool.record_match(opp.opp_id, rec["outcome"])
                win_id = valid_n // self.alarm_tracker.window
                if valid_n % self.alarm_tracker.window == 0 and win_id > self._last_alarm_window:
                    self._last_alarm_window = win_id
                    alarm_status = self.alarm_tracker.update(win_id, records)
                    if alarm_status["pool_collapse"]["active"]: self.pool.anchor_share = 0.50
                    self._save_state()
                if self.pool.should_snapshot():
                    cid = f"snap_m{self.pool.total_matches}"
                    cpath = os.path.join(self.ckpt_dir, f"{cid}.npz")
                    self.learner.save(cpath)
                    self._eval_candidate(cid, cpath)
                    self.pool.save(self.pool_path)
                    self._save_state()
        self.learner.save(os.path.join(self.ckpt_dir, "latest.npz"))
        self.pool.save(self.pool_path)
        self._save_state()
        return {"metrics": metrics.compute_metrics(records), "alarms": alarm_status, "pool_active": [m.opp_id for m in self.pool.active_members()]}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iid", type=int, default=0); ap.add_argument("--matches", type=int, default=50)
    ap.add_argument("--out", required=True); ap.add_argument("--t-types", required=True, help="Key-proven types 't1,t2' e.g. '155,244'")
    ap.add_argument("--col-of", default="yellow,orange", help="Colour map 'c1,c2' e.g. 'yellow,orange'")
    ap.add_argument("--mirror", action="store_true"); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    t1, t2 = [int(x) for x in a.t_types.split(",")]; c1, c2 = [x.strip() for x in a.col_of.split(",")]; col_of = {1: c1, 2: c2}
    from tools.s0_measure import TimedFrameStream
    fs = TimedFrameStream(a.iid); t_wait = time.monotonic()
    while fs.frame is None and time.monotonic() - t_wait < 2.0: time.sleep(0.02)
    env = LiveMatchEnv(iid=a.iid, frame_stream=fs, col_of=col_of)
    try:
        rs = reset.ResetSession(env.reset_env, expected_type_of={1: t1, 2: t2}, col_of=col_of)
        runner = LeagueRunner(env, rs, env.dispatcher, a.out, seed=a.seed)
        print(runner.run(a.matches, mirror=a.mirror), flush=True)
    finally:
        env.dispatcher.release_all()
        env.close()

if __name__ == "__main__":
    main()
