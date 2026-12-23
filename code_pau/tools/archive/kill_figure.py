#!/usr/bin/env python3
"""Kill experiment table T1 and figure F1 (spec fixed before the run, critic 2026-11-28T17:30Z).

Table T1: rows = attack distance bins |dx| = [0,15) [15,25) [25,40) [40,60) [60,inf);
          columns = sword height (high ``w``, low ``s``, no w/s);
          cell = (n swings, median CPU push px, n kill signatures).

Figure F1: median CPU push vs distance bin, one line per height, kill cells marked;
           the measured landing band shaded (dx~22 lands, dx~59 misses, PROVEN.md).

A swing's ``cpu_after - cpu_before`` is the CPU push. A kill signature is the
``KillDetector`` hit the run attributed to that swing (vanish >=3 samples then
reappear >300 px, or a one-sample >300 px jump); the room index never feeds it.

Only a **vanish** counts as a kill here. A one-sample >300 px jump is reported
separately as an artifact: the identical counter fires for P1, which no one attacks
(`smoke20_20261128T164557Z`: ``teleport_p1`` 5-21 per episode, `--p2 idle`).

Reads a smoke20 ``--p1 kill`` JSONL and writes ``results/figures/kill_t1_<stamp>.png``
plus a printed T1. No game.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/kill_figure.py <jsonl> [--out PNG]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BINS = [(0, 15), (15, 25), (25, 40), (40, 60), (60, math.inf)]
BIN_LABELS = ["[0,15)", "[15,25)", "[25,40)", "[40,60)", "[60,inf)"]
HEIGHTS = ["w", "s", "none"]
BAND = (15, 25)          # measured landing band: dx~22 lands, dx~59 misses


def bin_of(adx):
    for i, (lo, hi) in enumerate(BINS):
        if lo <= adx < hi:
            return i
    return len(BINS) - 1


def median(xs):
    if not xs:
        return None
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def collect(path):
    cells = {(i, h): {"n": 0, "push": [], "kill": 0, "jump_art": 0}
             for i in range(len(BINS)) for h in HEIGHTS}
    kill_events = []
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        kill_events.extend(rec.get("kill_events", []))
        for sw in rec.get("swings", []):
            if "cpu_after" not in sw:
                continue          # press never settled; not a usable push
            h = sw.get("height") if sw.get("height") in ("w", "s") else "none"
            c = cells[(bin_of(abs(sw["dx"])), h)]
            c["n"] += 1
            c["push"].append(sw["cpu_after"] - sw["cpu_before"])
            # A kill is a vanish only; the lone one-sample jump is an artifact
            # (same counter fires for P1, which nothing attacks).
            kind = sw.get("kill_kind", "jump" if sw.get("kill") else None)
            if kind == "vanish":
                c["kill"] += 1
            elif kind == "jump":
                c["jump_art"] += 1
    return cells, kill_events


def print_table(cells, kill_events):
    print("T1  rows=|dx| bin, cols=height, cell=(n swings, median CPU push px, n kills)")
    print(f"{'bin':>9} | " + " | ".join(f"{h:>18}" for h in HEIGHTS))
    for i, lab in enumerate(BIN_LABELS):
        row = []
        for h in HEIGHTS:
            c = cells[(i, h)]
            med = median(c["push"])
            med_s = "-" if med is None else f"{med:.1f}"
            row.append(f"{c['n']:>4}, {med_s:>7}, {c['kill']:>3}")
        print(f"{lab:>9} | " + " | ".join(f"{v:>18}" for v in row))
    nv = sum(1 for e in kill_events if e.get("kind") == "vanish")
    nj = sum(1 for e in kill_events if e.get("kind") == "jump")
    art = sum(c["jump_art"] for c in cells.values())
    print(f"kill events: {len(kill_events)} (vanish {nv} = real kills, jump {nj}); "
          f"swings tagged jump-artifact: {art} (not kills; the same counter fires for P1); "
          f"room index never counts as a kill")


def make_figure(cells, out):
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    x = list(range(len(BIN_LABELS)))
    ax.axvspan(BIN_LABELS.index("[15,25)") - 0.5, BIN_LABELS.index("[15,25)") + 0.5,
               color="0.90", zorder=0, label="measured landing band (dx~22 lands, ~59 misses)")
    colors = {"w": "tab:blue", "s": "tab:orange", "none": "tab:gray"}
    for h in HEIGHTS:
        ys = [median(cells[(i, h)]["push"]) for i in range(len(BINS))]
        if all(y is None for y in ys):
            continue
        ax.plot(x, ys, marker="o", color=colors[h], label=f"sword {h}")
        for i, y in enumerate(ys):
            if y is not None and cells[(i, h)]["kill"] > 0:
                ax.annotate(f"{cells[(i, h)]['kill']} kill", (i, y),
                            textcoords="offset points", xytext=(4, 6),
                            color=colors[h], fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(BIN_LABELS)
    ax.set_xlabel("attack distance bin |dx| (px)")
    ax.set_ylabel("median CPU push (px)")
    ax.set_title("F1 kill experiment: CPU push vs distance and sword height")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=140)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = Path(args.out) if args.out else \
        Path("results/figures") / f"kill_t1_{stamp}.png"
    cells, kill_events = collect(args.jsonl)
    print_table(cells, kill_events)
    p = make_figure(cells, out)
    print(f"figure: {p}")


if __name__ == "__main__":
    main()