#!/usr/bin/env python3
"""Does a row's fitness follow from the watch the row persisted? Measured answer: no, not yet.

WHAT THIS IS. A re-derivation of the trainer's fitness (`HEAD code_pau/train_win.py:2596-2650`) from
`arrays.jsonl` (the episode's `me_x`/`them_x` at stride 1) alone:
    progress = ((best_me - start_me) - (best_them - worst_them)) / 100
    advance  = (mean_me - start_me) / 100        conceded = (start_them - worst_them) / 100
    pushed   = (best_them - start_them) / 100    closeness = max(0, 1 - min_abs_dx / 200)
    fitness  = 60*rounds_won - 30*rounds_lost + clip(progress,-5,5) + clip(2*advance - 4*conceded
               + 12*pushed + closeness, -12, 12)

WHAT IT MEASURED (2026-12-05T19:5xZ, run `20261205-173858-p4056808`, 8 rows with a stored watch and a
fitness):

- **1 of 8 re-derives exactly** (`g1i1r3` 10.191 vs 10.191); the other seven miss by 1.2 to 26.4.
- The trainer's own both-fighters-jump reset rule (`train_win.py:2304-2309`, `SPAWN_JUMP` 90) was tested
  and moves two rows by under 0.3, so **it is not the explanation**.
- **The arrays are not the series the terms were summed from.** `arrays.jsonl` holds a filtered series
  (`n_dropped_them` 40 on `g1i0r1`, 13 on `g1i0r2`) while the loop's `real_samples` counts the unfiltered
  ones; and the reference point the stored fitness implies is the array's MAX `them_x` (565 on `g1i0r1`),
  not its first sample (205). With `start_them = 205` the terms give territory +44.8, clipped to +12, so
  fitness ~ +10.7; the stored -14.744 needs territory at or below -12, which `start_them = 565` gives.
- **What does re-derive:** `path_px` (`code_pau/tools/rederive_path.py`, 11 of 11 rows to 0.5 px,
  exit 0), the `live` decision that follows from the 150 px floor, and the range `id_me_span`
  (`g1i0r1`: row 307.97 against the array's 803 - 495 = 308).

WHAT THAT MEANS. `path_px` and `live` are checkable against the artefact; the fitness is not. Do NOT use
this script to accept or reject a row: a non-zero residual is evidence that `arrays.jsonl` is
insufficient, not that the row is wrong. The fix is small - write the term dict into the row (or persist
`start_me`, `start_them`, `sum_me`, `real_samples`, `min_abs_dx` and the sample indices the terms used)
and to store the same series the terms were summed from; then fitness becomes checkable and this script
becomes a validator.

    ~/nf-p/venv/bin/python3 code_pau/tools/fitness_rederive.py [<run_dir>]
"""
from __future__ import annotations

import glob
import json
import os
import sys

FARM = os.path.expanduser("~/nf-p/pau86")
ROUND_WIN, ROUND_LOSS = 60.0, 30.0
SPAWN_JUMP = 90.0    # train_win.py:130 - the trainer's own both-fighters-jump reset threshold


def terms(me, them, rounds_won=0, rounds_lost=0, resets=0):
    """The trainer's terms.

    `resets` = SPAWN_JUMP: the trainer's own reset rule (`train_win.py:2304-2309`) - when BOTH fighters
    jump more than SPAWN_JUMP between two samples the reference points (`start_me`, `start_them`,
    `best_me`, `worst_them`) restart at the current sample, while `sum_me`/`real_samples` keep running
    across the reset. Pass 0.0 to ignore the rule (that was the first version of this script, and it
    matched 1 of 8 rows).
    """
    start_me = start_them = best_me = worst_them = best_them = None
    total = 0.0
    min_abs_dx = None
    seen = 0
    for i, (x1, x2) in enumerate(zip(me, them)):
        if start_me is None:
            start_me, start_them, best_me, worst_them, best_them = x1, x2, x1, x2, x2
        best_me = max(best_me, x1)
        worst_them = min(worst_them, x2)
        best_them = max(best_them, x2)
        total += x1
        seen += 1
        d = abs(x2 - x1)
        min_abs_dx = d if min_abs_dx is None else min(min_abs_dx, d)
        if resets and i and abs(x1 - me[i - 1]) > resets and abs(x2 - them[i - 1]) > resets:
            start_me, start_them, best_me, worst_them, best_them = x1, x2, x1, x2, x2
    mean_me = total / max(1, seen)
    progress = ((best_me - start_me) - (best_them - worst_them)) / 100.0
    advance = (mean_me - start_me) / 100.0
    conceded = (start_them - worst_them) / 100.0
    pushed = (best_them - start_them) / 100.0
    closeness = max(0.0, 1.0 - min_abs_dx / 200.0)
    territory = 2 * advance - 4 * conceded + 12 * pushed + closeness
    fit = (ROUND_WIN * rounds_won - ROUND_LOSS * rounds_lost
           + max(-5.0, min(5.0, progress)) + max(-12.0, min(12.0, territory)))
    return {"resets_seen": resets, "start_me": start_me, "best_me": best_me,
            "prog": progress, "terr": territory, "fit": fit}


def main(argv) -> int:
    run = argv[1] if len(argv) > 1 else sorted(glob.glob(FARM + "/results/runs/*"), key=os.path.getmtime)[-1]
    rows = {}
    ep = os.path.join(run, "episodes.jsonl")
    for line in open(ep):
        if line.strip():
            r = json.loads(line)
            rows[r.get("tag")] = r
    arrs = {}
    ap = os.path.join(run, "arrays.jsonl")
    if os.path.exists(ap):
        for line in open(ap):
            if line.strip():
                a = json.loads(line)
                arrs[a["tag"]] = a
    print("run:", os.path.basename(run), "rows:", len(rows), "stored watches:", len(arrs))
    print("%-8s %9s %10s %8s  %s" % ("tag", "fitness", "rederived", "residual", "terms"))
    exact = total = 0
    for tag, a in arrs.items():
        r = rows.get(tag)
        if not r or r.get("fitness") is None:
            continue
        t = terms(a["me_x"], a["them_x"], r.get("rounds_won", 0), r.get("rounds_lost", 0),
                  resets=SPAWN_JUMP)
        total += 1
        exact += abs(t["fit"] - r["fitness"]) <= 0.0005
        print("%-8s %9s %10.3f %8.3f  prog=%.2f terr=%.2f" % (
            tag, r["fitness"], t["fit"], t["fit"] - r["fitness"], t["prog"], t["terr"]))
    print(f"{exact} of {total} re-derive exactly; a non-zero residual means the arrays do not record "
          f"the mid-episode resets, not that the row is wrong (see this file's docstring).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
