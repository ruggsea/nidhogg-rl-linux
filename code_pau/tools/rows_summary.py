"""Summarise the episode rows of a run directory (or the newest one).

    python3 tools/rows_summary.py                      # newest run dir
    python3 tools/rows_summary.py results/runs/<dir>
    python3 tools/rows_summary.py --all                # every run dir with rows, newest first

Counts what the protocol asks for: rows, rows with `validity: valid:*`, rows with
`no_match: false`, rows with a non-null reward (`fitness`), and prints the last few rows.
"""
import argparse
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent   # ~/nf-p/pau86


def rows_of(path):
    out = []
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def summarise(path, show=6):
    rows = rows_of(path)
    valid = [r for r in rows if str(r.get("validity", "")).startswith("valid")]
    nomatch = [r for r in rows if r.get("no_match") is False]
    reward = [r for r in rows if r.get("fitness") is not None]
    print(f"{path}  rows={len(rows)}  valid:*={len(valid)}  "
          f"no_match:false={len(nomatch)}  non-null fitness={len(reward)}")
    for r in rows[-show:]:
        tag = r.get("tag", "?")
        print("   {:10s} validity={:24s} no_match={} fitness={} samples={} "
              "kills={} deaths={} span={}".format(
                  str(tag), str(r.get("validity")), r.get("no_match"), r.get("fitness"),
                  r.get("samples"), r.get("kills"), r.get("deaths"), r.get("id_me_span")))
    return len(rows), len(valid), len(nomatch), len(reward)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rundir", nargs="?")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--show", type=int, default=6)
    args = ap.parse_args()

    if args.rundir:
        paths = [os.path.join(args.rundir, "episodes.jsonl")]
    else:
        paths = sorted(glob.glob(str(ROOT / "results/runs/*/episodes.jsonl")),
                       key=os.path.getmtime, reverse=args.all)
    if not args.all:
        paths = paths[:1]
    total = [0, 0, 0, 0]
    for p in paths:
        if not os.path.exists(p):
            print(f"{p}: missing")
            continue
        t = summarise(p, args.show)
        total = [a + b for a, b in zip(total, t)]
    if len(paths) > 1:
        print(f"TOTAL rows={total[0]} valid:*={total[1]} no_match:false={total[2]} "
              f"non-null fitness={total[3]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
