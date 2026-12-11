"""league/roll.py - single-process S0-S3 self-play runner tying fsm+slots+reset+league+agent+metrics.

Built per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f + d625ba3):
  * 50/50 P1/P2 learner slot randomization (or mirror debug), dynamic per-match dir_of[slot].
  * PBRS r_room = gamma * Phi(room') - Phi(room) with Phi(terminal)=0 on done=True (telescoping=0).
  * r_kill = +-0.05 on +0xB4 idchange (victim-only), r_T = +1.0 (win) / -1.0 (loss) / -0.5 (timeout).
  * Streams every match record to JSONL on disk; tracks pathology alarms and K=20 snapshot evals.
"""
from __future__ import annotations

import argparse
import os
import random
import time

from league import agent, fsm, league, metrics, reset, slots

R_KILL = 0.05
R_WIN = 1.0
R_LOSS = -1.0
R_TIMEOUT = -0.5
T_MAX = agent.T_MAX
STEP_HZ = 15.0


class LiveMatchEnv:
    """Live pippi match environment wrapping reset.LiveResetEnv, fsm.Fighters, and SlotDispatcher."""

    def __init__(self, iid=0, frame_stream=None, col_of=None):
        self.iid, self.pid = int(iid), fsm.s.pid_of(int(iid))
        self.reset_env = reset.LiveResetEnv(self.iid, frame_stream=frame_stream, col_of=col_of)
        self.dispatcher = slots.SlotDispatcher(self.pid, hold_ms=slots.HOLD_MS)
        self.fs, self.ft = frame_stream, None

    def now(self): return time.monotonic()
    def sleep(self, sec): time.sleep(sec)
    def read_room(self, prev=None): return fsm.room(self.iid, prev=prev, filter_zero=True)

    def read_arrow_owner(self):
        if self.fs is not None and hasattr(self.fs, "arrow_and_dir"):
            res = self.fs.arrow_and_dir()
            if isinstance(res, (tuple, list)) and res and res[0] in (1, 2):
                return int(res[0])
        return 0

    def _init_fighters(self, bindings):
        from tools import identity as ident
        t_map = bindings["type_of"]
        recs = [r for r in ident.census(self.pid) if 50 <= r["y"] <= 250]
        self.ft = fsm.Fighters(self.pid)
        for sl in (1, 2):
            cands = [r for r in recs if r["type"] == t_map[sl]]
            if not cands: return {}
            r = max(cands, key=lambda x: x["id"])
            self.ft.pin(sl, r["addr"], r["id"], r["type"])
        return self.ft.read()

    def read_fighters(self, bindings=None):
        if self.ft is None:
            return self._init_fighters(bindings) if bindings is not None else {}
        return self.ft.read()

    def repin(self, slot, rec):
        if self.ft is not None and rec is not None:
            self.ft.pin(slot, rec["addr"], rec["id"], rec["type"])


def run_match(env, reset_sess, dispatcher, episode_id, learner, opp, opp_policy=None,
              replay=None, rng=None, mirror=False, train=True, eps=0.10,
              t_max=T_MAX, step_hz=STEP_HZ, gamma=agent.DEFAULT_GAMMA, batch_size=64):
    """Run one full Nidhogg match from verified rCastleCenter reset to end room or timeout."""
    r = rng if rng is not None else random
    learner_slot, opp_slot = slots.choose_slots(rng=r, mirror=mirror)
    bindings = reset_sess.reset_round()
    dir_of, end_room_slot = bindings["dir_of"], bindings["end_room_slot"]
    if hasattr(env, "ft"):
        env.ft = None
    f0 = env.read_fighters(bindings)
    if not all(sl in f0 and f0[sl].get("rec") is not None for sl in (1, 2)):
        dispatcher.release_all()
        return {"episode_id": int(episode_id), "opp_id": opp.opp_id, "is_anchor": bool(opp.is_anchor),
                "learner_slot": int(learner_slot), "outcome": "aborted", "kills_ours": 0,
                "kills_theirs": 0, "room_transitions": 0, "net_rooms": 0, "duration_s": 0.0,
                "steps": 0, "read_drops": 1, "return_total": 0.0, "disc_room_sum": 0.0,
                "mean_loss": None, "room_seq": []}

    last_ids = {sl: f0[sl]["rec"]["id"] for sl in (1, 2)}
    last_recs = {sl: f0[sl]["rec"] for sl in (1, 2)}
    t0, step_dt = env.now(), 1.0 / float(step_hz)
    cur_room, room_seq, arrow_owner = 29, [29], 0
    kills_ours, kills_theirs, room_transitions, read_drops = 0, 0, 0, 0
    me_hist, opp_hist, ep_trans, prev = [], [], [], None
    return_total, disc_room_sum, losses, step_idx = 0.0, 0.0, [], 0

    while True:
        t_step = env.now()
        elapsed = t_step - t0
        rm = env.read_room(prev=cur_room)
        fighters = env.read_fighters(bindings)
        died = {1: False, 2: False}
        for sl in (1, 2):
            rec = fighters.get(sl, {}).get("rec")
            if rec is None:
                read_drops += 1
            else:
                if rec["id"] != last_ids[sl]:
                    died[sl] = True
                    last_ids[sl] = rec["id"]
                    env.repin(sl, rec)
                last_recs[sl] = rec

        d_ours = 1 if died[opp_slot] else 0
        d_theirs = 1 if died[learner_slot] else 0
        kills_ours += d_ours
        kills_theirs += d_theirs
        hud_arrow = env.read_arrow_owner()
        if died[opp_slot] and not died[learner_slot]:
            arrow_owner = learner_slot
        elif died[learner_slot] and not died[opp_slot]:
            arrow_owner = opp_slot
        elif died[learner_slot] and died[opp_slot]:
            arrow_owner = hud_arrow
        elif hud_arrow in (1, 2):
            arrow_owner = hud_arrow

        if rm != cur_room and rm in fsm.ARENA_ROOMS:
            room_transitions += 1
            cur_room = rm
            room_seq.append(rm)

        winner = fsm.has_ended(room_seq + ([20] if rm == 20 else []), end_room_slot)
        if rm == 20 and winner in (1, 2):
            done, outcome = True, ("win" if winner == learner_slot else "loss")
        elif rm == 20:
            done, outcome = True, "aborted"
        elif elapsed >= t_max:
            done, outcome = True, "timeout"
        else:
            done, outcome = False, None

        t_rem = max(0.0, t_max - elapsed)
        obs_me = agent.obs_vector(learner_slot, dir_of[learner_slot], last_recs[learner_slot],
                                  last_recs[opp_slot], cur_room, arrow_owner=arrow_owner,
                                  t_remaining=t_rem, t_max=t_max)
        if prev is not None:
            r_room = slots.pbrs_room_reward(prev["room"], 20 if done else cur_room,
                                          dir_of[learner_slot], done=done, gamma=gamma)
            r_kill = R_KILL * float(d_ours - d_theirs)
            r_t = (R_WIN if outcome == "win" else R_LOSS if outcome == "loss"
                   else R_TIMEOUT if outcome == "timeout" else 0.0) if done else 0.0
            reward = r_room + r_kill + r_t
            return_total += reward
            disc_room_sum += (gamma ** prev["step_idx"]) * r_room
            if train and replay is not None and outcome != "aborted":
                ep_trans.append((episode_id, prev["step_idx"], prev["room"], prev["obs"],
                                 prev["action"], reward, obs_me, done, learner_slot, opp.opp_id))
        if done:
            dispatcher.release_all()
            if train and replay is not None and outcome != "aborted":
                for tr in ep_trans: replay.push(*tr)
            break

        me_hist.append(obs_me)
        s_me = agent.stack_obs(me_hist, k=learner.k, obs_dim=learner.obs_dim)
        a_me = learner.act(s_me, eps=(eps if train else 0.0), rng=r)

        obs_opp = agent.obs_vector(opp_slot, dir_of[opp_slot], last_recs[opp_slot],
                                   last_recs[learner_slot], cur_room, arrow_owner=arrow_owner,
                                   t_remaining=t_rem, t_max=t_max)
        opp_hist.append(obs_opp)
        if opp.kind == "scripted" or opp_policy is None:
            a_opp = slots.scripted_action(obs_opp, step_idx)
        else:
            s_opp = agent.stack_obs(opp_hist, k=opp_policy.k, obs_dim=opp_policy.obs_dim)
            a_opp = opp_policy.act(s_opp, eps=0.0, rng=r)

        dispatcher.apply({learner_slot: a_me, opp_slot: a_opp}, dir_of, now=t_step)
        prev = {"obs": obs_me, "action": a_me, "room": cur_room, "step_idx": step_idx}
        step_idx += 1
        if train and replay is not None and len(replay) >= batch_size:
            losses.append(learner.train_step(replay, batch_size=batch_size, rng=r)["loss"])
        rem = step_dt - (env.now() - t_step)
        if rem > 0.0:
            env.sleep(rem)

    return {
        "episode_id": int(episode_id), "opp_id": opp.opp_id, "is_anchor": bool(opp.is_anchor),
        "learner_slot": int(learner_slot), "dir_of": {str(k): int(v) for k, v in dir_of.items()},
        "outcome": outcome, "kills_ours": int(kills_ours), "kills_theirs": int(kills_theirs),
        "room_transitions": int(room_transitions),
        "net_rooms": int(slots.arena_d(room_seq[-1], dir_of[learner_slot])),
        "duration_s": round(float(env.now() - t0), 3), "steps": int(step_idx),
        "read_drops": int(read_drops), "return_total": round(float(return_total), 6),
        "disc_room_sum": round(float(disc_room_sum), 9),
        "mean_loss": round(float(sum(losses) / len(losses)), 6) if losses else None,
        "room_seq": list(room_seq),
    }


class LeagueRunner:
    """Single-process S0-S3 training loop with JSONL streaming, alarms, and K=20 snapshot evals."""

    def __init__(self, env, reset_sess, dispatcher, out_dir, learner=None, pool=None,
                 replay=None, alarm_tracker=None, seed=0, t_max=T_MAX, step_hz=STEP_HZ):
        self.env, self.reset_sess, self.dispatcher = env, reset_sess, dispatcher
        self.out_dir = out_dir
        self.matches_jsonl = os.path.join(out_dir, "matches.jsonl")
        self.eval_jsonl = os.path.join(out_dir, "eval_matches.jsonl")
        self.pool_path = os.path.join(out_dir, "pool.json")
        self.ckpt_dir = os.path.join(out_dir, "checkpoints")
        os.makedirs(self.ckpt_dir, exist_ok=True)
        self.learner = learner or agent.DoubleDQN(seed=seed)
        self.pool = pool or league.LeaguePool()
        self.replay = replay or agent.ReplayBuffer()
        self.alarm_tracker = alarm_tracker or metrics.AlarmTracker()
        self.rng = random.Random(seed)
        self.t_max, self.step_hz = float(t_max), float(step_hz)
        self._policy_cache = {}
        self._ep_counter = 0

    def _opp_policy(self, opp):
        if opp.kind == "scripted" or not opp.path:
            return None
        if opp.opp_id not in self._policy_cache:
            self._policy_cache[opp.opp_id] = agent.DoubleDQN.load(opp.path)
        return self._policy_cache[opp.opp_id]

    def _eval_candidate(self, cand_id, cand_path):
        prev = self.pool.nearest_predecessor()
        prev_pol = self._opp_policy(prev) if prev else None
        wins = 0
        for _ in range(league.EVAL_MATCHES):
            self._ep_counter += 1
            rec = run_match(
                self.env, self.reset_sess, self.dispatcher, self._ep_counter,
                self.learner, prev, opp_policy=prev_pol, replay=None, rng=self.rng,
                train=False, eps=0.0, t_max=self.t_max, step_hz=self.step_hz,
            )
            metrics.append_match_record(self.eval_jsonl, rec)
            if rec["outcome"] == "win":
                wins += 1
        return self.pool.evaluate_candidate(cand_id, cand_path, wins, eval_games=league.EVAL_MATCHES,
                                            prev_id=(prev.opp_id if prev else None))

    def run(self, n_matches, eps_start=0.20, eps_end=0.05, batch_size=64, mirror=False):
        records = metrics.load_match_records(self.matches_jsonl)
        valid_n = sum(1 for r in records if r.get("outcome") in metrics.VALID_OUTCOMES)
        alarm_status = None
        for idx in range(int(n_matches)):
            eps = eps_start + (eps_end - eps_start) * (idx / max(1, int(n_matches) - 1))
            opp = self.pool.sample_opponent(rng=self.rng)
            self._ep_counter += 1
            rec = run_match(
                self.env, self.reset_sess, self.dispatcher, self._ep_counter,
                self.learner, opp, opp_policy=self._opp_policy(opp), replay=self.replay,
                rng=self.rng, mirror=mirror, train=True, eps=eps,
                t_max=self.t_max, step_hz=self.step_hz, batch_size=batch_size,
            )
            metrics.append_match_record(self.matches_jsonl, rec)
            records.append(rec)
            if rec["outcome"] in metrics.VALID_OUTCOMES:
                valid_n += 1
                self.pool.record_match(opp.opp_id, rec["outcome"])
                if valid_n % self.alarm_tracker.window == 0:
                    alarm_status = self.alarm_tracker.update(valid_n // self.alarm_tracker.window, records)
                    if alarm_status["pool_collapse"]["active"]:
                        self.pool.anchor_share = 0.50
                if self.pool.should_snapshot():
                    cid = f"snap_m{self.pool.total_matches}"
                    cpath = os.path.join(self.ckpt_dir, f"{cid}.npz")
                    self.learner.save(cpath)
                    self._eval_candidate(cid, cpath)
                    self.pool.save(self.pool_path)
        self.learner.save(os.path.join(self.ckpt_dir, "latest.npz"))
        self.pool.save(self.pool_path)
        return {"metrics": metrics.compute_metrics(records), "alarms": alarm_status,
                "pool_active": [m.opp_id for m in self.pool.active_members()]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iid", type=int, default=0)
    ap.add_argument("--matches", type=int, default=50)
    ap.add_argument("--out", required=True)
    ap.add_argument("--t-types", required=True, help="Key-proven types 't1,t2' e.g. '155,244'")
    ap.add_argument("--mirror", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    t1, t2 = [int(x) for x in a.t_types.split(",")]
    env = LiveMatchEnv(iid=a.iid)
    rs = reset.ResetSession(env.reset_env, expected_type_of={1: t1, 2: t2})
    runner = LeagueRunner(env, rs, env.dispatcher, a.out, seed=a.seed)
    print(runner.run(a.matches, mirror=a.mirror), flush=True)


if __name__ == "__main__":
    main()