#!/usr/bin/env python3
"""S3 training driver/config/resume/summary (DECISIONS 2026-12-16T23:44Z; <=300 L)."""
from __future__ import annotations
import argparse, hashlib, io, json, os, pathlib, random, shutil, time
import numpy as np
from league import agent, league, metrics, reset, roll, slots; from tools import sword_obs
SCHEMA = 1; T_MAX, STEP_HZ, GAMMA, N_STEP, R_KILL, PBRS = roll.T_MAX, roll.STEP_HZ, 0.999, 15, 0.0, "cont_trunc"
BATCH, REPLAY_CAP, TARGET_SYNC, SNAPSHOT_EVERY, K_EVAL, LR = 64, 300000, 5000, 250, league.EVAL_MATCHES, 1e-4
ANCHOR_SHARE, PFSP_FLOOR, EST_WARMUP, SLACK_MARGIN, SEED, N_BOOT = league.DEFAULT_ANCHOR_SHARE, league.PFSP_FLOOR, 50.0, 2.0, 0, 10000
WARMUP_WINDOWS, EARLY_TIMEOUT_THRESHOLD, TIMEOUT_THRESHOLD = 2, 0.85, 0.30
LOCKED_BASELINE = os.path.expanduser("~/nf-p/pau86/results/s3_baseline_v2/baseline.json"); LOCKED_BASELINE_SHA = "666aa9aa1947b77cff65dd5dc875027d34e7ad1299353d51540565a9ec62c42c"
FILES = ["matches.jsonl", "eval_matches.jsonl", "alarms.jsonl", "resume.jsonl", "run.log"]; MODULES = ["agent.py", "fsm.py", "league.py", "metrics.py", "reset.py", "roll.py", "slots.py", "train.py"]
class TrainError(RuntimeError): pass
class ConfigError(TrainError): pass
class IntegrityError(TrainError): pass
def load_baseline(path, expected_sha=LOCKED_BASELINE_SHA):
    try: return metrics.load_baseline(path, expected_sha or LOCKED_BASELINE_SHA)
    except ValueError as exc: raise ConfigError(str(exc)) from None
V10_PATH = '/home/ruggsea/nf-p/pau86/results/s3_v10/checkpoints/s000100.npz'; V10_SHA = '5cc8ddedd706d7b4daedd0aef746de75a42636276ed5472f063d7fbc962bddb5'
def make_learner(cfg):
    n = cfg["network"]; model = agent.DoubleDQN(obs_dim=cfg["obs_dim"], k=cfg["k"], n_actions=cfg["actions"], hidden=tuple(n["hidden"]), gamma=cfg["gamma"], lr=n["lr"], target_sync_every=n["target_sync_every"], grad_clip=n["grad_clip"], seed=cfg["seed"], n_step=cfg["n_step"])
    if not (ws := cfg.get('warm_start')): return model
    with open(ws['path'], 'rb') as f: data = f.read()
    if hashlib.sha256(data).hexdigest() != ws['sha256']: raise IntegrityError('warm-start weights hash mismatch')
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        parent = agent.DoubleDQN(obs_dim=agent.OBS_DIM, k=cfg["k"], n_actions=cfg["actions"], hidden=tuple(n["hidden"]), gamma=cfg["gamma"], lr=n["lr"], target_sync_every=n["target_sync_every"], grad_clip=n["grad_clip"], seed=cfg["seed"], n_step=cfg["n_step"]) if cfg.get("sword_obs") else model  # 10-D parent fed v10 weights, then grown to 25-D
        for i, layer in enumerate(parent.params):
            for name, dst in zip(('w', 'b'), layer):
                src = z[f'{name}{i}']
                if src.shape != dst.shape or not np.isfinite(src).all(): raise IntegrityError('invalid v10 weights')
                np.copyto(dst, src, casting='no')
        parent.sync_target(); return sword_obs.expand_geometry(sword_obs.expand(parent)) if (cfg.get("sword_obs") and cfg.get("geometry_obs")) else (sword_obs.expand(parent) if cfg.get("sword_obs") else model)
def build_config(out_dir, baseline_path, baseline_sha, baseline, git_commit, seed=SEED, matches_target=1000, v11=False):
    root = os.path.dirname(__file__); anchors = {"scripted_anchor": {"kind": "scripted", "slots_sha256": baseline["anchors"]["scripted_anchor"]["slots_sha256"]}, "s2_anchor": {"kind": "snapshot", "path": baseline["anchors"]["s2_anchor"]["path"], "sha256": baseline["anchors"]["s2_anchor"]["sha256"]}}
    cfg = {"schema_version": SCHEMA, "kind": "s3_training", "matches_target": int(matches_target), "step_hz": STEP_HZ, "T_max": T_MAX, "gamma": GAMMA, "n_step": N_STEP, "r_kill": R_KILL, "pbrs": PBRS, "rebind_misses": list(roll.REBIND_MISSES), "sword_obs": False, "obs_dim": agent.OBS_DIM, "k": agent.DEFAULT_K, "actions": agent.N_ACTIONS, "network": {"hidden": [128, 128], "lr": LR, "grad_clip": 10.0, "batch_size": BATCH, "target_sync_every": TARGET_SYNC}, "replay_sampling": {"kind": "uniform", "batch_size": BATCH, "n_step": N_STEP}, "replay_capacity": REPLAY_CAP, "snapshot_every": SNAPSHOT_EVERY, "K_eval": K_EVAL, "anchor_share": ANCHOR_SHARE, "anchor_alternation": True, "pfsp_floor": PFSP_FLOOR, "alarms": {"window": 100, "warmup_windows": WARMUP_WINDOWS, "early_timeout_threshold": EARLY_TIMEOUT_THRESHOLD, "timeout_threshold": TIMEOUT_THRESHOLD, "alarm3_warmup_log_only": True}, "anchors": anchors, "seed": int(seed), "numpy_seed": int(seed), "git_commit": git_commit, "code_sha256": {m: metrics.file_sha256(os.path.join(root, m)) for m in MODULES}, "baseline_path": os.path.abspath(baseline_path), "baseline_sha256": baseline_sha, "initial_learner_sha256": None, "output_dir_contract": FILES + ["runner_state.json", "run_config.json", "s3_summary.json", "transitions/", "checkpoints/", "pool_s*.json"]}
    cfg["code_sha256"]["../tools/live_positions.py"] = metrics.file_sha256(roll.live_positions.__file__)
    if v11:
        if matches_target < 1000: raise ConfigError('--v11 requires at least 1000 valid matches')
        cfg.update(warm_start={'path': V10_PATH, 'sha256': V10_SHA, 'weights_only': True}, r_kill=0.1,
                   terminal={'win': 10., 'loss': -1., 'timeout': -1.}, early_check_log_only=True, timeout_freezes_promotion=False)
    cfg["initial_learner_sha256"] = agent.learner_hash(make_learner(cfg)); cfg["config_hash"] = metrics.canonical_hash(cfg); return cfg

class Trainer:
    def __init__(self, out_dir, baseline_path=LOCKED_BASELINE, baseline_sha=None, git_commit="unknown", seed=SEED, matches_target=1000, env=None, reset_sess=None, dispatcher=None, new_run=False, fault_at=None, v11=False, config_factory=build_config):
        self.out, self.fault_at = os.path.abspath(out_dir), fault_at; os.makedirs(self.out, exist_ok=True)
        self.baseline_path = os.path.abspath(baseline_path); baseline_sha = baseline_sha or LOCKED_BASELINE_SHA
        self.baseline = load_baseline(self.baseline_path, baseline_sha); self.baseline_sha = metrics.file_sha256(self.baseline_path)
        self.cfg_path, self.state_path, self.matches_path, self.eval_path, self.alarms_path, self.resume_path, self.log_path = (os.path.join(self.out, f) for f in ['run_config.json', 'runner_state.json', *FILES])
        exp = config_factory(self.out, self.baseline_path, self.baseline_sha, self.baseline, git_commit, seed, matches_target, v11)
        fresh = not os.path.exists(self.cfg_path)
        if not fresh and new_run: raise ConfigError("--new-run on existing run dir forbidden")
        if fresh:
            leftovers = os.listdir(self.out)
            if leftovers and (not new_run or v11): raise ConfigError(f"out dir not empty: {leftovers}")
            for f in leftovers: p = os.path.join(self.out, f); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            self.cfg = exp
            self._make_fresh(); metrics.atomic_json(self.cfg_path, self.cfg); self._record_start("clean_start")
        else:
            try: self.cfg = json.loads(pathlib.Path(self.cfg_path).read_text())
            except Exception as exc: raise ConfigError("run_config corrupt") from None
            if metrics.canonical_hash({k: v for k, v in self.cfg.items() if k != "config_hash"}) != self.cfg.get("config_hash"): raise ConfigError("run_config hash mismatch")
            if exp["config_hash"] != self.cfg["config_hash"]: raise ConfigError("run_config mismatch (params/baseline/code/git)")
            if not os.path.exists(self.state_path): raise IntegrityError("runner_state.json missing")
            try: self.state = json.loads(pathlib.Path(self.state_path).read_text())
            except Exception as exc: raise IntegrityError("runner_state corrupt") from None
            self._resume(); self._record_start("resume")
        self.matches, self.eval_rows = metrics.load_match_records(self.matches_path), metrics.load_match_records(self.eval_path)
        self.valid_n, self.global_match = int(self.state["valid_n"]), int(self.state["global_match"])
        self.started_at = self.state.get("started_at") or metrics.now_iso(); self._pending_transition, self._created_env = None, False; self._policy_cache, self._sha_cache = {}, {}
        if env is not None: self.env, self.reset_sess, self.dispatcher = env, reset_sess, dispatcher
        else: self._open_live()
    def _make_fresh(self):
        for f in FILES: open(os.path.join(self.out, f), "a").close()
        for d in ("checkpoints", "transitions"): os.makedirs(os.path.join(self.out, d), exist_ok=True)
        self.learner = make_learner(self.cfg); self.pool = league.LeaguePool(anchor_share=ANCHOR_SHARE, snapshot_every=SNAPSHOT_EVERY)
        self.pool.register_s2_anchor(path=self.cfg["anchors"]["s2_anchor"]["path"], created_match=0); self.replay = agent.ReplayBuffer(capacity=REPLAY_CAP, obs_dim=self.cfg["obs_dim"])
        self.rng, self.np_rng = random.Random(self.cfg["seed"]), np.random.default_rng(self.cfg["numpy_seed"])
        self.tracker = metrics.AlarmTracker(baseline=self._base_stats(), window=100, min_anchor_n=50, warmup_windows=WARMUP_WINDOWS, early_timeout_threshold=EARLY_TIMEOUT_THRESHOLD, timeout_threshold=TIMEOUT_THRESHOLD); self.last10 = []
        self.state = {"schema_version": SCHEMA, "config_hash": self.cfg["config_hash"], "baseline_sha256": self.baseline_sha, "commit_seq": 0, "global_match": 0, "valid_n": 0, "eval_rows_n": 0, "train_steps": 0, "epsilon_index": 0, "rng_state": agent.rng_state(self.rng), "np_rng_state": self.np_rng.bit_generator.state, "replay_size": 0, "offsets": {f: metrics.off(os.path.join(self.out, f)) for f in FILES}, "checkpoint_path": None, "checkpoint_sha256": None, "first_checkpoint_sha256": None, "pool_path": None, "pool_sha256": None, "transitions": [], "alarm_tracker": self.tracker.to_dict(), "last_alarm_window": 0, "alarms_first_500": [], "alarms_all": [], "alarm_seen": {}, "freeze_promotion": False, "mutual_pacifism_active": False, "pre_pacifism_anchor_share": ANCHOR_SHARE, "pool_collapse_active": False, "regression_active": False, "regression_windows": [], "unreportable_windows": [], "baseline_seq": 0, "baseline_segments": [], "rebaseline_pending": False, "early_check_done": False, "resume_count": 0, "train_ms_last10": [], "started_at": metrics.now_iso(), "finished_at": None}
        metrics.atomic_json(self.state_path, self.state)
    def _base_stats(self): return {"win_rate": self.baseline["win_rate"], "kills_per_match": self.baseline["kills_per_match"], "rooms_per_match": self.baseline["rooms_per_match"]}
    def _open_live(self):
        from tools import s0_measure as s0m; fs = s0m.TimedFrameStream(0); t0 = time.monotonic()
        while fs.frame is None and time.monotonic() - t0 < 3.0: time.sleep(0.02)
        self.env = roll.LiveMatchEnv(iid=0, frame_stream=fs, col_of={1: "yellow", 2: "orange"}); self.dispatcher = slots.SlotDispatcher(self.env.pid, hold_ms=slots.HOLD_MS)
        self.env.position_dir = os.path.join(self.out, "positions")
        self.reset_sess = reset.ResetSession(self.env.reset_env, expected_type_of={1: 155, 2: 244}, col_of={1: "yellow", 2: "orange"}); self._created_env = True
    def _fault(self, point):
        if self.fault_at == point: raise RuntimeError(f"fault injected at {point}")
    def _rebuild_replay(self, trs):
        cap, total = REPLAY_CAP, sum(int(it["frames"]) for it in trs); need = min(cap, total)
        chunks, got = [], 0
        for it in reversed(trs):
            rows = agent.read_transitions(os.path.join(self.out, it["path"]))
            if len(rows) != int(it["frames"]): raise IntegrityError("transition frames mismatch")
            chunks.append(rows); got += len(rows)
            if got >= need: break
        tail = [x for ch in reversed(chunks) for x in ch]; tail = tail[-need:] if need else []
        replay = agent.ReplayBuffer(capacity=cap, obs_dim=self.cfg["obs_dim"]); [replay.push(*tr) for tr in tail]
        ptr = total % cap if cap else 0
        if len(tail) == cap and ptr:
            for k in ("episode_id", "step_idx", "room_id", "obs", "next_obs", "action", "reward", "done", "slot", "opp_id"):
                v = getattr(replay, k); setattr(replay, k, v[-ptr:] + v[:-ptr] if isinstance(v, list) else np.roll(v, ptr, axis=0))
            replay._ptr = ptr
        return replay
    def _resume(self):
        st = self.state
        if st.get("config_hash") != self.cfg["config_hash"] or st.get("baseline_sha256") != self.cfg["baseline_sha256"]: raise IntegrityError("state config/baseline mismatch")
        fresh = make_learner(self.cfg)
        if agent.learner_hash(fresh) != self.cfg["initial_learner_sha256"]: raise IntegrityError("initial learner hash mismatch")
        cp = os.path.join(self.out, st["checkpoint_path"]) if st.get("checkpoint_path") else None
        if cp and (not os.path.exists(cp) or metrics.file_sha256(cp) != st["checkpoint_sha256"]): raise IntegrityError("checkpoint hash mismatch")
        try: learner = agent.DoubleDQN.load(cp) if cp else fresh
        except Exception as exc: raise IntegrityError("checkpoint corrupt") from None
        if cp and learner.train_steps != int(st["train_steps"]): raise IntegrityError("checkpoint train_steps mismatch")
        pool = league.LeaguePool(anchor_share=ANCHOR_SHARE, snapshot_every=SNAPSHOT_EVERY); pool.register_s2_anchor(path=self.cfg["anchors"]["s2_anchor"]["path"], created_match=0)
        if st.get("pool_path"):
            pp = os.path.join(self.out, st["pool_path"])
            if not os.path.exists(pp) or metrics.file_sha256(pp) != st["pool_sha256"]: raise IntegrityError("pool hash mismatch")
            pool = league.LeaguePool.load(pp)
        trs = st.get("transitions", [])
        for it in trs:
            tp = os.path.join(self.out, it["path"])
            if not os.path.exists(tp) or metrics.file_sha256(tp) != it["sha256"]: raise IntegrityError("transition hash mismatch")
        replay, tracker = self._rebuild_replay(trs), metrics.AlarmTracker.from_dict(st["alarm_tracker"])
        if len(replay) != int(st["replay_size"]): raise IntegrityError("replay size mismatch")
        if tracker.baseline != self._base_stats(): raise IntegrityError("alarm baseline mismatch")
        self._truncated = {}
        for f in FILES: self._truncated[f] = metrics.truncate(os.path.join(self.out, f), st["offsets"][f])
        keep_ck = os.path.basename(st["checkpoint_path"]) if st.get("checkpoint_path") else None; ckdir = os.path.join(self.out, "checkpoints")
        if os.path.isdir(ckdir): [os.remove(os.path.join(ckdir, n)) for n in os.listdir(ckdir) if n.startswith("s") and n.endswith(".npz") and (not keep_ck or n.split(".")[0] > keep_ck.split(".")[0])]
        keep_pool = os.path.basename(st["pool_path"]) if st.get("pool_path") else None; [os.remove(os.path.join(self.out, n)) for n in os.listdir(self.out) if n.startswith("pool_s") and n.endswith(".json") and (not keep_pool or n.split(".")[0] > keep_pool.split(".")[0])]
        keep_tr = {os.path.basename(i["path"]) for i in trs}; tdir = os.path.join(self.out, "transitions")
        if os.path.isdir(tdir): [os.remove(os.path.join(tdir, n)) for n in os.listdir(tdir) if n.endswith(".npz") and n not in keep_tr]
        self.learner, self.pool, self.replay, self.tracker = learner, pool, replay, tracker; self.rng, self.np_rng = random.Random(), np.random.default_rng()
        agent.rng_restore(self.rng, st["rng_state"]); self.np_rng.bit_generator.state = st["np_rng_state"]; self.last10 = list(st.get("train_ms_last10", []))
    def _record_start(self, event):
        self.state["resume_count"] = int(self.state.get("resume_count", 0)) + 1
        metrics.append_fsync(self.resume_path, {"event": event, "ts": metrics.now_iso(), "pid": os.getpid(), "commit_seq": self.state.get("commit_seq", 0), "valid_n": self.state.get("valid_n", 0), "validation": "ok", "truncated": getattr(self, "_truncated", {})})
        self._log(f"{event} commit_seq={self.state.get('commit_seq', 0)} valid_n={self.state.get('valid_n', 0)} truncated={getattr(self, '_truncated', {})}")
        self.state["offsets"] = {f: metrics.off(os.path.join(self.out, f)) for f in FILES}; metrics.atomic_json(self.state_path, self.state)
    def _log(self, msg):
        with open(self.log_path, "a") as fh: fh.write(f"{metrics.now_iso()} {msg}\n"); fh.flush(); os.fsync(fh.fileno())
    def _opp_policy(self, opp):
        if opp is None or opp.kind == "scripted" or not opp.path: return None
        if opp.opp_id not in self._policy_cache: self._policy_cache[opp.opp_id] = sword_obs.load(opp.path, self.cfg.get('sword_obs'), self.cfg.get('geometry_obs'))
        return self._policy_cache[opp.opp_id]
    def _opp_sha(self, opp):
        if opp is None: return None
        if opp.kind == "scripted": return self.cfg["anchors"]["scripted_anchor"]["slots_sha256"]
        if opp.opp_id not in self._sha_cache: self._sha_cache[opp.opp_id] = metrics.file_sha256(opp.path)
        return self._sha_cache[opp.opp_id]
    def _apply_consequences(self, status, window_id):
        s = self.state; s["freeze_promotion"] = self.cfg.get('timeout_freezes_promotion', True) and bool(status["timeouts"]["active"])
        if status["mutual_pacifism"]["active"]:
            if not s["mutual_pacifism_active"]:
                s["pre_pacifism_anchor_share"] = float(self.pool.anchor_share); self.pool.anchor_share = 1.0; s["mutual_pacifism_active"] = True
            if window_id not in s["unreportable_windows"]: s["unreportable_windows"].append(int(window_id))
        elif s["mutual_pacifism_active"]:
            s["mutual_pacifism_active"] = False; self.pool.anchor_share = 0.50 if s["pool_collapse_active"] else float(s["pre_pacifism_anchor_share"])
        s["regression_active"] = bool(status["kills_or_rooms_collapse"]["active"])
        if s["regression_active"] and window_id not in s["regression_windows"]: s["regression_windows"].append(int(window_id))
        pc = bool(status["pool_collapse"]["active"])
        if pc and not s["pool_collapse_active"]:
            s["pool_collapse_active"] = True; self.pool.anchor_share = 0.50; s["baseline_seq"] += 1
            s["baseline_segments"].append({"baseline_seq": int(s["baseline_seq"]), "window_id": int(window_id), "valid_n": int(self.valid_n), "started_at": metrics.now_iso(), "status": "pending", "policy": "scripted_learner_v1", "n_baseline": 50})
            s["rebaseline_pending"] = True
        elif not pc: s["pool_collapse_active"] = False
        if s["mutual_pacifism_active"]: self.pool.anchor_share = 1.0
        elif s["pool_collapse_active"]: self.pool.anchor_share = max(self.pool.anchor_share, 0.50)
        s["pool_anchor_share"] = float(self.pool.anchor_share)
    def _update_alarms(self):
        wid = int(self.valid_n // 100); status = self.tracker.update(wid, self.matches); self.state["last_alarm_window"] = wid
        if not self.cfg.get('timeout_freezes_promotion', True) and status['timeouts']['active']: self.tracker.state['timeouts']['fires'][-1]['fired']['consequence'] = 'diagnostic_only'
        metrics.emit_alarm_events(self.state, self.tracker, self.alarms_path, self.valid_n, wid, status=status)
        self._apply_consequences(status, wid); a3 = status["kills_or_rooms_collapse"]
        self.state["alarm_tracker"] = self.tracker.to_dict(); self._log(f"alarms window={wid} valid_n={self.valid_n} active={[n for n in metrics.ALARM_NAMES if status[n]['active']]} a3_log_only={bool(a3.get('log_only') and a3.get('raw_triggered'))} anchor_share={self.pool.anchor_share}")
    def _tick_fn(self, st):
        def tick(t_start, deadline, step_dt, replay):
            now = self.env.now(); slack = (deadline - now) * 1000.0; elig = len(replay) >= BATCH
            if elig: st["train_opportunities"] += 1
            est = max(self.last10) if self.last10 else EST_WARMUP
            if elig and slack >= est + SLACK_MARGIN:
                t0 = time.perf_counter(); out = self.learner.train_step(replay, batch_size=BATCH, rng=self.np_rng)
                dt = (time.perf_counter() - t0) * 1000.0; self.last10.append(dt); self.last10 = self.last10[-10:]
                st["train_steps"] += 1; st["losses"].append(out["loss"]); st["train_ms"].append(dt); st.setdefault("grad_norms", []).append(out.get("grad_norm"))
            elif elig: st["train_skips"] += 1
            end = self.env.now(); ms = (end - t_start) * 1000.0
            st["ticks"] += 1; st["tick_sum"] += ms; st["max_tick_ms"] = max(st["max_tick_ms"], ms)
            if end > deadline + 1e-9: st["tick_overruns"] += 1
            st["est_ms"], st["slack_ms"] = est, slack; st["min_slack_ms"] = slack if st.get("min_slack_ms") is None else min(st["min_slack_ms"], slack)
        return tick
    def _match_once(self):
        self.global_match += 1; opp = self.pool.sample_opponent(rng=self.rng); opp_pol = self._opp_policy(opp)
        eps = metrics.epsilon_for(self.valid_n); proxy = agent.ReplayProxy(self.replay, stratify=False); ready = len(self.replay) >= BATCH
        st = {"ticks": 0, "tick_sum": 0.0, "max_tick_ms": 0.0, "tick_overruns": 0, "train_opportunities": 0, "train_skips": 0, "train_steps": 0, "train_ms": [], "losses": [], "grad_norms": [], "est_ms": None, "slack_ms": None, "min_slack_ms": None}
        steps0 = self.learner.train_steps
        rec = roll.run_match(self.env, self.reset_sess, self.dispatcher, self.global_match, self.learner, opp, opp_policy=opp_pol, replay=proxy, rng=self.rng, mirror=False, train=True, eps=eps, t_max=T_MAX, step_hz=STEP_HZ, gamma=self.cfg["gamma"], batch_size=BATCH, tick_fn=self._tick_fn(st), r_kill=self.cfg["r_kill"], pbrs=self.cfg["pbrs"], terminal=self.cfg.get("terminal"))
        steps_end = self.learner.train_steps; row = dict(rec)
        row.update({"global_match": int(self.global_match), "eps": float(eps), "train_steps_start": int(steps0), "train_steps_end": int(steps_end), "train_delta": int(steps_end - steps0),
                    "train_skips": int(st["train_skips"]), "train_opportunities": int(st["train_opportunities"]), "tick_overruns": int(st["tick_overruns"]), "mean_tick_ms": round(st["tick_sum"] / max(1, st["ticks"]), 3), "max_tick_ms": round(st["max_tick_ms"], 3), "replay_ready": bool(ready),
                    "reportable": bool(not self.state["mutual_pacifism_active"]), "opp_sha256": self._opp_sha(opp), "config_hash": self.cfg["config_hash"],
                    "mean_loss": round(float(sum(st["losses"]) / len(st["losses"])), 6) if st["losses"] else None,
                    "grad_norm": (lambda a: round(sum(a) / len(a), 6) if a else None)([float(x) for x in st["grad_norms"] if x is not None]), **agent.match_diagnostics(self.learner, proxy.trs),
                    "train_ms": round(float(sum(st["train_ms"])), 3), "train_ms_values": [round(x, 3) for x in st["train_ms"]], "est_ms": None if st["est_ms"] is None else round(st["est_ms"], 3), "slack_ms": None if st["slack_ms"] is None else round(st["slack_ms"], 3), "min_slack_ms": None if st["min_slack_ms"] is None else round(st["min_slack_ms"], 3)})
        metrics.append_fsync(self.matches_path, row); self.matches.append(row)
        self._log(f"match gm={self.global_match} outcome={row['outcome']} eps={eps:.4f} valid={self.valid_n} delta={row['train_delta']} skips={row['train_skips']}/{row['train_opportunities']} overruns={row['tick_overruns']}")
        if row["outcome"] in metrics.VALID_OUTCOMES:
            self.valid_n += 1; self.state["valid_n"] = self.valid_n; self.state["epsilon_index"] = self.valid_n
            self.pool.record_match(opp.opp_id, row["outcome"])
            if self.valid_n % 100 == 0: self._update_alarms()
            self._pending_transition = (self.global_match, proxy.trs) if proxy.trs else None
        else:
            if opp.is_anchor: self.pool.anchor_cursor = max(0, self.pool.anchor_cursor - 1)
            self._pending_transition = None
        self.state["global_match"] = self.global_match; self._fault("jsonl_fsync"); self._commit()
    def _candidate_group(self):
        prev = self.pool.nearest_predecessor(); prev_pol = self._opp_policy(prev); cid = f"snap_m{self.pool.total_matches}"
        cpath = os.path.join(self.out, "checkpoints", f"cand_{cid}.npz"); self.learner.save(cpath); wins = 0
        for i in range(K_EVAL):
            ep = 900000 + len(self.eval_rows) + 1
            rec = roll.run_match(self.env, self.reset_sess, self.dispatcher, ep, self.learner, prev, opp_policy=prev_pol, replay=None, rng=self.rng, mirror=False, train=False, eps=0.0, t_max=T_MAX, step_hz=STEP_HZ, gamma=self.cfg["gamma"], batch_size=BATCH, r_kill=self.cfg["r_kill"], pbrs=self.cfg["pbrs"], terminal=self.cfg.get("terminal"))
            row = dict(rec); row.update({"eval_type": "candidate", "candidate_id": cid, "prev_id": prev.opp_id if prev else None,
                                         "config_hash": self.cfg["config_hash"], "eps": 0.0})
            metrics.append_fsync(self.eval_path, row); self.eval_rows.append(row); wins += int(rec["outcome"] == "win")
            if i == K_EVAL // 2 - 1: self._fault("mid_eval")
        self.pool.evaluate_candidate(cid, cpath, wins, eval_games=K_EVAL, prev_id=(prev.opp_id if prev else None))
        self._pending_transition = None; self._log(f"candidate {cid} wins={wins}/{K_EVAL} decision={self.pool.history[-1].get('decision')}"); self._commit()
    def _pending_episodes(self): return [self._pending_transition] if self._pending_transition else []
    def _commit(self):
        seq = int(self.state["commit_seq"]) + 1; st = self.state
        for gm, trs in self._pending_episodes():
            tp = os.path.join(self.out, "transitions", f"m{gm:05d}.npz")
            agent.write_transitions(tp, trs)
            st["transitions"].append({"path": os.path.relpath(tp, self.out), "sha256": metrics.file_sha256(tp), "frames": len(trs), "global_match": int(gm)})
            self._fault("transition")
        ckpt = os.path.join(self.out, "checkpoints", f"s{seq:06d}.npz"); self.learner.save(ckpt); ck_sha = metrics.file_sha256(ckpt)
        if st.get("first_checkpoint_sha256") is None: st["first_checkpoint_sha256"] = ck_sha
        self._fault("checkpoint")
        poolp = os.path.join(self.out, f"pool_s{seq:06d}.json"); self.pool.save(poolp); self._fault("pool")
        self._log(f"commit seq={seq} valid={self.valid_n} train_steps={self.learner.train_steps} replay={len(self.replay)}")
        st.update({"commit_seq": seq, "valid_n": int(self.valid_n), "global_match": int(self.global_match), "epsilon_index": int(self.valid_n), "train_steps": int(self.learner.train_steps), "replay_size": len(self.replay), "checkpoint_path": os.path.relpath(ckpt, self.out), "checkpoint_sha256": ck_sha, "pool_path": os.path.relpath(poolp, self.out), "pool_sha256": metrics.file_sha256(poolp), "rng_state": agent.rng_state(self.rng), "np_rng_state": self.np_rng.bit_generator.state, "train_ms_last10": list(self.last10), "eval_rows_n": len(self.eval_rows), "pool_anchor_share": float(self.pool.anchor_share), "offsets": {f: metrics.off(os.path.join(self.out, f)) for f in FILES}, "finished_at": metrics.now_iso()})
        metrics.atomic_json(self.state_path, st); self.state = st; self._pending_transition = None; self._fault("state_replace")
    def _summary(self, partial=False, error=None):
        res = metrics.write_trainer_summary(self.out, self.cfg, self.state, self.matches, self.baseline, self.baseline_sha, self.baseline_path, self.pool, partial, error, self.started_at)
        self._log(f"summary PASS={res['PASS']} partial={res['partial']} valid={res['valid_training_matches']} commit_seq={res['commit_seq']}"); return res
    def _baseline_segment(self):
        from tools import s3_baseline as s3b
        seg = next(x for x in reversed(self.state["baseline_segments"]) if x.get("status") == "pending"); n = int(self.state["baseline_seq"]); start = len(self.eval_rows)
        def append_row(row):
            row.update({"baseline_seq": n, "config_hash": self.cfg["config_hash"], "eps": 0.0, "train": False, "replay": False})
            metrics.append_fsync(self.eval_path, row); self.eval_rows.append(row)
        res = s3b.run_anchor_segment(self.env, self.reset_sess, self.dispatcher, seed=int(self.cfg["seed"]) * 1000 + n, episode_base=7000000 + n * 1000, anchor_path=self.cfg["anchors"]["s2_anchor"]["path"], append_row=append_row)
        seg.update({"status": "complete", "finished_at": metrics.now_iso(), "rows_start": start + 1, "rows_end": len(self.eval_rows), "summary": res["summary"], "aborted_attempts": res["aborted_attempts"]})
        self.state["rebaseline_pending"] = False; local = dict(self.baseline); local["segments"] = list(self.state["baseline_segments"]); metrics.atomic_json(os.path.join(self.out, "baseline.json"), local)
        self._log(f"rebaseline segment {n} complete rows={start + 1}..{len(self.eval_rows)} win_rate={res['summary'].get('win_rate')} kill_ratio={res['summary'].get('kill_ratio')}")
        self._pending_transition = None; self._commit()
    def _early_check(self):
        self.state["early_check_done"] = True; val = [r for r in self.matches if r.get("outcome") in metrics.VALID_OUTCOMES][:100]
        qs, ls, ge, sp = ([r[k] for r in val if r.get(k) is not None] for k in ('q_mean', 'mean_loss', 'greedy_entropy', 'action_spread'))
        wt20 = [r["q_t20"] for r in val if r.get("outcome") == "win" and r.get("q_t20") is not None]; nwt20 = [r["q_t20"] for r in val if r.get("outcome") != "win" and r.get("q_t20") is not None]
        reasons = []
        if qs and abs(sum(qs) / len(qs)) > 5.0: reasons.append("abs_q_mean_gt_5")
        if len(ls) >= 40 and sum(ls[-20:]) / 20.0 > 2.0 * (sum(ls[:20]) / 20.0) + 0.05: reasons.append("loss_rising")
        if ge and sum(ge) / len(ge) > 3.0: reasons.append("greedy_entropy_gt_3")
        if self.state.get("alarms_first_500"): reasons.append("first_500_alarm")
        avg = lambda a: round(sum(a) / len(a), 4) if a else None
        self._log(f"early_check valid_n={self.valid_n} q_mean={avg(qs)} spread={avg(sp)} qt20_win={avg(wt20)} qt20_nonwin={avg(nwt20)} greedy_entropy={avg(ge)} loss_first20={round(sum(ls[:20])/20,5) if len(ls)>=20 else None} loss_last20={round(sum(ls[-20:])/20,5) if len(ls)>=20 else None} reasons={reasons}")
        if self.cfg.get('early_check_log_only'): self.state['offsets']['run.log'] = metrics.off(self.log_path)
        metrics.atomic_json(self.state_path, self.state)
        if reasons and not self.cfg.get("early_check_log_only"): raise TrainError(f"early_check_fail: {reasons}")
    def run(self, n_matches=None):
        target = int(self.cfg["matches_target"] if n_matches is None else n_matches)
        if self.cfg.get('warm_start') and target < 1000: raise ConfigError('v11 target below 1000')
        try:
            while self.valid_n < target:
                if self.state.get("rebaseline_pending"): self._baseline_segment(); continue
                if self.pool.should_snapshot() and not self.state["freeze_promotion"]: self._candidate_group(); continue
                self._match_once(); self._early_check() if self.valid_n == 100 and not self.state.get("early_check_done") else None
            return self._summary(False, None)
        except Exception as exc:
            self._summary(True, exc); raise
        finally:
            try: self.dispatcher.release_all()
            except Exception: pass
            if self._created_env and getattr(self.env, "fs", None) is not None:
                try: self.env.fs.close()
                except Exception: pass
def summarize_run(out_dir, write=False): return metrics.summarize_run(out_dir, write=write)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["run", "summarize"])
    ap.add_argument("--out", required=True); ap.add_argument("--baseline", default=LOCKED_BASELINE)
    ap.add_argument("--baseline-sha256", default=LOCKED_BASELINE_SHA); ap.add_argument("--git-commit", default=os.environ.get("NID_GIT_COMMIT", "unknown"))
    ap.add_argument("--seed", type=int, default=SEED); ap.add_argument("--matches", type=int, default=1000); ap.add_argument("--new-run", action="store_true"); ap.add_argument("--v11", action="store_true"); a = ap.parse_args()
    if a.cmd == "summarize":
        print(json.dumps(summarize_run(a.out, write=True), default=str), flush=True); raise SystemExit(0)
    tr = Trainer(a.out, baseline_path=a.baseline, baseline_sha=a.baseline_sha256, git_commit=a.git_commit, v11=a.v11, seed=a.seed, matches_target=a.matches, new_run=a.new_run)
    res = tr.run(); print("S3 DONE", json.dumps({"PASS": res["PASS"], "gates": res["gates"], "valid": res["valid_training_matches"], "commit_seq": res["commit_seq"]}, default=str), flush=True)
    raise SystemExit(0 if res["PASS"] else 1)
if __name__ == "__main__": main()
