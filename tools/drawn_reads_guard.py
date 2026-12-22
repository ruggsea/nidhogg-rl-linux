#!/usr/bin/env python3
"""Read-only guard for the drawn-side fields in a row.

Why it exists (LIMITATIONS 2026-12-08T17:1xZ): `drawn_yellow_entry/exit` and
`drawn_orange_entry/exit` are two samples per episode, so a row with `drawn_reads == 2`
compares endpoints and everything between them is invisible - a freeze in the middle of a
window cannot appear in it, and an episode that starts and ends moving can hide one. As
deployed, every row that carries the fields carries exactly two reads.

So an analysis that wants to say "the drawn side moved while we were frozen" may count a
row only when `drawn_reads >= 3`. This tool reports the distribution and both counts, and
`--require-series` exits 1 if any row an analysis would count has fewer than three reads,
so a two-point row can never be quietly promoted to a series.

Usage:
    python3 tools/drawn_reads_guard.py [--root ~/nf-p/pau86] [--since UNIX_TS]
    python3 tools/drawn_reads_guard.py --require-series     # exits 1 unless every row has >= 3

Exit codes: 0 report printed (or every row qualifies under --require-series), 1 under
--require-series when a two-point row would have been counted, 2 bad arguments or no rows.
"""
import argparse
import glob
import json
import os
import sys

FIELDS = ("drawn_yellow_entry", "drawn_yellow_exit", "drawn_orange_entry", "drawn_orange_exit")


def load(root, since):
    rows = []
    for path in sorted(glob.glob(os.path.join(root, "results/runs/*/episodes.jsonl"))):
        run = path.split(os.sep)[-2]
        with open(path, errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("ts", 0) <= since:
                    continue
                rows.append((run, row))
    return rows


def has_fields(row):
    return any(row.get(f) is not None for f in FIELDS)


def readings(row):
    n = row.get("drawn_reads")
    return n if isinstance(n, int) else None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.expanduser("~/nf-p/pau86"))
    ap.add_argument("--since", type=float, default=1796600983.0,
                    help="only rows with ts greater than this (default: the 2026-12-06 boundary)")
    ap.add_argument("--require-series", action="store_true",
                    help="exit 1 if any row carrying the fields has fewer than 3 readings")
    args = ap.parse_args(argv)

    rows = load(args.root, args.since)
    if not rows:
        print("drawn_reads_guard: no rows under %s since %s" % (args.root, args.since), file=sys.stderr)
        return 2

    carrying = [(run, r) for run, r in rows if has_fields(r)]
    dist = {}
    for _, r in carrying:
        dist[readings(r)] = dist.get(readings(r), 0) + 1

    series = [(run, r) for run, r in carrying if (readings(r) or 0) >= 3]
    endpoints = [(run, r) for run, r in carrying if readings(r) == 2]
    unknown = [(run, r) for run, r in carrying if readings(r) is None]

    print("rows since %.0f: %d" % (args.since, len(rows)))
    print("carrying drawn fields: %d   distribution by drawn_reads: %s" % (len(carrying), dist))
    print("  series (>=3 readings): %d" % len(series))
    print("  endpoints only (==2):  %d" % len(endpoints))
    print("  no reading count:      %d" % len(unknown))
    print("")
    print("Countable as 'the drawn side moved while we were frozen': %d" % len(series))
    print("Refused as a series (endpoints only): %d" % len(endpoints))
    for run, r in endpoints[:5]:
        print("  e.g. %s iid=%s path=%s yellow %s->%s orange %s->%s reads=%s"
              % (run, r.get("iid"), r.get("path_px"), r.get("drawn_yellow_entry"),
                 r.get("drawn_yellow_exit"), r.get("drawn_orange_entry"),
                 r.get("drawn_orange_exit"), readings(r)))

    if args.require_series and (endpoints or unknown):
        print("\nREFUSED: %d row(s) carry the fields with fewer than three readings; "
              "a series cannot be claimed from them." % (len(endpoints) + len(unknown)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
