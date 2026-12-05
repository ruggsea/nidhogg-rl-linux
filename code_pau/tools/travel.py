#!/usr/bin/env python3
"""Travel as PATH LENGTH over valid samples, not as a range (critic 2026-12-05T08:2xZ).

A range counts one teleport as travel: on `results/runs/20261205-051642-p2303084/episodes.jsonl`
row `g4i1r1` the probe's range read 1,566 px while every one of its 1,046 bridge samples sat on
x=1262. The path length between consecutive valid samples does not, and it is what "did the
fighter move" has to mean.

Fixed definitions, so any row's number can be re-derived by anyone:
  * a sample is valid when it passes the `valid_x` sentinel rule (no None, nothing at or beyond
    +-3000, not the me~-1 sentinel, not the dead me~0 read) AND lies inside the arena band
    0..1943 px (`docs/PROVEN.md:73`, `nidstate.py:598` - the Linux castle room width);
  * `path_px` = the sum of |dx| between consecutive valid samples, EXCLUDING any single step
    larger than JUMP_PX. 40 px per sample is 1,920 px/s at the measured 48 Hz: a teleport or a
    respawn, not a walk (a held movement key measures ~115 px/s = 2.4 px/sample);
  * every excluded step is counted in `n_step_jump`, and the largest raw step is reported as
    `max_step`, so a jump is named instead of hidden inside the total.

`range_px` is kept beside `path_px` as the diagnostic: a range far above the path with
`n_step_jump >= 1` is the jump signature.
"""

ARENA_X_MIN = 0.0
ARENA_X_MAX = 1943.0
JUMP_PX = 40.0
MAX_ABS_X = 3000.0


def valid_x(x):
    """i1_fighter_identity.valid_x sentinels, plus the arena band."""
    try:
        if x is None:
            return False
        v = float(x)
        if abs(v) >= MAX_ABS_X:
            return False
        if abs(v + 1.0) < 0.51:      # me ~ -1 invalid
            return False
        if abs(v) < 5.0:             # me ~ 0 dead / unbound read
            return False
        return ARENA_X_MIN <= v <= ARENA_X_MAX
    except (TypeError, ValueError):
        return False


def path(xs, jump_px=JUMP_PX):
    """{'path_px', 'n_step_jump', 'max_step', 'n_valid', 'n_rejected', 'n_steps'} for one watch."""
    out = {"path_px": 0.0, "n_step_jump": 0, "max_step": 0.0,
           "n_valid": 0, "n_rejected": 0, "n_steps": 0}
    prev = None
    for x in xs or []:
        if not valid_x(x):
            out["n_rejected"] += 1
            continue
        v = float(x)
        out["n_valid"] += 1
        if prev is not None:
            step = abs(v - prev)
            out["n_steps"] += 1
            if step > out["max_step"]:
                out["max_step"] = step
            if step > jump_px:
                out["n_step_jump"] += 1
            else:
                out["path_px"] += step
        prev = v
    out["path_px"] = round(out["path_px"], 1)
    out["max_step"] = round(out["max_step"], 1)
    return out


def capped(xs, cap=1200):
    """(values, stride) with at most `cap` values; `stride` = how many samples each value stands for.

    Used to persist the watch with each row. A stride above 1 makes a path recomputed from the file
    a LOWER bound, because consecutive stored values are farther apart in time, so more of their
    steps can look like jumps.
    """
    n = len(xs or [])
    if n <= cap:
        return {"values": [round(float(x), 1) for x in (xs or [])], "stride": 1}
    k = int(-(-n // cap))
    return {"values": [round(float(x), 1) for x in (xs or [])[::k]], "stride": k}
