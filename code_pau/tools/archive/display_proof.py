#!/usr/bin/env python3
"""Read-only: for every row, was the harness able to DRAW at the moment it measured?

A dead display and an inert opponent look identical in `opp_span == 0.0`, so the question "were these rows
written while the emulator was drawing nowhere" cannot be answered from opp_span. It can be answered from the
rows themselves: each episode's identity measurement grabs `:88` with ffmpeg and reports the sprite centroid.
A row whose `drawn_yellow_delta` is a number had a live display; a row whose sprite measurement is None either
had no display or the sprites were not on screen.

Buckets rows by hour: how many drew, how many did not, how many carry a consistency verdict, how many have a
zero opponent span. Also answers the specific worry: do the rows with an inert opponent have draw evidence?

    python3 tools/display_proof.py [--since EPOCH]
"""
import argparse
import collections
import glob
import json
import os
import time

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")
BOUNDARY = 1796600983.0


def load(since):
    rows = []
    for d in sorted(glob.glob(os.path.join(RUNS, "*"))):
        p = os.path.join(d, "episodes.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (r.get("ts") or 0) > since:
                r["_dir"] = os.path.basename(d)
                rows.append(r)
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def drew(r):
    """Did the sprite measurement succeed for this row? (proof the display was answering)."""
    return r.get("drawn_yellow_delta") is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=float, default=BOUNDARY)
    a = ap.parse_args()
    rows = load(a.since)
    buck = collections.defaultdict(collections.Counter)
    for r in rows:
        h = time.strftime("%m-%d %HZ", time.gmtime(r["ts"]))
        b = buck[h]
        b["rows"] += 1
        b["drew" if drew(r) else "no_draw"] += 1
        if r.get("consistent") is not None:
            b["verdict"] += 1
        if (r.get("opp_span") or 0) == 0:
            b["opp0"] += 1
    print("%-10s %5s %6s %8s %8s %6s" % ("hour UTC", "rows", "drew", "no_draw", "verdict", "opp0"))
    for h in sorted(buck):
        b = buck[h]
        print("%-10s %5d %6d %8d %8d %6d"
              % (h, b["rows"], b["drew"], b["no_draw"], b["verdict"], b["opp0"]))
    nd = [r for r in rows if not drew(r)]
    print("\n%d of %d rows carry NO sprite measurement" % (len(nd), len(rows)))
    if nd:
        print("   their tags: %s" % ", ".join((r.get("tag") or "?")[-12:] for r in nd[:20]))
    zero = [r for r in rows if (r.get("opp_span") or 0) == 0]
    print("\n%d rows have opp_span == 0.0; of those, %d have a sprite measurement (drew), %d do not"
          % (len(zero), sum(1 for r in zero if drew(r)), sum(1 for r in zero if not drew(r))))
    print("   a dead display cannot produce a sprite number, so the zero-span rows that drew are NOT "
          "a dead-display artifact")
    # and the same split for the floor-admitted zero-span rows, which is the decisive list
    dec = [r for r in zero if r.get("path_px") is not None and float(r["path_px"]) >= 150.0]
    print("\nfloor-admitted rows with opp_span == 0.0: %d; drew %d, no draw %d"
          % (len(dec), sum(1 for r in dec if drew(r)), sum(1 for r in dec if not drew(r))))
    for r in dec:
        print("   %-9s path %6.1f px  drawn_yellow %-8s rel_screen %-8s consistent %-5s %s"
              % (r.get("tag"), float(r["path_px"]), r.get("drawn_yellow_delta"),
                 r.get("rel_screen_delta"), r.get("consistent"), (r.get("validity") or "")))


if __name__ == "__main__":
    main()
