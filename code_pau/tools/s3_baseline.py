#!/usr/bin/env python3
"""S3 pre-training anchor-only baseline block (DECISIONS.md 2026-12-16T23:44Z §1/§7).

Frozen ScriptedLearner (scripted_learner_v1), eps=0, train=False, no replay/optimizer writes.
50 valid matches: balanced 25/25 scripted_anchor/s2_anchor and 25/25 learner slots 1/2, seeded.
Rows stream to eval_matches.jsonl (fsync); baseline.json is written atomically only at the end.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import time

from league import agent, league, metrics, reset, roll, slots
from tools import s0_measure as s0m
from tools.s2_measure import ScriptedLearner

SCHEMA_VERSION = 1
DEFAULT_S2_ANCHOR = os.path.expanduser("~/nf-p/pau86/results/s2_v8/checkpoints/s2_anchor.npz")


def canonical_hash(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build_schedule(n=50, seed=0):
    """Deterministic balanced schedule: n/2 each anchor and each learner slot, independently shuffled."""
    half = n // 2
    rng = random.Random(seed)
    anchors = ["scripted_anchor"] * half + ["s2_anchor"] * (n - half)
    slot_list = [1] * half + [2] * (n - half)
    rng.shuffle(anchors)
    rng.shuffle(slot_list)
    return [{"row": i + 1, "anchor_id": a, "learner_slot": sl}
            for i, (a, sl) in enumerate(zip(anchors, slot_list))]


class _SlotRng:
    """RNG shim for roll.run_match that returns the scheduled learner slot from slots.choose_slots."""
    def __init__(self, learner_slot):
        self.learner_slot = int(learner_slot)

    def choice(self, seq):
        if self.learner_slot not in seq:
            raise ValueError(f"scheduled slot {self.learner_slot} not in {seq}")
        return self.learner_slot


def baseline_config(n_matches, seed, anchor_path, anchor_sha, slots_sha, policy_info, git_commit, n_aborted=0):
    return {
        "schema_version": SCHEMA_VERSION, "kind": "s3_anchor_baseline", "n_baseline": int(n_matches),
        "seed": int(seed), "t_max": roll.T_MAX, "step_hz": roll.STEP_HZ, "eps": 0.0, "train": False,
        "replay": False, "anchors": ["scripted_anchor", "s2_anchor"],
        "scripted_anchor": {"kind": "scripted", "slots_sha256": slots_sha},
        "s2_anchor": {"kind": "snapshot", "path": anchor_path, "sha256": anchor_sha},
        "policy": policy_info, "aborted_attempts": int(n_aborted), "git_commit": git_commit,
    }


def summarize_rows(rows, n_matches, aborted_attempts, schedule):
    valid = [r for r in rows if r.get("outcome") in metrics.VALID_OUTCOMES]
    n = len(valid)
    wins = sum(1 for r in valid if r["outcome"] == "win")
    losses = sum(1 for r in valid if r["outcome"] == "loss")
    timeouts = sum(1 for r in valid if r["outcome"] == "timeout")
    ko = sum(int(r["kills_ours"]) for r in valid)
    kt = sum(int(r["kills_theirs"]) for r in valid)
    rooms = sum(int(r["room_transitions"]) for r in valid)
    net = sum(int(r["net_rooms"]) for r in valid)
    durs = [float(r["duration_s"]) for r in valid]
    out = {
        "N_baseline": int(n_matches), "valid_n": int(n), "aborted_attempts": int(aborted_attempts),
        "wins": wins, "losses": losses, "timeouts": timeouts,
        "win_rate": (wins / n) if n else None,
        "timeout_rate": (timeouts / n) if n else None,
        "kills_per_match": (ko / n) if n else None,
        "theirs_kills_per_match": (kt / n) if n else None,
        "kill_ratio": (ko / kt) if (n and kt > 0) else None,
        "rooms_per_match": (rooms / n) if n else None,
        "net_rooms_per_match": (net / n) if n else None,
        "median_match_length_s": float(statistics.median(durs)) if durs else None,
        "learner_slot_counts": {"1": sum(1 for r in valid if int(r["learner_slot"]) == 1),
                                "2": sum(1 for r in valid if int(r["learner_slot"]) == 2)},
        "anchor_counts": {a: sum(1 for r in valid if r.get("opp_id") == a)
                          for a in ("scripted_anchor", "s2_anchor")},
    }
    if n and kt == 0:
        out["kill_ratio_reason"] = "zero_opponent_kills"
    return out


def _atomic_json(path, obj):
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _append_fsync(path, rec):
    with open(path, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def run_baseline(out_dir, n_matches=50, seed=0, anchor_path=DEFAULT_S2_ANCHOR,
                 git_commit="unknown", run_one=None, initial_bindings_check=None):
    """Run the frozen anchor-only baseline into a fresh dir. run_one is injectable for tests."""
    os.makedirs(out_dir, exist_ok=True)
    rows_path = os.path.join(out_dir, "eval_matches.jsonl")
    base_path = os.path.join(out_dir, "baseline.json")
    cfg_path = os.path.join(out_dir, "run_config.json")
    if os.path.exists(rows_path) or os.path.exists(base_path) or os.path.exists(cfg_path):
        raise SystemExit(f"out dir {out_dir} is not empty (baseline needs a fresh dir)")
    if not os.path.exists(anchor_path):
        raise SystemExit(f"s2_anchor checkpoint missing: {anchor_path}")
    anchors = {
        "scripted_anchor": league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
        "s2_anchor": league.Opponent(opp_id="s2_anchor", kind="snapshot", path=anchor_path, is_anchor=True),
    }
    anchor_sha = file_sha256(anchor_path)
    slots_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "league", "slots.py")
    slots_sha = file_sha256(slots_path)
    schedule = build_schedule(n_matches, seed)
    learner = ScriptedLearner()
    policy_info = {**learner.info(), "weights_sha256": None}
    cfg = baseline_config(n_matches, seed, anchor_path, anchor_sha, slots_sha, policy_info, git_commit)
    config_hash = canonical_hash(cfg)
    _atomic_json(cfg_path, {**cfg, "config_hash": config_hash})

    live = run_one is None
    env = reset_sess = dispatcher = None
    policy = None
    if live:
        fs = s0m.TimedFrameStream(0)
        t0 = time.monotonic()
        while fs.frame is None and time.monotonic() - t0 < 3.0:
            time.sleep(0.02)
        env = roll.LiveMatchEnv(iid=0, frame_stream=fs, col_of={1: "yellow", 2: "orange"})
        dispatcher = slots.SlotDispatcher(env.pid, hold_ms=slots.HOLD_MS)
        reset_sess = reset.ResetSession(env.reset_env, expected_type_of={1: 155, 2: 244},
                                        col_of={1: "yellow", 2: "orange"})
        policy = agent.DoubleDQN.load(anchor_path)
    started = now_iso()
    rows, aborted, attempt = [], 0, 0
    try:
        while sum(1 for r in rows if r.get("outcome") in metrics.VALID_OUTCOMES) < n_matches:
            valid_n = sum(1 for r in rows if r.get("outcome") in metrics.VALID_OUTCOMES)
            item = schedule[valid_n]
            attempt += 1
            opp = anchors[item["anchor_id"]]
            rng = _SlotRng(item["learner_slot"])
            if run_one is not None:
                rec = run_one(learner=learner, opp=opp, opp_policy=(policy if opp.kind == "snapshot" else None),
                              rng=rng, item=item, attempt=attempt)
            else:
                rec = roll.run_match(env, reset_sess, dispatcher, attempt, learner, opp,
                                     opp_policy=(policy if opp.kind == "snapshot" else None),
                                     replay=None, rng=rng, mirror=False, train=False, eps=0.0,
                                     t_max=roll.T_MAX, step_hz=roll.STEP_HZ, batch_size=64)
            row = dict(rec)
            row.update({"eval_type": "baseline", "candidate_id": None, "prev_id": None,
                        "attempt": attempt, "valid_index": (valid_n + 1) if row.get("outcome") in metrics.VALID_OUTCOMES else None,
                        "config_hash": config_hash, "scheduled_anchor": item["anchor_id"],
                        "scheduled_learner_slot": item["learner_slot"]})
            rows.append(row)
            _append_fsync(rows_path, row)
            if row.get("outcome") not in metrics.VALID_OUTCOMES:
                aborted += 1
                print(f"BASELINE abort attempt={attempt} outcome={row.get('outcome')} retrying row={valid_n + 1}", flush=True)
            else:
                print(f"BASELINE [{valid_n + 1}/{n_matches}] {row.get('opp_id')} slot={row.get('learner_slot')} "
                      f"outcome={row.get('outcome')} dur={row.get('duration_s')}", flush=True)
    except Exception as exc:
        _atomic_json(os.path.join(out_dir, "baseline_failure.json"),
                     {"partial": True, "error": {"type": type(exc).__name__, "message": str(exc)},
                      "rows_written": len(rows), "aborted_attempts": aborted, "attempt": attempt,
                      "finished_at": now_iso()})
        raise
    finally:
        if live and dispatcher is not None:
            try: dispatcher.release_all()
            except Exception: pass
        if live and env is not None and env.fs is not None and hasattr(env.fs, "close"):
            try: env.fs.close()
            except Exception: pass

    summary = summarize_rows(rows, n_matches, aborted, schedule)
    rows_sha = file_sha256(rows_path)
    valid_ok = (summary["valid_n"] == n_matches and summary["kill_ratio"] is not None
                and summary["learner_slot_counts"].get("1") == n_matches // 2
                and summary["learner_slot_counts"].get("2") == n_matches - n_matches // 2
                and summary["anchor_counts"].get("scripted_anchor") == n_matches // 2
                and summary["anchor_counts"].get("s2_anchor") == n_matches - n_matches // 2)
    baseline = {
        "schema_version": SCHEMA_VERSION, "created_at": now_iso(), "started_at": started,
        "finished_at": now_iso(), "git_commit": git_commit,
        "pid": os.getpid(),
        **summary,
        "policy": policy_info,
        "anchors": {
            "scripted_anchor": {"kind": "scripted", "slots_sha256": slots_sha,
                                 "count": summary["anchor_counts"].get("scripted_anchor", 0)},
            "s2_anchor": {"kind": "snapshot", "path": anchor_path, "sha256": anchor_sha,
                          "count": summary["anchor_counts"].get("s2_anchor", 0)},
        },
        "seed": int(seed), "config_hash": config_hash, "config": cfg,
        "rows_file": "eval_matches.jsonl", "rows_sha256": rows_sha,
        "row_start_line": 1, "row_end_line": len(rows),
        "exit_rc": 0 if valid_ok else 1, "fault_injected": None,
    }
    _atomic_json(base_path, baseline)
    return {"baseline": baseline, "baseline_sha256": file_sha256(base_path), "rows_sha256": rows_sha,
            "valid_ok": valid_ok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--matches", type=int, default=50)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--s2-anchor", default=DEFAULT_S2_ANCHOR)
    ap.add_argument("--git-commit", default=os.environ.get("NID_GIT_COMMIT", "unknown"))
    a = ap.parse_args()
    if a.cmd == "run":
        res = run_baseline(a.out, n_matches=a.matches, seed=a.seed, anchor_path=a.s2_anchor, git_commit=a.git_commit)
        b = res["baseline"]
        print("BASELINE DONE", json.dumps({
            "N_baseline": b["N_baseline"], "valid_n": b["valid_n"], "aborted_attempts": b["aborted_attempts"],
            "wins": b["wins"], "losses": b["losses"], "timeouts": b["timeouts"],
            "win_rate": round(b["win_rate"], 4) if b["win_rate"] is not None else None,
            "kill_ratio": round(b["kill_ratio"], 4) if b["kill_ratio"] is not None else None,
            "kills_per_match": b["kills_per_match"], "theirs_kills_per_match": b["theirs_kills_per_match"],
            "rooms_per_match": b["rooms_per_match"], "net_rooms_per_match": b["net_rooms_per_match"],
            "learner_slot_counts": b["learner_slot_counts"], "anchor_counts": b["anchor_counts"],
            "baseline_sha256": res["baseline_sha256"], "rows_sha256": res["rows_sha256"],
        }), flush=True)
        raise SystemExit(0 if res["valid_ok"] else 1)


if __name__ == "__main__":
    main()


def run_anchor_segment(env, reset_sess, dispatcher, seed=0, episode_base=7000000,
                       anchor_path=DEFAULT_S2_ANCHOR, append_row=None, n_matches=50):
    """Mid-run S3 pool_collapse re-baseline segment: frozen ScriptedLearner, anchors only, eps=0, train=False."""
    from league import roll
    learner = ScriptedLearner()
    anchors = {
        "scripted_anchor": league.Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True),
        "s2_anchor": league.Opponent(opp_id="s2_anchor", kind="snapshot", path=anchor_path, is_anchor=True),
    }
    policy = agent.DoubleDQN.load(anchor_path)
    schedule = build_schedule(n_matches, seed)
    rows, aborted, attempt, valid = [], 0, 0, 0
    while valid < n_matches:
        item = schedule[valid]; attempt += 1; opp = anchors[item["anchor_id"]]
        rec = roll.run_match(env, reset_sess, dispatcher, episode_base + attempt, learner, opp,
                             opp_policy=(policy if opp.kind == "snapshot" else None), replay=None,
                             rng=_SlotRng(item["learner_slot"]), mirror=False, train=False, eps=0.0,
                             t_max=roll.T_MAX, step_hz=roll.STEP_HZ, batch_size=64)
        row = dict(rec)
        row.update({"eval_type": "baseline", "candidate_id": None, "prev_id": None, "attempt": attempt,
                    "valid_index": (valid + 1) if row.get("outcome") in metrics.VALID_OUTCOMES else None,
                    "scheduled_anchor": item["anchor_id"], "scheduled_learner_slot": item["learner_slot"]})
        if append_row: append_row(row)
        if row.get("outcome") in metrics.VALID_OUTCOMES: rows.append(row); valid += 1
        else: aborted += 1
    summ = summarize_rows(rows, n_matches, aborted, schedule)
    canon = "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows).encode()
    summ.update({"policy": {**learner.info(), "weights_sha256": None}, "rows_sha256": hashlib.sha256(canon).hexdigest(),
                 "attempts": attempt, "aborted_attempts": aborted,
                 "anchors": {"scripted_anchor": {"kind": "scripted", "slots_sha256": file_sha256(
                     os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "league", "slots.py"))},
                     "s2_anchor": {"kind": "snapshot", "path": anchor_path, "sha256": file_sha256(anchor_path)}}})
    return {"rows": rows, "summary": summ, "aborted_attempts": aborted, "attempts": attempt}
