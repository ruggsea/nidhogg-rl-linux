#!/usr/bin/env python3
"""Read-only: do our path and our attack count separate the way a liveness criterion needs?

Two numbers every liveness test would have to use, per episode:

  path_px      how far our fighter's tracked x travelled (`path_px` when the row has it, otherwise the
               sum of |dme_x| from `arrays.jsonl`, with the stride said out loud)
  attacks      how many attack decisions we threw: `act_pct["F_attack"]` is a share of the window, so the
               count is (F_attack/100 * samples / HOLD_TICKS), HOLD_TICKS=8 at the 0.02 s sample period

Prints the distribution of both, split by whether the path clears the 150 px floor, prints the cross-tab,
and answers the one question the split exists for: could any threshold on attacks alone put the
short-path rows on the fighting side?

    python3 tools/path_vs_attacks.py [--since EPOCH] [--show TAG] [--full]
"""
import argparse
import glob
import json
import os
import statistics

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")
BOUNDARY = 1796600983.0     # the pre-registered confirmation epoch (state/PREREG-rel-separation.md)
FLOOR = 150.0               # P1_X_RANGE_MIN, the liveness floor as it stands
HOLD_TICKS = 8              # train_win.py:135, samples per decision
SAMPLE_S = 0.02             # train_win.py:2655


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
            if (r.get("ts") or 0) <= since:
                continue
            r["_dir"] = os.path.basename(d)
            r["_arr"] = arr.get(r.get("tag"))
            rows.append(r)
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def path_of(r):
    """(px, source). `path_px` when the row measured it; else the tracked series."""
    if r.get("path_px") is not None:
        return float(r["path_px"]), "path_px"
    a = r.get("_arr") or {}
    me = a.get("me_x") or []
    if len(me) < 2:
        return None, "none"
    stride = max(1, int(a.get("stride") or 1))
    return float(sum(abs(me[i + 1] - me[i]) for i in range(len(me) - 1))), "arrays(x%d)" % stride


def attacks_of(r):
    """Attack decisions thrown: the share of the window, converted at HOLD_TICKS per decision."""
    n = r.get("samples") or 0
    share = (r.get("act_pct") or {}).get("F_attack")
    if share is None or not n:
        return None
    return round(share / 100.0 * n / HOLD_TICKS, 1)


def q(vals):
    if not vals:
        return "n=0"
    vals = sorted(vals)
    m = statistics.median(vals)
    return "n=%d min=%.1f p25=%.1f med=%.1f p75=%.1f max=%.1f" % (
        len(vals), vals[0], vals[len(vals) // 4], m, vals[(3 * len(vals)) // 4], vals[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=float, default=BOUNDARY)
    ap.add_argument("--show", default=None, help="print this tag's row in full")
    ap.add_argument("--full", action="store_true", help="print every row")
    a = ap.parse_args()
    rows = load(a.since)
    for r in rows:
        r["_path"], r["_src"] = path_of(r)
        r["_att"] = attacks_of(r)
    have = [r for r in rows if r["_path"] is not None and r["_att"] is not None]
    over = [r for r in have if r["_path"] >= FLOOR]
    under = [r for r in have if r["_path"] < FLOOR]
    print("rows since ts>%.0f: %d (usable: %d, no path or no act_pct: %d)"
          % (a.since, len(rows), len(have), len(rows) - len(have)))
    print("path source:", {k: sum(1 for r in rows if r["_src"] == k)
                           for k in sorted({r["_src"] for r in rows})})
    print()
    print("PATH px        floor MET  (>= %.0f): %s" % (FLOOR, q([r["_path"] for r in over])))
    print("PATH px        floor MISS (<  %.0f): %s" % (FLOOR, q([r["_path"] for r in under])))
    print("ATTACKS        floor MET          : %s" % q([r["_att"] for r in over]))
    print("ATTACKS        floor MISS         : %s" % q([r["_att"] for r in under]))
    print()
    if a.full:
        print("%-9s %5s %6s %7s %8s %6s %-22s" % ("tag", "room", "path", "attacks", "samples", "F%",
                                                  "validity"))
        for r in have:
            print("%-9s %5s %6.0f %7.1f %8d %6.1f %-22s"
                  % (r.get("tag"), r.get("room"), r["_path"], r["_att"], r.get("samples") or 0,
                     (r.get("act_pct") or {}).get("F_attack", 0.0), (r.get("validity") or "")[:22]))
        print()
    # the question: can a threshold on attacks alone sort the two groups?
    if over and under:
        hi_under = sorted(under, key=lambda r: -r["_att"])[:6]
        lo_over = sorted(over, key=lambda r: r["_att"])[:6]
        print("the six FLOOR-MISS rows with the most attacks:")
        for r in hi_under:
            print("   %-9s attacks=%6.1f path=%6.0f px  room %s  F_attack %4.1f%%"
                  % (r.get("tag"), r["_att"], r["_path"], r.get("room"),
                     (r.get("act_pct") or {}).get("F_attack", 0.0)))
        print("the six FLOOR-MET rows with the fewest attacks:")
        for r in lo_over:
            print("   %-9s attacks=%6.1f path=%6.0f px  room %s  F_attack %4.1f%%"
                  % (r.get("tag"), r["_att"], r["_path"], r.get("room"),
                     (r.get("act_pct") or {}).get("F_attack", 0.0)))
        clean = min(r["_att"] for r in over) > max(r["_att"] for r in under)
        print()
        print("a threshold on attacks ALONE separates the two groups: %s"
              % ("YES" if clean else "NO - the ranges overlap"))
        print("   attacks among floor-MET: %s" % q([r["_att"] for r in over]))
        print("   attacks among floor-MISS: %s" % q([r["_att"] for r in under]))
        # how many floor-miss rows would any attack threshold above the floor-met minimum call fighting?
        for t in (0.0, 5.0, 10.0, 20.0):
            n_over = sum(1 for r in over if r["_att"] > t)
            n_under = sum(1 for r in under if r["_att"] > t)
            print("   attacks > %5.1f: %d of %d floor-met, %d of %d floor-miss called fighting"
                  % (t, n_over, len(over), n_under, len(under)))
    if a.show:
        for r in rows:
            if r.get("tag") == a.show:
                r = dict(r)
                r.pop("_arr", None)
                print("\n== ONE ROW IN FULL: %s ==\n%s" % (a.show, json.dumps(r, indent=1,
                                                                              sort_keys=True)))
                break


if __name__ == "__main__":
    main()
