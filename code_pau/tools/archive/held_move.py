#!/usr/bin/env python3
"""Read-only: does a held direction move our fighter?

The durable rows carry no key timeline, only per-action time shares (`act_pct`) and the entry
press probe (`key_d_delta` = the tracked record's x delta during one held press, `drawn_yellow_delta`
= the drawn sprite's centroid delta during the same press). `arrays.jsonl` carries the id probe's
`me_x`/`them_x` series per episode.

So two independent measurements are available and they disagree, which is the point of this script:

  1. the probe: one press, known hold, two measurements (record x and sprite centroid);
  2. the window: `act_pct["D_right"]` says how much of the window the decision had `d` down, and
     `me_x` says how far the record travelled.

Prints per row the travel per sample with `d` held, and splits rows by how much `d` was held.

    python3 tools/held_move.py [--n 32]
"""
import argparse
import collections
import glob
import json
import os
import statistics

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")


def load():
    rows = []
    for d in sorted(glob.glob(os.path.join(RUNS, "*"))):
        ep = os.path.join(d, "episodes.jsonl")
        if not os.path.exists(ep):
            continue
        arr = {}
        ap = os.path.join(d, "arrays.jsonl")
        if os.path.exists(ap):
            for line in open(ap):
                try:
                    a = json.loads(line)
                except ValueError:
                    continue
                arr[a.get("tag")] = a
        for line in open(ep):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            r["_arr"] = arr.get(r.get("tag"))
            rows.append(r)
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def pct(r, k):
    return (r.get("act_pct") or {}).get(k, 0.0)


def measure(r):
    a = r.get("_arr") or {}
    me = a.get("me_x") or []
    th = a.get("them_x") or []
    n = len(me)
    if n < 2:
        return None
    path = sum(abs(me[i + 1] - me[i]) for i in range(n - 1))
    dheld = pct(r, "D_right") / 100.0 * n
    run = best = 0
    for i in range(n - 1):
        run = run + 1 if me[i + 1] == me[i] else 0
        best = max(best, run)
    return {"n": n, "path": path, "dheld": dheld,
            "per_held": (path / dheld) if dheld > 1 else None,
            "span": max(me) - min(me), "span_them": (max(th) - min(th)) if th else 0.0,
            "longest_still": best}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=32)
    a = ap.parse_args()
    rows = load()[-a.n:]
    moved, unmoved = [], []
    for r in rows:
        m = measure(r)
        if not m:
            continue
        r["_m"] = m
        dr = r.get("drawn_yellow_delta")
        (moved if (dr is not None and abs(dr) >= 3.0) else unmoved).append(r)

    print("rows with arrays and a usable probe: %d" % (len(moved) + len(unmoved)))
    print("1. a held press moved the drawn sprite (|drawn| >= 3 px): %d rows, %s px"
          % (len(moved), sorted(round(abs(r["drawn_yellow_delta"]), 1) for r in moved)))
    print("2. it did not: %d rows" % len(unmoved))
    for r in unmoved:
        print("     %-8s drawn %s  d held %4.1f%%  attack %4.1f%%  -> no `d` hold to test"
              % (r.get("tag"), r.get("drawn_yellow_delta"), pct(r, "D_right"), pct(r, "F_attack")))

    heavy = [r for r in rows if r.get("_m") and pct(r, "D_right") >= 90]
    light = [r for r in rows if r.get("_m") and 0 < pct(r, "D_right") < 90]
    for name, grp in (("3. `d` held >= 90% of the window", heavy),
                      ("   `d` held < 90%", light)):
        if not grp:
            continue
        print("%s: %d rows, median %.3f px travelled per `d`-held sample, median path %.0f px"
              % (name, len(grp), statistics.median([r["_m"]["per_held"] for r in grp
                                                    if r["_m"]["per_held"] is not None]),
                 statistics.median([r["_m"]["path"] for r in grp])))

    print("\nwhere a held direction is applied least: `d` held, our span, the probe's own numbers")
    flat = [r for r in heavy if r["_m"]["span"] <= 25]
    for r in flat:
        m = r["_m"]
        print("  %-8s d %4.0f%%  attack %4.1f%%  n=%d  our span %3.0f px (%d samples still at once)"
              "  their span %3.0f px  probe: record %s px, sprite %s px, %s"
              % (r.get("tag"), pct(r, "D_right"), pct(r, "F_attack"), m["n"], m["span"],
                 m["longest_still"], m["span_them"], r.get("key_d_delta"),
                 r.get("drawn_yellow_delta"), r.get("validity")))
    print("  (%d of %d rows with `d` held are frozen in a <=25 px band)" % (len(flat), len(heavy)))


if __name__ == "__main__":
    main()
