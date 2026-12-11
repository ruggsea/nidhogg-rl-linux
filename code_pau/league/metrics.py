"""league/metrics.py - primary/secondary metrics, S3 bootstrap CIs, and 4 pathology alarms.

Built per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f + d625ba3 + 0124e1d):
  * Primary: match win rate against the anchor set over the last 100 anchor matches.
  * Secondary: kills/match, kill ratio (ours/theirs), net rooms/match, median match length.
  * 4 trailing-100-match pathology alarms computed from event logs (with two-window clearing):
      1. timeouts: > 30% of trailing 100 matches end in runner timeout
      2. mutual_pacifism: >= 10% of timed-out matches in window have 0 kills and 0 transitions
      3. kills_or_rooms_collapse (anchor-only, >= 50 anchor matches): anchor win rate >= S2
         baseline AND kills/match or room transitions/match down > 30% vs S2 baseline
      4. pool_collapse: one opponent > 60% of trailing 100 matches
"""
from __future__ import annotations

import copy
import json
import os
import statistics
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


def append_match_record(path, rec):
    """Stream one match record as a flushed JSONL line."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
        fh.flush()


def load_match_records(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def summarize_slice(records):
    """Summarize outcomes, kills, rooms, and median duration over a list of valid match dicts."""
    n = len(records)
    if n == 0:
        return {
            "n": 0, "wins": 0, "losses": 0, "timeouts": 0, "win_rate": None, "timeout_rate": None,
            "kills_per_match": None, "theirs_kills_per_match": None, "kill_ratio": None,
            "net_rooms_per_match": None, "rooms_per_match": None, "median_match_length_s": None,
        }
    wins = sum(1 for r in records if r["outcome"] == "win")
    losses = sum(1 for r in records if r["outcome"] == "loss")
    timeouts = sum(1 for r in records if r["outcome"] == "timeout")
    k_ours = sum(int(r["kills_ours"]) for r in records)
    k_theirs = sum(int(r["kills_theirs"]) for r in records)
    rooms = sum(int(r["room_transitions"]) for r in records)
    net_r = sum(int(r["net_rooms"]) for r in records)
    durs = [float(r["duration_s"]) for r in records]
    return {
        "n": n, "wins": wins, "losses": losses, "timeouts": timeouts,
        "win_rate": round(wins / n, 4),
        "timeout_rate": round(timeouts / n, 4),
        "kills_per_match": round(k_ours / n, 4),
        "theirs_kills_per_match": round(k_theirs / n, 4),
        "kill_ratio": round(k_ours / k_theirs, 4) if k_theirs > 0 else None,
        "net_rooms_per_match": round(net_r / n, 4),
        "rooms_per_match": round(rooms / n, 4),
        "median_match_length_s": round(float(statistics.median(durs)), 2),
    }


def compute_metrics(records, anchor_window=100, window=100):
    """Compute primary (trailing-100 anchor win rate) and secondary match metrics."""
    valid = [r for r in records if r.get("outcome") in VALID_OUTCOMES]
    aborted = sum(1 for r in records if r.get("outcome") not in VALID_OUTCOMES)
    anchors = [r for r in valid if r.get("is_anchor")][-anchor_window:]
    trail = valid[-window:]
    anc_sum = summarize_slice(anchors)
    all_sum = summarize_slice(trail)
    return {
        "total_valid": len(valid),
        "aborted_n": aborted,
        "primary_anchor_win_rate": anc_sum["win_rate"],
        "anchor_summary": anc_sum,
        "trailing_summary": all_sum,
    }


def bootstrap_s3_ci(anchor_records, baseline_wr, baseline_kr, n_boot=10000, seed=0):
    """Bootstrap 95% CI over anchor matches for (win_rate - baseline) and (kill_ratio - baseline)."""
    valid = [r for r in anchor_records if r.get("outcome") in VALID_OUTCOMES]
    n = len(valid)
    if n == 0:
        raise ValueError("no valid anchor records for bootstrap")
    wins = np.array([1.0 if r["outcome"] == "win" else 0.0 for r in valid], dtype=np.float64)
    ko = np.array([float(r["kills_ours"]) for r in valid], dtype=np.float64)
    kt = np.array([float(r["kills_theirs"]) for r in valid], dtype=np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(int(n_boot), n))
    wr_diff = wins[idx].mean(axis=1) - float(baseline_wr)
    kt_sum = kt[idx].sum(axis=1)
    ko_sum = ko[idx].sum(axis=1)
    if kt.sum() == 0:
        raise ValueError("sample has zero opponent kills; cannot compute kill_ratio")
    kr_boot = np.where(kt_sum > 0, ko_sum / np.maximum(kt_sum, 1.0), np.where(ko_sum > 0, np.inf, 0.0))
    kr_diff = np.sort(kr_boot - float(baseline_kr))
    wr_ci = (round(float(np.percentile(wr_diff, 2.5)), 4), round(float(np.percentile(wr_diff, 97.5)), 4))
    if np.isfinite(kr_diff).all():
        kr_ci = (round(float(np.percentile(kr_diff, 2.5)), 4), round(float(np.percentile(kr_diff, 97.5)), 4))
    else:
        lo_i, hi_i = int(0.025 * (len(kr_diff) - 1)), int(0.975 * (len(kr_diff) - 1))
        kr_ci = (round(float(kr_diff[lo_i]), 4), round(float(kr_diff[hi_i]), 4))
    return {
        "n": n, "n_boot": int(n_boot),
        "wr_diff_ci95": wr_ci, "kr_diff_ci95": kr_ci,
        "pass_s3": bool(wr_ci[0] > 0.0 and kr_ci[0] > 0.0),
    }


def evaluate_alarms(records, baseline=None, window=100, min_anchor_n=50):
    """Evaluate all 4 pathology alarms on trailing `window` valid matches and anchor subset."""
    valid = [r for r in records if r.get("outcome") in VALID_OUTCOMES]
    win = valid[-window:]
    anc = [r for r in valid if r.get("is_anchor")][-window:]

    # 1) Timeouts > 30% of trailing 100
    to_matches = [r for r in win if r["outcome"] == "timeout"]
    to_rate = (len(to_matches) / len(win)) if win else 0.0
    t_trig = (len(win) >= window) and (to_rate > 0.30)

    # 2) Mutual pacifism >= 10% of timed-out matches in window have 0 kills and 0 room transitions
    pacifist = [r for r in to_matches if r["kills_ours"] == 0 and r["kills_theirs"] == 0 and r["room_transitions"] == 0]
    pac_rate = (len(pacifist) / len(to_matches)) if to_matches else 0.0
    p_trig = (len(win) >= window) and (len(to_matches) > 0) and (pac_rate >= 0.10)

    # 3) Anchor-only kills/rooms collapse (> 30% drop while win rate >= S2 anchor baseline, >= 50 anchors)
    a_sum = summarize_slice(anc)
    c_trig = False
    if baseline is not None and len(anc) >= min_anchor_n:
        wr_ok = a_sum["win_rate"] >= float(baseline["win_rate"])
        k_drop = a_sum["kills_per_match"] < 0.70 * float(baseline["kills_per_match"])
        r_drop = a_sum["rooms_per_match"] < 0.70 * float(baseline["rooms_per_match"])
        c_trig = bool(wr_ok and (k_drop or r_drop))

    # 4) Pool collapse: one opponent > 60% of trailing 100
    counts = Counter(r["opp_id"] for r in win)
    top_opp, top_cnt = counts.most_common(1)[0] if counts else (None, 0)
    top_frac = (top_cnt / len(win)) if win else 0.0
    pool_trig = (len(win) >= window) and (top_frac > 0.60)

    return {
        "timeouts": {
            "triggered": t_trig, "window_n": len(win), "rate": round(to_rate, 4),
            "threshold": 0.30, "consequence": ALARM_CONSEQUENCES["timeouts"],
        },
        "mutual_pacifism": {
            "triggered": p_trig, "window_n": len(win), "timeout_n": len(to_matches),
            "pacifist_n": len(pacifist), "rate": round(pac_rate, 4),
            "threshold": 0.10, "consequence": ALARM_CONSEQUENCES["mutual_pacifism"],
        },
        "kills_or_rooms_collapse": {
            "triggered": c_trig, "anchor_n": len(anc), "anchor_win_rate": a_sum["win_rate"],
            "anchor_kills_per_match": a_sum["kills_per_match"], "anchor_rooms_per_match": a_sum["rooms_per_match"],
            "baseline": baseline, "consequence": ALARM_CONSEQUENCES["kills_or_rooms_collapse"],
        },
        "pool_collapse": {
            "triggered": pool_trig, "window_n": len(win), "top_opp": top_opp,
            "top_frac": round(top_frac, 4), "threshold": 0.60, "consequence": ALARM_CONSEQUENCES["pool_collapse"],
        },
    }


class AlarmTracker:
    """Tracks the 4 pathology alarms with strict two-consecutive-clean-window clearing."""

    def __init__(self, baseline=None, window=100, min_anchor_n=50):
        self.baseline = baseline
        self.window = int(window)
        self.min_anchor_n = int(min_anchor_n)
        self.state = {
            name: {"active": False, "clean_streak": 0, "pending_clears": [], "fires": []}
            for name in ALARM_NAMES
        }

    def update(self, window_id, records):
        ev = evaluate_alarms(records, baseline=self.baseline, window=self.window, min_anchor_n=self.min_anchor_n)
        for name in ALARM_NAMES:
            st = self.state[name]
            info = ev[name]
            snap = {"window_id": window_id, **{k: v for k, v in info.items() if k != "baseline"}}
            if info["triggered"]:
                if not st["active"]:
                    st["active"] = True
                    st["fires"].append({"fired": snap, "cleared_by": None})
                st["clean_streak"] = 0
                st["pending_clears"].clear()
            elif st["active"]:
                st["clean_streak"] += 1
                st["pending_clears"].append(snap)
                if st["clean_streak"] >= 2:
                    st["active"] = False
                    st["fires"][-1]["cleared_by"] = list(st["pending_clears"][-2:])
                    st["pending_clears"].clear()
        return {name: {"active": self.state[name]["active"], **ev[name]} for name in ALARM_NAMES}

    def any_active(self):
        return any(self.state[name]["active"] for name in ALARM_NAMES)

    def to_dict(self):
        return {"window": self.window, "min_anchor_n": self.min_anchor_n,
                "baseline": copy.deepcopy(self.baseline), "state": copy.deepcopy(self.state)}

    @classmethod
    def from_dict(cls, data):
        obj = cls(baseline=copy.deepcopy(data.get("baseline")), window=data.get("window", 100),
                  min_anchor_n=data.get("min_anchor_n", 50))
        obj.state = copy.deepcopy(data["state"])
        return obj
