#!/usr/bin/env python3
"""Read-only: the opponent's own movement, as a candidate liveness criterion.

Our path cannot tell a fight from our fighter walking around an inert sprite, and attack counts do not
separate the groups (tools/path_vs_attacks.py). This asks the third question over the same rows: how far did
the OPPONENT travel, how many rows are inert by the definitions the records already carry, and what would
"the opponent moved at least X px" do to the two lists that matter - rows it admits that the 150 px floor
refuses, and rows the floor admits where the opponent never moved.

`opp_span` is the row's own field (`_th_span` in train_win.py, the opponent record's x travel over the
episode). A handful of rows carry a garbage read (>= 1e6 px on a 1943 px arena); those are counted and
excluded, not silently dropped.

    python3 tools/opponent_span.py [--since EPOCH] [--n 10]
"""
import argparse
import glob
import json
import os
import statistics

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")
BOUNDARY = 1796600983.0
FLOOR = 150.0            # P1_X_RANGE_MIN, our own path, as it stands
ARENA_CAP = 5000.0       # a real span cannot exceed the arena; anything above is a bad read
INERT_PX = 15.0          # train_win.py:2848 calls the opponent inert below 15 px


def load(since):
    rows = []
    for d in sorted(glob.glob(os.path.join(RUNS, "*"))):
        ep = os.path.join(d, "episodes.jsonl")
        if not os.path.exists(ep):
            continue
        for line in open(ep):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (r.get("ts") or 0) > since:
                r["_dir"] = os.path.basename(d)
                rows.append(r)
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def span(r):
    """(px or None, 'ok'|'garbage'|'missing')."""
    v = r.get("opp_span")
    if v is None:
        return None, "missing"
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None, "garbage"
    if v != v or v < 0 or v > ARENA_CAP:      # NaN, negative, or beyond the arena
        return None, "garbage"
    return v, "ok"


def q(vals):
    if not vals:
        return "n=0"
    vals = sorted(vals)
    return ("n=%d min=%.0f p25=%.0f med=%.0f p75=%.0f max=%.0f"
            % (len(vals), vals[0], vals[len(vals) // 4], statistics.median(vals),
               vals[(3 * len(vals)) // 4], vals[-1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=float, default=BOUNDARY)
    ap.add_argument("--n", type=int, default=10)
    a = ap.parse_args()
    rows = load(a.since)
    for r in rows:
        r["_sp"], r["_spwhy"] = span(r)
        r["_path"] = r.get("path_px")
        r["_over"] = (r["_path"] is not None and float(r["_path"]) >= FLOOR)

    ok = [r for r in rows if r["_sp"] is not None]
    print("rows since ts>%.0f: %d  (opp_span usable %d, garbage %d, missing %d)"
          % (a.since, len(rows), len(ok),
             sum(1 for r in rows if r["_spwhy"] == "garbage"),
             sum(1 for r in rows if r["_spwhy"] == "missing")))
    print("OPPONENT SPAN, all usable rows:      %s" % q([r["_sp"] for r in ok]))
    print("   rows whose own path clears 150:   %s"
          % q([r["_sp"] for r in ok if r["_over"]]))
    print("   rows whose own path misses 150:   %s"
          % q([r["_sp"] for r in ok if not r["_over"]]))

    print("\nINERT, by each definition the records support:")
    print("   field inert_opponent == true:        %d of %d" %
          (sum(1 for r in rows if r.get("inert_opponent")), len(rows)))
    print("   opp_span == 0.0 px:                  %d of %d usable" %
          (sum(1 for r in ok if r["_sp"] == 0.0), len(ok)))
    print("   opp_span < %.0f px (train_win's own): %d of %d usable" %
          (INERT_PX, sum(1 for r in ok if r["_sp"] < INERT_PX), len(ok)))
    print("   opp_span < 50 px:                    %d of %d usable" %
          (sum(1 for r in ok if r["_sp"] < 50.0), len(ok)))

    for X in (15.0, 20.0, 50.0, 100.0):
        admitted = [r for r in ok if r["_sp"] >= X]
        new = [r for r in admitted if not r["_over"]]
        dead = [r for r in ok if r["_over"] and r["_sp"] < X]
        print("\n=== X = %.0f px: %d of %d usable rows admit; floor admits %d"
              % (X, len(admitted), len(ok), sum(1 for r in ok if r["_over"])))
        print("   ADMITTED BY OPPONENT, REFUSED BY THE FLOOR (%d):" % len(new))
        for r in new:
            print("      %-9s opp %6.1f px  our path %6s px  room %s  %s"
                  % (r.get("tag"), r["_sp"], r["_path"], r.get("room"),
                     (r.get("validity") or "")[:22]))
        print("   ADMITTED BY THE FLOOR, OPPONENT NEVER MOVED THAT FAR (%d):" % len(dead))
        for r in dead:
            print("      %-9s opp %6.1f px  our path %6.1f px  room %s  inert_opponent=%s  %s"
                  % (r.get("tag"), r["_sp"], float(r["_path"]), r.get("room"),
                     r.get("inert_opponent"), (r.get("validity") or "")[:22]))

    print("\n=== TARGET 2 on the newest %d rows (the pre-registered measurement)" % a.n)
    newest = rows[-a.n:]
    for X in (None, 15.0, 20.0, 50.0, 100.0):
        n_floor = sum(1 for r in newest if r["_over"])
        if X is None:
            print("   floor only (>=150 px):                 %d of %d" % (n_floor, len(newest)))
            continue
        n_opp = sum(1 for r in newest if (r["_sp"] or -1) >= X)
        n_both = sum(1 for r in newest if r["_over"] and (r["_sp"] or -1) >= X)
        print("   opponent >=%5.0f px alone: %d of %d | both: %d of %d"
              % (X, n_opp, len(newest), n_both, len(newest)))
    print("   newest %d, one line each:" % a.n)
    for r in newest:
        print("      %-9s opp %-10s our path %-8s %s"
              % (r.get("tag"), (("%.1f" % r["_sp"]) if r["_sp"] is not None else r["_spwhy"]),
                 (("%.0f" % float(r["_path"])) if r["_path"] is not None else "none"),
                 (r.get("validity") or "")))


if __name__ == "__main__":
    main()
