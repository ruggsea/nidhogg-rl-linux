"""league/league.py - opponent pool, 25% anchors, PFSP (floor >= 0.05), dominant-snapshot retention.

Built per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f + d625ba3):
  * Pool starts with deterministic scripted baseline anchor (`slots.scripted_action`), plus an
    optional fixed S2 anchor snapshot (never evicted).
  * Sampling: `anchor_share` (default 0.25; 0.50 on pool-collapse alarm) goes uniformly to active
    anchors when non-anchors exist; remaining `1 - anchor_share` selects uniformly while total
    active pool < 5, then PFSP proportional to (1 - win_rate)^2 with explicit weight/mix floor
    >= 0.05 so beaten or cyclic opponents are never abandoned.
  * Snapshot cadence: every 200..400 matches (`snapshot_every`, default 250).
  * Candidate eval over K=20 matches vs nearest active predecessor S_prev:
      - wins <= 1/20 (loses > 95%): discard S_new;
      - 2..18/20: keep S_new and keep S_prev;
      - wins >= 19/20 (> 95%): keep S_new and evict S_prev (unless S_prev is an anchor).
"""
from __future__ import annotations

import json
import os
import random
from dataclasses import asdict, dataclass

PFSP_FLOOR = 0.05
from league import slots as _slots

DEFAULT_ANCHOR_SHARE = 0.25


def potential_cont(room_idx, me_pos, dir_val, done=False, outcome=None):
    """Bounded C0 intra-room PBRS potential; Phi(timeout)=Phi(s_T), Phi(win/loss/aborted)=0.0."""
    if done and outcome != "timeout":
        return 0.0
    if room_idx not in _slots.ROOM_BASE_D or room_idx == 33:
        return 0.0
    p = max(0.0, min(1.0, float(me_pos)))
    return 0.15 * (float(_slots.arena_d(room_idx, dir_val)) + (p - 0.5))


def pbrs_cont_reward(room_prev, pos_prev, room_next, pos_next, dir_val, done=False, outcome=None, gamma=0.999):
    """Compute gamma * Phi_cont(s') - Phi_cont(s); preserves potential on timeout truncation."""
    phi_p = potential_cont(room_prev, pos_prev, dir_val, done=False)
    phi_n = potential_cont(room_next, pos_next, dir_val, done=done, outcome=outcome)
    return gamma * phi_n - phi_p
EVAL_MATCHES = 20
EVICT_WIN_MIN = 19
REJECT_WIN_MAX = 1
MIN_POOL_FOR_PFSP = 5


@dataclass
class Opponent:
    opp_id: str
    kind: str                 # "scripted" | "snapshot"
    path: str | None = None
    is_anchor: bool = False
    active: bool = True
    created_match: int = 0
    wins: int = 0
    losses: int = 0
    draws: int = 0
    win_rate: float = 0.5     # EMA from learner's perspective vs this opponent


def pfsp_probabilities(win_rates, floor=PFSP_FLOOR):
    """Compute PFSP distribution proportional to (1 - wr)^2 with weight & uniform mix floor >= 0.05."""
    n = len(win_rates)
    if n == 0:
        return []
    if n == 1:
        return [1.0]
    weights = [max((1.0 - max(0.0, min(1.0, float(wr)))) ** 2, floor) for wr in win_rates]
    w_sum = sum(weights)
    probs = [(1.0 - floor) * (w / w_sum) + floor / n for w in weights]
    total = sum(probs)
    return [p / total for p in probs]


class LeaguePool:
    """Self-play opponent pool with anchors, PFSP sampling, and dominant-snapshot eviction."""

    def __init__(self, anchor_share=DEFAULT_ANCHOR_SHARE, snapshot_every=250, ema_alpha=0.10):
        if not (0.0 <= float(anchor_share) <= 1.0):
            raise ValueError(f"anchor_share must be in [0.0, 1.0], got {anchor_share}")
        if not (200 <= snapshot_every <= 400):
            raise ValueError(f"snapshot_every must be in [200, 400], got {snapshot_every}")
        self.anchor_share = float(anchor_share)
        self.snapshot_every = int(snapshot_every)
        self.ema_alpha = float(ema_alpha)
        self.total_matches = 0
        self.last_snapshot_match = 0
        self.anchor_cursor = 0
        self.members: dict[str, Opponent] = {}
        self.history: list[dict] = []
        self._order: list[str] = []
        self.add_member(Opponent(opp_id="scripted_anchor", kind="scripted", is_anchor=True, created_match=0))

    def add_member(self, opp: Opponent):
        self.members[opp.opp_id] = opp
        if opp.opp_id not in self._order:
            self._order.append(opp.opp_id)
        return opp

    def register_s2_anchor(self, opp_id="s2_anchor", path=None, created_match=0):
        return self.add_member(
            Opponent(opp_id=opp_id, kind="snapshot", path=path, is_anchor=True, created_match=created_match)
        )

    def active_members(self):
        return [self.members[oid] for oid in self._order if self.members[oid].active]

    def active_anchors(self):
        return [m for m in self.active_members() if m.is_anchor]

    def active_non_anchors(self):
        return [m for m in self.active_members() if not m.is_anchor]

    def nearest_predecessor(self):
        """Return most recent active non-anchor snapshot, else most recent active anchor."""
        non_anc = self.active_non_anchors()
        if non_anc:
            return non_anc[-1]
        anc = self.active_anchors()
        return anc[-1] if anc else None

    def should_snapshot(self):
        return (self.total_matches - self.last_snapshot_match) >= self.snapshot_every

    def sampling_distribution(self):
        """Return (opponents, probabilities) matching anchor_share + uniform(<5)/PFSP(>=5)."""
        active = self.active_members()
        anchors = [m for m in active if m.is_anchor]
        non_anchors = [m for m in active if not m.is_anchor]
        if not non_anchors:
            p = 1.0 / len(anchors)
            return anchors, [p] * len(anchors)

        use_pfsp = len(active) >= MIN_POOL_FOR_PFSP
        if use_pfsp:
            na_probs = pfsp_probabilities([m.win_rate for m in non_anchors], floor=PFSP_FLOOR)
        else:
            na_probs = [1.0 / len(non_anchors)] * len(non_anchors)

        anc_probs = [self.anchor_share / len(anchors)] * len(anchors)
        na_scaled = [(1.0 - self.anchor_share) * p for p in na_probs]
        return anchors + non_anchors, anc_probs + na_scaled

    def sample_opponent(self, rng=None):
        """Sample an active opponent: anchor_share alternating 50/50 across anchors + uniform/PFSP."""
        r = rng if rng is not None else random
        active = self.active_members()
        anchors = [m for m in active if m.is_anchor]
        non_anchors = [m for m in active if not m.is_anchor]
        if not non_anchors or r.random() < self.anchor_share:
            opp = anchors[self.anchor_cursor % len(anchors)]
            self.anchor_cursor += 1
            return opp
        if len(active) >= MIN_POOL_FOR_PFSP:
            na_probs = pfsp_probabilities([m.win_rate for m in non_anchors], floor=PFSP_FLOOR)
        else:
            na_probs = [1.0 / len(non_anchors)] * len(non_anchors)
        return r.choices(non_anchors, weights=na_probs, k=1)[0]

    def record_match(self, opp_id, outcome):
        """Update total_matches and opponent win/loss/timeout stats (learner perspective)."""
        if outcome not in ("win", "loss", "draw", "timeout"):
            raise ValueError(f"invalid outcome: {outcome}")
        self.total_matches += 1
        opp = self.members[opp_id]
        if outcome == "win":
            opp.wins += 1
            score = 1.0
        elif outcome == "loss":
            opp.losses += 1
            score = 0.0
        elif outcome == "timeout":
            opp.draws += 1
            score = 0.0
        else:
            opp.draws += 1
            score = 0.5
        n_games = opp.wins + opp.losses + opp.draws
        if n_games == 1:
            opp.win_rate = score
        else:
            opp.win_rate = (1.0 - self.ema_alpha) * opp.win_rate + self.ema_alpha * score

    def evaluate_candidate(self, cand_id, cand_path, eval_wins, eval_games=EVAL_MATCHES, prev_id=None):
        """Apply K=20 candidate retention/eviction rule against nearest active predecessor."""
        if eval_games != EVAL_MATCHES:
            raise ValueError(f"candidate evaluation requires K={EVAL_MATCHES} matches, got {eval_games}")
        if not (0 <= eval_wins <= eval_games):
            raise ValueError(f"invalid eval_wins={eval_wins} for eval_games={eval_games}")

        prev = self.members[prev_id] if prev_id is not None else self.nearest_predecessor()
        self.last_snapshot_match = self.total_matches
        evicted_id = None

        if eval_wins <= REJECT_WIN_MAX:
            decision = "discard"
        else:
            self.add_member(
                Opponent(opp_id=cand_id, kind="snapshot", path=cand_path, is_anchor=False, created_match=self.total_matches)
            )
            if eval_wins >= EVICT_WIN_MIN and prev is not None and not prev.is_anchor:
                prev.active = False
                evicted_id = prev.opp_id
                decision = "keep_evict_prev"
            else:
                decision = "keep_both"

        event = {
            "match": self.total_matches,
            "cand_id": cand_id,
            "prev_id": prev.opp_id if prev else None,
            "eval_wins": eval_wins,
            "eval_games": eval_games,
            "decision": decision,
            "evicted_id": evicted_id,
        }
        self.history.append(event)
        return event

    def save(self, path):
        data = {
            "anchor_share": self.anchor_share,
            "snapshot_every": self.snapshot_every,
            "ema_alpha": self.ema_alpha,
            "total_matches": self.total_matches,
            "last_snapshot_match": self.last_snapshot_match,
            "anchor_cursor": self.anchor_cursor,
            "order": self._order,
            "members": {oid: asdict(m) for oid, m in self.members.items()},
            "history": self.history,
        }
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w") as fh:
            json.dump(data, fh, indent=2); fh.flush(); os.fsync(fh.fileno())
        os.replace(tmp, path)

    @classmethod
    def load(cls, path):
        with open(path) as fh:
            data = json.load(fh)
        obj = cls(
            anchor_share=data["anchor_share"],
            snapshot_every=data["snapshot_every"],
            ema_alpha=data["ema_alpha"],
        )
        obj.total_matches = int(data["total_matches"])
        obj.last_snapshot_match = int(data["last_snapshot_match"])
        obj.anchor_cursor = int(data.get("anchor_cursor", 0))
        obj._order = list(data["order"])
        obj.members = {oid: Opponent(**m) for oid, m in data["members"].items()}
        obj.history = list(data["history"])
        return obj
