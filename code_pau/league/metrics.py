"""league/metrics.py - metrics, S3 bootstrap CIs, 4 alarms, S3 gates/summary/format helpers (<=300 L)."""
from __future__ import annotations
import copy, hashlib, json, os, statistics, time
from collections import Counter
import numpy as np
VALID_OUTCOMES = frozenset({"win", "loss", "timeout"})
ALARM_NAMES = ("timeouts", "mutual_pacifism", "kills_or_rooms_collapse", "pool_collapse")
ALARM_CONSEQUENCES = {
    "timeouts": "freeze_promotion_inspect_timeout_vs_loss",
    "mutual_pacifism": "stop_collecting_anchor_only_win_rate_unreportable",
    "kills_or_rooms_collapse": "treat_as_regression_report_kills_and_rooms_beside_wr",
    "pool_collapse": "raise_anchor_share_to_0.50_and_rebaseline",
}
REQ_BASE = ["schema_version", "N_baseline", "valid_n", "wins", "losses", "timeouts", "win_rate", "kill_ratio",
            "kills_per_match", "theirs_kills_per_match", "rooms_per_match", "net_rooms_per_match",
            "median_match_length_s", "timeout_rate", "policy", "anchors", "learner_slot_counts", "seed",
            "config_hash", "rows_file", "rows_sha256", "row_start_line", "row_end_line", "started_at",
            "finished_at", "exit_rc", "fault_injected"]
def canonical_hash(o): return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""): h.update(c)
    return h.hexdigest()
def now_iso(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def atomic_json(path, obj):
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w") as fh: json.dump(obj, fh, indent=2, sort_keys=True); fh.write("\n"); fh.flush(); os.fsync(fh.fileno())
    os.replace(tmp, path)
def append_fsync(path, obj):
    with open(path, "a") as fh: fh.write(json.dumps(obj) + "\n"); fh.flush(); os.fsync(fh.fileno())
def off(path):
    if not os.path.exists(path): return {"bytes": 0, "lines": 0}
    with open(path, "rb") as fh: b = fh.read()
    return {"bytes": len(b), "lines": b.count(b"\n")}
def truncate(path, o):
    if not os.path.exists(path):
        if o["bytes"] == 0: open(path, "w").close(); return 0
        raise RuntimeError(f"missing {path}")
    cur = os.path.getsize(path)
    if cur < o["bytes"]: raise RuntimeError(f"short {path}")
    if cur > o["bytes"]:
        with open(path, "r+b") as fh: fh.truncate(o["bytes"]); fh.flush(); os.fsync(fh.fileno())
    if off(path)["lines"] != o["lines"]: raise RuntimeError(f"line mismatch {path}")
    return cur - o["bytes"]
def load_baseline(path, expected_sha=None):
    if not os.path.exists(path): raise ValueError(f"baseline missing: {path}")
    sha = file_sha256(path)
    if expected_sha and sha != expected_sha: raise ValueError("baseline sha256 mismatch")
    with open(path) as fh: b = json.load(fh)
    if not (all(k in b for k in REQ_BASE) and b.get("exit_rc") == 0 and b.get("valid_n", 0) >= 50
            and b.get("N_baseline", 0) >= 50 and b.get("kill_ratio") is not None): raise ValueError("baseline invalid")
    if b.get("policy", {}).get("id") != "scripted_learner_v1" or b.get("policy", {}).get("weights_sha256") is not None:
        raise ValueError("baseline policy is not frozen scripted_learner_v1")
    rd = os.path.join(os.path.dirname(os.path.abspath(path)), b["rows_file"])
    if not os.path.exists(rd) or file_sha256(rd) != b["rows_sha256"]: raise ValueError("baseline rows hash mismatch")
    if file_sha256(os.path.join(os.path.dirname(__file__), "slots.py")) != b["anchors"]["scripted_anchor"]["slots_sha256"]:
        raise ValueError("slots.py hash mismatch vs baseline")
    s2 = b["anchors"]["s2_anchor"]
    if not os.path.exists(s2["path"]) or file_sha256(s2["path"]) != s2["sha256"]: raise ValueError("s2_anchor hash mismatch")
    return b
def append_match_record(path, rec):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush()
def load_match_records(path):
    if not os.path.exists(path): return []
    with open(path) as fh: return [json.loads(line) for line in fh if line.strip()]
def summarize_slice(records):
    n = len(records)
    if n == 0:
        return {"n": 0, "wins": 0, "losses": 0, "timeouts": 0, "win_rate": None, "timeout_rate": None,
                "kills_per_match": None, "theirs_kills_per_match": None, "kill_ratio": None,
                "net_rooms_per_match": None, "rooms_per_match": None, "median_match_length_s": None}
    wins = sum(1 for r in records if r["outcome"] == "win")
    losses = sum(1 for r in records if r["outcome"] == "loss")
    timeouts = sum(1 for r in records if r["outcome"] == "timeout")
    ko = sum(int(r["kills_ours"]) for r in records); kt = sum(int(r["kills_theirs"]) for r in records)
    rooms = sum(int(r["room_transitions"]) for r in records); net_r = sum(int(r["net_rooms"]) for r in records)
    durs = [float(r["duration_s"]) for r in records]
    return {"n": n, "wins": wins, "losses": losses, "timeouts": timeouts, "win_rate": round(wins / n, 4),
            "timeout_rate": round(timeouts / n, 4), "kills_per_match": round(ko / n, 4),
            "theirs_kills_per_match": round(kt / n, 4), "kill_ratio": round(ko / kt, 4) if kt > 0 else None,
            "net_rooms_per_match": round(net_r / n, 4), "rooms_per_match": round(rooms / n, 4),
            "median_match_length_s": round(float(statistics.median(durs)), 2)}
def compute_metrics(records, anchor_window=100, window=100):
    valid = [r for r in records if r.get("outcome") in VALID_OUTCOMES]
    aborted = sum(1 for r in records if r.get("outcome") not in VALID_OUTCOMES)
    anchors = [r for r in valid if r.get("is_anchor")][-anchor_window:]
    anc_sum = summarize_slice(anchors)
    return {"total_valid": len(valid), "aborted_n": aborted, "primary_anchor_win_rate": anc_sum["win_rate"],
            "anchor_summary": anc_sum, "trailing_summary": summarize_slice(valid[-window:])}
def bootstrap_s3_ci(anchor_records, baseline_wr, baseline_kr, n_boot=10000, seed=0):
    valid = [r for r in anchor_records if r.get("outcome") in VALID_OUTCOMES]
    n = len(valid)
    if n == 0: raise ValueError("no valid anchor records for bootstrap")
    wins = np.array([1.0 if r["outcome"] == "win" else 0.0 for r in valid], dtype=np.float64)
    ko = np.array([float(r["kills_ours"]) for r in valid], dtype=np.float64)
    kt = np.array([float(r["kills_theirs"]) for r in valid], dtype=np.float64)
    idx = np.random.default_rng(seed).integers(0, n, size=(int(n_boot), n))
    wr_diff = wins[idx].mean(axis=1) - float(baseline_wr)
    kt_sum, ko_sum = kt[idx].sum(axis=1), ko[idx].sum(axis=1)
    zres, full_zero = int((kt_sum == 0).sum()), bool(kt.sum() == 0)
    kr_boot = np.where(kt_sum > 0, ko_sum / np.maximum(kt_sum, 1.0), np.where(ko_sum > 0, np.inf, 0.0))
    wr_ci = (round(float(np.percentile(wr_diff, 2.5)), 4), round(float(np.percentile(wr_diff, 97.5)), 4))
    if full_zero:
        kr, kr_ci = None, (None, None)
    else:
        kr = float(ko.sum() / kt.sum())
        kr_diff = np.sort(kr_boot - float(baseline_kr))
        if np.isfinite(kr_diff).all(): kr_ci = (round(float(np.percentile(kr_diff, 2.5)), 4), round(float(np.percentile(kr_diff, 97.5)), 4))
        else:
            lo_i, hi_i = int(0.025 * (len(kr_diff) - 1)), int(0.975 * (len(kr_diff) - 1))
            kr_ci = (round(float(kr_diff[lo_i]), 4), round(float(kr_diff[hi_i]), 4))
    out = {"n": n, "n_boot": int(n_boot), "seed": int(seed), "wr_diff_ci95": wr_ci, "kr_diff_ci95": kr_ci,
           "kill_ratio": kr, "kr_zero_denom_resamples": zres,
           "pass_s3": bool((not full_zero) and wr_ci[0] > 0.0 and kr_ci[0] is not None and kr_ci[0] > 0.0)}
    if full_zero: out["kill_ratio_reason"] = "zero_opponent_kills"
    return out
def evaluate_alarms(records, baseline=None, window=100, min_anchor_n=50, timeout_threshold=0.30, alarm3_log_only=False):
    valid = [r for r in records if r.get("outcome") in VALID_OUTCOMES]
    win = valid[-window:]; anc = [r for r in valid if r.get("is_anchor")][-window:]
    to_matches = [r for r in win if r["outcome"] == "timeout"]
    to_rate = (len(to_matches) / len(win)) if win else 0.0
    t_thresh = float(timeout_threshold); t_trig = (len(win) >= window) and (to_rate > t_thresh)
    pacifist = [r for r in to_matches if r["kills_ours"] == 0 and r["kills_theirs"] == 0 and r["room_transitions"] == 0]
    pac_rate = (len(pacifist) / len(to_matches)) if to_matches else 0.0
    p_trig = (len(win) >= window) and (len(to_matches) > 0) and (pac_rate >= 0.10)
    a_sum = summarize_slice(anc); c_raw = False
    if baseline is not None and len(anc) >= min_anchor_n:
        wr_ok = a_sum["win_rate"] >= float(baseline["win_rate"])
        k_drop = a_sum["kills_per_match"] < 0.70 * float(baseline["kills_per_match"])
        r_drop = a_sum["rooms_per_match"] < 0.70 * float(baseline["rooms_per_match"])
        c_raw = bool(wr_ok and (k_drop or r_drop))
    c_trig = False if alarm3_log_only else c_raw
    counts = Counter(r["opp_id"] for r in win)
    top_opp, top_cnt = counts.most_common(1)[0] if counts else (None, 0)
    top_frac = (top_cnt / len(win)) if win else 0.0
    return {
        "timeouts": {"triggered": t_trig, "window_n": len(win), "rate": round(to_rate, 4), "threshold": t_thresh, "consequence": ALARM_CONSEQUENCES["timeouts"]},
        "mutual_pacifism": {"triggered": p_trig, "window_n": len(win), "timeout_n": len(to_matches), "pacifist_n": len(pacifist), "rate": round(pac_rate, 4), "threshold": 0.10, "consequence": ALARM_CONSEQUENCES["mutual_pacifism"]},
        "kills_or_rooms_collapse": {"triggered": c_trig, "raw_triggered": c_raw, "log_only": bool(alarm3_log_only), "anchor_n": len(anc), "anchor_win_rate": a_sum["win_rate"], "anchor_kills_per_match": a_sum["kills_per_match"], "anchor_rooms_per_match": a_sum["rooms_per_match"], "baseline": baseline, "consequence": ALARM_CONSEQUENCES["kills_or_rooms_collapse"]},
        "pool_collapse": {"triggered": (len(win) >= window) and (top_frac > 0.60), "window_n": len(win), "top_opp": top_opp, "top_frac": round(top_frac, 4), "threshold": 0.60, "consequence": ALARM_CONSEQUENCES["pool_collapse"]},
    }
class AlarmTracker:
    def __init__(self, baseline=None, window=100, min_anchor_n=50, warmup_windows=2, early_timeout_threshold=0.85, timeout_threshold=0.30):
        self.baseline, self.window, self.min_anchor_n = baseline, int(window), int(min_anchor_n)
        self.warmup_windows, self.early_timeout_threshold, self.timeout_threshold = int(warmup_windows), float(early_timeout_threshold), float(timeout_threshold)
        self.state = {name: {"active": False, "clean_streak": 0, "pending_clears": [], "fires": []} for name in ALARM_NAMES}
    def update(self, window_id, records):
        warmup = isinstance(window_id, int) and 1 <= window_id <= self.warmup_windows
        ev = evaluate_alarms(records, baseline=self.baseline, window=self.window, min_anchor_n=self.min_anchor_n,
                             timeout_threshold=(self.early_timeout_threshold if warmup else self.timeout_threshold), alarm3_log_only=warmup)
        for name in ALARM_NAMES:
            st, info = self.state[name], ev[name]
            snap = {"window_id": window_id, **{k: v for k, v in info.items() if k != "baseline"}}
            if info["triggered"]:
                if not st["active"]: st["active"] = True; st["fires"].append({"fired": snap, "cleared_by": None})
                st["clean_streak"] = 0; st["pending_clears"].clear()
            elif st["active"]:
                st["clean_streak"] += 1; st["pending_clears"].append(snap)
                if st["clean_streak"] >= 2:
                    st["active"] = False; st["fires"][-1]["cleared_by"] = list(st["pending_clears"][-2:]); st["pending_clears"].clear()
        return {name: {"active": self.state[name]["active"], **ev[name]} for name in ALARM_NAMES}
    def any_active(self): return any(self.state[n]["active"] for n in ALARM_NAMES)
    def to_dict(self):
        return {"window": self.window, "min_anchor_n": self.min_anchor_n, "warmup_windows": self.warmup_windows,
                "early_timeout_threshold": self.early_timeout_threshold, "timeout_threshold": self.timeout_threshold,
                "baseline": copy.deepcopy(self.baseline), "state": copy.deepcopy(self.state)}
    @classmethod
    def from_dict(cls, d):
        o = cls(baseline=copy.deepcopy(d.get("baseline")), window=d.get("window", 100), min_anchor_n=d.get("min_anchor_n", 50),
                warmup_windows=d.get("warmup_windows", 2), early_timeout_threshold=d.get("early_timeout_threshold", 0.85),
                timeout_threshold=d.get("timeout_threshold", 0.30))
        o.state = copy.deepcopy(d["state"]); return o
def epsilon_for(valid_n, start=0.20, end=0.05, n_matches=1000):
    if valid_n >= n_matches or n_matches <= 1: return float(end)
    return float(start + (end - start) * (float(valid_n) / float(n_matches - 1)))
def s3_gate(matches, baseline, alarms_first_500=None, run_integrity=True, valid_target=1000, n_boot=10000, seed=0):
    alarms_first_500 = list(alarms_first_500 or [])
    valid = [r for r in matches if r.get("outcome") in VALID_OUTCOMES]
    aborted_n = len(matches) - len(valid); anchors = [r for r in valid if r.get("is_anchor")]; last = anchors[-100:]
    anc_complete = len(last) == 100
    wins = sum(1 for r in last if r["outcome"] == "win")
    ko = sum(int(r["kills_ours"]) for r in last); kt = sum(int(r["kills_theirs"]) for r in last)
    wr = (wins / len(last)) if last else None; kr = (ko / kt) if (last and kt > 0) else None
    kr_reason = "zero_opponent_kills" if (last and kt == 0) else None
    bvalid = bool(baseline and baseline.get("valid_n", 0) >= 50 and baseline.get("N_baseline", 0) >= 50
                  and baseline.get("exit_rc") == 0 and baseline.get("kill_ratio") is not None)
    if anc_complete and bvalid: bs = bootstrap_s3_ci(last, baseline["win_rate"], baseline["kill_ratio"], n_boot=n_boot, seed=seed)
    else: bs = {"n": len(last), "n_boot": int(n_boot), "seed": int(seed), "wr_diff_ci95": (None, None), "kr_diff_ci95": (None, None), "kill_ratio": kr, "kr_zero_denom_resamples": 0, "pass_s3": False}
    wr_lo, kr_lo = bs["wr_diff_ci95"][0], bs["kr_diff_ci95"][0]
    skip = sum(int(r.get("train_skips", 0)) for r in valid); opps = sum(int(r.get("train_opportunities", 0)) for r in valid)
    skip_rate = skip / max(1, opps)
    starved = sum(1 for r in valid if r.get("replay_ready") and int(r.get("train_delta", 0)) == 0)
    gates = {"baseline_valid": bvalid, "valid_training_matches_1000": len(valid) >= int(valid_target),
             "anchor_last100_complete": bool(anc_complete),
             "win_rate_ci95_above_0": bool(anc_complete and wr_lo is not None and wr_lo > 0.0),
             "kill_ratio_ci95_above_0": bool(anc_complete and kr is not None and kr_lo is not None and kr_lo > 0.0),
             "alarms_first_500_zero": len(alarms_first_500) == 0,
             "training_not_starved": bool(skip_rate <= 0.20 and starved == 0), "run_integrity": bool(run_integrity)}
    return {"PASS": bool(all(gates.values())), "gates": gates, "valid_training_matches": len(valid), "aborted_n": aborted_n,
            "anchor_last100_complete": bool(anc_complete), "anchor_last100_global_matches": [r.get("global_match") for r in last], "anchor_last100_rows": last,
            "metrics": {"win_rate": wr, "kill_ratio": kr, "kill_ratio_reason": kr_reason,
                        "kills_per_match": (ko / len(last)) if last else None,
                        "theirs_kills_per_match": (kt / len(last)) if last else None,
                        "win_rate_anchor_all": summarize_slice(anchors)["win_rate"],
                        "kill_ratio_anchor_all": summarize_slice(anchors)["kill_ratio"],
                        "anchor_all_summary": summarize_slice(anchors), "trailing_valid_summary": summarize_slice(valid[-100:]),
                        "baseline_win_rate": baseline.get("win_rate") if baseline else None,
                        "baseline_kill_ratio": baseline.get("kill_ratio") if baseline else None},
            "bootstrap": bs, "train_skips": skip, "train_opportunities": opps, "train_skip_rate": skip_rate,
            "starved_valid_matches": starved, "alarms_first_500": alarms_first_500}
def emit_alarm_events(state, tracker, alarms_path, valid_n, window_id, status=None):
    seen = state.setdefault("alarm_seen", {})
    for name in ALARM_NAMES:
        fires = tracker.state[name]["fires"]; prev = seen.get(name, {"fires": 0, "cleared": 0})
        for f in fires[prev["fires"]:]:
            ev = {"event": "fire", "window_id": int(window_id), "valid_n": int(valid_n), "alarm": name,
                  "value": f["fired"], "threshold": f["fired"].get("threshold"),
                  "consequence": f["fired"].get("consequence"), "both_clearing_windows": None}
            append_fsync(alarms_path, ev); state["alarms_all"].append(ev)
            if valid_n <= 500: state["alarms_first_500"].append(ev)
        prev["fires"] = len(fires); cleared = [f for f in fires if f.get("cleared_by")]
        while prev["cleared"] < len(cleared):
            f = cleared[prev["cleared"]]
            ev = {"event": "clear", "window_id": int(window_id), "valid_n": int(valid_n), "alarm": name,
                  "consequence": ALARM_CONSEQUENCES[name], "clearing_windows": f["cleared_by"]}
            append_fsync(alarms_path, ev); state["alarms_all"].append(ev); prev["cleared"] += 1
        seen[name] = prev
    a3 = (status or {}).get("kills_or_rooms_collapse") or {}
    if a3.get("log_only") and a3.get("raw_triggered"):
        ev = {"event": "log_only", "window_id": int(window_id), "valid_n": int(valid_n), "alarm": "kills_or_rooms_collapse",
              "value": {k: v for k, v in a3.items() if k != "baseline"}, "consequence": "log_only_warmup"}
        append_fsync(alarms_path, ev); state["alarms_all"].append(ev)
def summarize_run(out_dir, write=False):
    out = os.path.abspath(out_dir); sp = os.path.join(out, "s3_summary.json"); fp = os.path.join(out, "s3_failure.json")
    with open(os.path.join(out, "run_config.json")) as fh: cfg = json.load(fh)
    with open(os.path.join(out, "runner_state.json")) as fh: st = json.load(fh)
    old = None
    if os.path.exists(sp):
        try:
            with open(sp) as fh: old = json.load(fh)
        except Exception: old = None
    baseline = load_baseline(cfg["baseline_path"], cfg["baseline_sha256"])
    matches, alarms = load_match_records(os.path.join(out, "matches.jsonl")), load_match_records(os.path.join(out, "alarms.jsonl"))
    st = copy.deepcopy(st); st["alarms_first_500"] = [e for e in alarms if e.get("event") == "fire" and int(e.get("valid_n", 9999)) <= 500]; st["alarms_all"] = list(alarms)
    pp = os.path.join(out, st["pool_path"]) if st.get("pool_path") else None; pool = {}
    if pp and os.path.exists(pp):
        with open(pp) as fh: pool = json.load(fh)
    partial = bool(old and old.get("partial")); err = old.get("error") if partial and old else None; fpath = old.get("failure_path") if partial and old else None
    if old is None and os.path.exists(fp):
        partial, fpath = True, fp
        try:
            with open(fp) as fh: f = json.load(fh); err = {"type": f.get("type"), "message": f.get("message")}
        except Exception: err = {"type": "Error", "message": "failure file present"}
    res = write_trainer_summary(out, cfg, st, matches, baseline, cfg["baseline_sha256"], cfg["baseline_path"], pool, partial=partial, error=None, write=False)
    if partial: res["partial"], res["error"], res["failure_path"], res["PASS"] = True, err, fpath, False
    res["recomputed"] = True
    if write: atomic_json(sp, res)
    return res
def _pool_summary(pool):
    if isinstance(pool, dict): return pool
    return {"members": {m.opp_id: {k: getattr(m, k) for k in ("kind", "path", "is_anchor", "active", "wins", "losses", "draws", "win_rate")} for m in pool.active_members()}, "anchor_share": pool.anchor_share, "total_matches": pool.total_matches, "last_snapshot_match": pool.last_snapshot_match, "history": pool.history}
def write_trainer_summary(out, cfg, st, matches, baseline, baseline_sha, baseline_path, pool, partial=False, error=None, started_at=None, write=True):
    integrity = True
    try:
        c = copy.deepcopy(cfg); ch = c.pop("config_hash", None)
        if canonical_hash(c) != ch or st.get("config_hash") != ch or st.get("baseline_sha256") != baseline_sha or file_sha256(baseline_path) != baseline_sha: integrity = False
        if int(st.get("valid_n", -1)) != sum(1 for r in matches if r.get("outcome") in VALID_OUTCOMES) or int(st.get("global_match", -1)) != len(matches) or int(st.get("eval_rows_n", -1)) != len(load_match_records(os.path.join(out, "eval_matches.jsonl"))): integrity = False
        seq = int(st.get("commit_seq", -1))
        if int(st.get("epsilon_index", -1)) != int(st.get("valid_n", -2)): integrity = False
        if (st.get("checkpoint_path") and os.path.basename(st["checkpoint_path"]) != f"s{seq:06d}.npz") or (st.get("pool_path") and os.path.basename(st["pool_path"]) != f"pool_s{seq:06d}.json"): integrity = False
        if st.get("checkpoint_path"):
            with np.load(os.path.join(out, st["checkpoint_path"])) as z:
                if int(z["meta"][4]) != int(st.get("train_steps", -1)): integrity = False
        if any((not os.path.exists(os.path.join(os.path.dirname(__file__), m)) or file_sha256(os.path.join(os.path.dirname(__file__), m)) != h) for m, h in cfg.get("code_sha256", {}).items()): integrity = False
        for f in ("matches.jsonl", "eval_matches.jsonl", "alarms.jsonl", "resume.jsonl", "run.log"):
            o, p = st.get("offsets", {}).get(f), os.path.join(out, f)
            if o is None or not os.path.exists(p): integrity = False; continue
            cur = off(p)
            if (cur["bytes"] < o["bytes"] or cur["lines"] < o["lines"]) if f == "run.log" else (cur != o): integrity = False
        if any((not os.path.exists(os.path.join(out, it["path"])) or file_sha256(os.path.join(out, it["path"])) != it["sha256"]) for it in st.get("transitions", [])): integrity = False
        if any(st.get(k) and (not os.path.exists(os.path.join(out, st[k])) or file_sha256(os.path.join(out, st[k])) != st[sk]) for k, sk in (("checkpoint_path", "checkpoint_sha256"), ("pool_path", "pool_sha256"))): integrity = False
    except Exception: integrity = False
    gate = s3_gate(matches, baseline, st.get("alarms_first_500", []), integrity, valid_target=cfg["matches_target"])
    arts = {n: file_sha256(os.path.join(out, n)) for n in ("run_config.json", "runner_state.json", "matches.jsonl", "eval_matches.jsonl", "alarms.jsonl", "resume.jsonl", "run.log") if os.path.exists(os.path.join(out, n))}
    if st.get("checkpoint_path"): arts["latest_checkpoint"] = st["checkpoint_sha256"]
    if st.get("pool_path"): arts["latest_pool"] = st["pool_sha256"]
    res = {"schema_version": cfg["schema_version"], "partial": bool(partial), "error": {"type": type(error).__name__, "message": str(error)} if error else None, "failure_path": None, "fault_injected": None, "config_hash": cfg["config_hash"], "config": {k: cfg[k] for k in ("gamma", "n_step", "r_kill", "pbrs", "rebind_misses", "replay_sampling", "alarms", "anchor_alternation") if k in cfg}, "git_commit": cfg["git_commit"], "pid": os.getpid(), "started_at": st.get("started_at") or started_at, "finished_at": now_iso(), "baseline": baseline, "baseline_sha256": baseline_sha, "baseline_path": baseline_path, "baseline_seq": st.get("baseline_seq", 0), "baseline_segments": st.get("baseline_segments", []), "PASS": bool(gate["PASS"] and not partial), **gate, "alarms_first_500": st.get("alarms_first_500", []), "alarms_all": st.get("alarms_all", []), "alarms_regression_windows": st.get("regression_windows", []), "alarms_unreportable_windows": st.get("unreportable_windows", []), "regression": bool(st.get("regression_windows") or st.get("regression_active")), "pool_state": _pool_summary(pool), "train_steps": int(st.get("train_steps", 0)), "eval_rows_n": int(st.get("eval_rows_n", 0)), "commit_seq": int(st.get("commit_seq", 0)), "resume_count": int(st.get("resume_count", 0)), "first_checkpoint_sha256": st.get("first_checkpoint_sha256"), "transition_sha256s": [it["sha256"] for it in st.get("transitions", [])], "artifact_sha256": arts}
    if error:
        fp = os.path.join(out, "s3_failure.json"); atomic_json(fp, {"type": type(error).__name__, "message": str(error), "ts": now_iso(), "valid_n": gate["valid_training_matches"], "commit_seq": st.get("commit_seq", 0)}); res["failure_path"] = fp
    if write: atomic_json(os.path.join(out, "s3_summary.json"), res)
    return res
