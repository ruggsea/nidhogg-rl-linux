#!/usr/bin/env python3
"""How often does the freeze happen? Counted over today's durable rows, with the limit stated.

The signature the trace described is: keys held, our x not changing, while the drawn side moves. Durable rows
carry two of those three pieces per episode - `act_pct` (which keys the decision held and for how long),
`hold_duty`, and our own x series (`arrays.jsonl`, or `path_px`). They do NOT carry the sprite's position
inside the window: `drawn_yellow_delta` is the sprite's movement during the entry PROBE, not during the
episode. So the count below is the measurable half - episodes where a direction was held for at least
`HELD_PCT` of the window and our fighter travelled less than `FROZEN_PX` - and the third piece is named in the
output rather than assumed.

    python3 tools/freeze_rate.py [--day YYYY-MM-DD] [--held 50] [--frozen 15]
"""
import argparse
import collections
import datetime
import glob
import json
import os
import statistics

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")
DIRS = ("D_right", "A_left")


def day_start(day):
    return datetime.datetime.strptime(day, "%Y-%m-%d").replace(
        tzinfo=datetime.timezone.utc).timestamp()


def load(since):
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
            if (r.get("ts") or 0) < since:
                continue
            r["_arr"] = arr.get(r.get("tag"))
            rows.append(r)
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def travel(r):
    """Our x travel in the window: path_px when the row measured it, else the tracked series."""
    if r.get("path_px") is not None:
        return float(r["path_px"]), "path_px"
    me = (r.get("_arr") or {}).get("me_x") or []
    if len(me) < 2:
        return None, "none"
    return float(sum(abs(me[i + 1] - me[i]) for i in range(len(me) - 1))), "arrays"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default=None)
    ap.add_argument("--held", type=float, default=50.0)
    ap.add_argument("--frozen", type=float, default=15.0)
    ap.add_argument("--field-only", action="store_true",
                    help="only episodes that carry the drawn-side field (drawn_reads not None)")
    a = ap.parse_args()
    day = a.day or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    rows = load(day_start(day))
    if a.field_only:
        rows = [r for r in rows if r.get("drawn_reads") is not None]
    got = []
    for r in rows:
        t, src = travel(r)
        act = r.get("act_pct") or {}
        held = max([act.get(k, 0.0) for k in DIRS] + [0.0])
        got.append((r, t, src, held))
    with_x = [g for g in got if g[1] is not None]
    held_dir = [g for g in with_x if g[3] >= a.held]
    froze = [g for g in held_dir if g[1] < a.frozen]
    print("episodes with a timestamp after %sT00:00Z: %d" % (day, len(got)))
    print("  of those, with a measurable x series: %d  (path_px %d, arrays %d, none %d)"
          % (len(with_x), sum(1 for g in with_x if g[2] == "path_px"),
             sum(1 for g in with_x if g[2] == "arrays"),
             sum(1 for g in got if g[1] is None)))
    print("  a DIRECTION held for >= %.0f%% of the window: %d" % (a.held, len(held_dir)))
    print("  KEYS HELD AND OUR X DID NOT MOVE (< %.0f px): %d of %d = %.0f%%"
          % (a.frozen, len(froze), len(held_dir), 100.0 * len(froze) / max(1, len(held_dir))))
    if held_dir:
        allp = [g[1] for g in held_dir]
        print("  travel among the %d held-direction episodes: median %.0f px, p25 %.0f, p75 %.0f, max %.0f"
              % (len(allp), statistics.median(allp), sorted(allp)[len(allp) // 4],
                 sorted(allp)[(3 * len(allp)) // 4], max(allp)))
    if froze:
        paths = [g[1] for g in froze]
        print("  their travel: median %.0f px, max %.0f px" % (statistics.median(paths), max(paths)))
        print("  their held action: %s"
              % dict(collections.Counter(max(DIRS, key=lambda k: (g[0].get("act_pct") or {}).get(k, 0.0))
                                         for g in froze)))
        print("  their rooms: %s" % dict(collections.Counter(g[0].get("room") for g in froze)))
    liveness = collections.Counter((g[0].get("validity") or "")[:12] for g in froze)
    print("  their validity labels: %s" % dict(liveness))
    # THE THIRD PART, now that rows carry it: two points (entry, exit) of the drawn orange centroid.
    have = [g for g in froze if g[0].get("drawn_orange_entry") is not None
            and g[0].get("drawn_orange_exit") is not None]
    moved = [g for g in have if abs(g[0]["drawn_orange_exit"] - g[0]["drawn_orange_entry"]) >= 3.0]
    nofield = [g for g in froze if g[0].get("drawn_reads") is None]
    reads = collections.Counter(g[0].get("drawn_reads") for g in held_dir)
    print("  drawn_reads across the held-direction episodes: %s"
          % {"none": reads.get(None, 0), 0: reads.get(0, 0), 1: reads.get(1, 0), 2: reads.get(2, 0)})
    print("  THE FULL SIGNATURE (frozen + drawn orange moved >= 3 px between entry and exit):")
    print("     %d of %d frozen episodes%s" % (len(moved), len(froze),
          "" if not nofield else "; %d of the frozen rows predate the two-point field" % len(nofield)))
    for g in moved:
        print("       %-9s our x %5.0f px, orange %7.1f -> %7.1f px"
              % (g[0].get("tag"), g[1], g[0]["drawn_orange_entry"], g[0]["drawn_orange_exit"]))
    unmeasurable = [g for g in froze if g[0].get("drawn_orange_entry") is None
                    or g[0].get("drawn_orange_exit") is None]
    if unmeasurable:
        print("     %d frozen episodes lack an entry or an exit sprite point, so the third part"
              " cannot be judged for them" % len(unmeasurable))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
