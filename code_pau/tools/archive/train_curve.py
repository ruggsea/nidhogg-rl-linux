#!/usr/bin/env python3
"""The learning curve from a run's own `episodes.jsonl`: reward per round, rounds per hour.

Reads what the trainer already wrote; touches nothing, safe to run while the trainer is running (it only
reads a file the trainer appends to). One row per episode, the outcome term kept separate from the shaping
terms, because a curve that mixes them is not an outcome curve.

  python3 tools/train_curve.py                          # newest run dir under results/runs
  python3 tools/train_curve.py results/runs/<dir>       # one run dir
  python3 tools/train_curve.py --block 10               # mean over 10-episode blocks

Writes `curve.md` beside `episodes.jsonl` and prints the same text.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import time


def newest_run_dir() -> str:
    dirs = [d for d in glob.glob("results/runs/*-p*") if os.path.isdir(d)]
    if not dirs:
        raise SystemExit("no run dirs under results/runs")
    return max(dirs, key=os.path.getmtime)


def load(run_dir: str) -> list:
    path = os.path.join(run_dir, "episodes.jsonl")
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:                     # a half-written last line while the trainer appends
                continue
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", nargs="?", default=None)
    ap.add_argument("--block", type=int, default=10)
    a = ap.parse_args()
    run_dir = a.run_dir or newest_run_dir()
    rows = load(run_dir)
    if not rows:
        print(f"{run_dir}: no episodes yet")
        return 0

    scored = [r for r in rows if r.get("fitness") is not None]
    t0, t1 = rows[0].get("ts"), rows[-1].get("ts")
    wall_h = ((t1 - t0) / 3600.0) if (t0 and t1 and t1 > t0) else 0.0
    per_hour = (len(scored) / wall_h) if wall_h > 0 else 0.0

    out = [f"# Learning curve — {os.path.basename(run_dir)}",
           "",
           f"episodes logged: {len(rows)}   scored (fitness not null): {len(scored)}"
           f"   acquisition failures: {len(rows) - len(scored)}",
           f"wall time: {wall_h * 60:.1f} min   scored rounds/hour: {per_hour:.1f}",
           f"rounds won: {sum(int(r.get('rounds_won') or 0) for r in rows)}"
           f"   rounds lost: {sum(int(r.get('rounds_lost') or 0) for r in rows)}",
           "",
           "| ep | ts (UTC) | outcome fitness | rounds w/l | room | validity | inert |",
           "|---:|---|---:|---|---|---|---|"]
    for i, r in enumerate(rows):
        ts = time.strftime("%H:%M:%S", time.gmtime(r["ts"])) if r.get("ts") else "?"
        fit = r.get("fitness")
        out.append(f"| {i} | {ts} | {'—' if fit is None else f'{fit:.1f}'} | "
                   f"{r.get('rounds_won', 0)}/{r.get('rounds_lost', 0)} | {r.get('room')} | "
                   f"{r.get('validity')} | {bool(r.get('inert_entry')) or bool(r.get('inert_opponent'))} |")
    out += ["", f"## means over {a.block}-episode blocks (scored rows only)", "",
            "| block | n | mean fitness | mean rounds won |", "|---|---:|---:|---:|"]
    for b in range(0, len(scored), a.block):
        chunk = scored[b:b + a.block]
        out.append(f"| {b // a.block} | {len(chunk)} | "
                   f"{sum(c['fitness'] for c in chunk) / len(chunk):.1f} | "
                   f"{sum(int(c.get('rounds_won') or 0) for c in chunk) / len(chunk):.2f} |")
    text = "\n".join(out) + "\n"
    with open(os.path.join(run_dir, "curve.md"), "w") as f:
        f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
