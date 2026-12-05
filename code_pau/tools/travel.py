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


def actor_ok(probe_id, measured_id, consistent):
    """Is the probed track the fighter the press test measured? (critic FINAL 2026-12-05T08:4xZ)

    Returns (ok, why). `consistent` alone cannot answer this: it compares `me_id` with
    `probe_me_id`, i.e. the probe with itself, and it returned True on every row of
    `20261205-065611` - including the three whose probe id (102833, 102698, 102833) differs from
    the press-measured id (103346, 104158, 104161) while their path read 1,889 px, the width of
    the arena, on records the census named as non-fighters.
    """
    if probe_id is None:
        return False, "no probe id"
    if measured_id is None:
        return False, "no press-measured id"
    if probe_id != measured_id:
        return False, "probe id %s != press-measured id %s" % (probe_id, measured_id)
    if consistent is not True:
        return False, "ids agree but consistent=%r" % (consistent,)
    return True, "probe id %s == press-measured id %s, consistent" % (probe_id, measured_id)


def span(xs):
    """The diagnostic range over VALID samples only: a dead or garbage read must not become a row's range.

    Measured 2026-12-05T10:5xZ, run `20261205-093329` row `g2i1r3`: the watch ended `..., 1258.0, 0.0,
    7.212844466726573e+22` and the row published `id_me_span` 7.21e22, while its own path had already
    rejected both samples (`valid_x` refuses the dead band and anything at or beyond +-3000). The path
    was untouched - both steps were over JUMP_PX and counted as jumps - so this changes no travel number
    and no label; it stops an unreadable sample from being published as the row's range.
    """
    v = [float(x) for x in (xs or []) if valid_x(x)]
    return (max(v) - min(v)) if v else None


def capped(xs, cap=4000):
    """(values, stride) with at most `cap` values; `stride` = how many samples each value stands for.

    Used to persist the watch with each row. A stride above 1 makes a path recomputed from the file
    a LOWER bound, because consecutive stored values are farther apart in time, so more of their
    steps can look like jumps.

    THE CAP IS SET SO THAT A WHOLE SOAK EPISODE IS STORED AT STRIDE 1. Measured 2026-12-05T10:4xZ on
    run `20261205-093329`, whose rows carry `n_valid` 1705-2170 and were written at stride 2 and cap
    1200: recomputing the frozen rule from the stored array gave 218.1 px for `g0i0r1` against the
    row's `path_px` 258.0, 357.2 vs 418.2, 279.1 vs 296.9, 84.0 vs 137.0 - the file understated
    every episode whose actor reversed direction, so a row sitting just above the 150 px bar (say a
    true 160) would have been re-judged as not-live from its own persisted inputs. The two rows
    whose actor moved monotonically matched exactly (753.0 vs 753.0, 237.4 vs 237.4), which is what
    made the defect look like a coincidence rather than a stride. At 4000 the observed episode
    lengths (>2200 samples for a 45 s window) fit whole; a longer one still says its stride.
    """
    n = len(xs or [])
    if n <= cap:
        return {"values": [round(float(x), 1) for x in (xs or [])], "stride": 1}
    k = int(-(-n // cap))
    return {"values": [round(float(x), 1) for x in (xs or [])[::k]], "stride": k}
