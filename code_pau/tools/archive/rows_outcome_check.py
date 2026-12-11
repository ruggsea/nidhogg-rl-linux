#!/usr/bin/env python3
"""Does every stored row's round outcome rest on a read, or on a guess?

The supervisor's instrument for step 2: run it on a run dir after a batch, or with no argument on the
newest one. It exits 1 if ANY row claims a round result that no read produced, and 0 only when every
row's events are either resolved by a named read or explicitly unresolved.

What it checks, per row (`results/runs/<batch>/rows.json*`, or every `*.json` row file in the dir):

  A. PER-EVENT. Every `outcome_events[i].outcome` is None, "won" or "lost", and a non-null outcome
     names its read in `outcome_basis` ("left-arena" / "ready-tally"; `outcome_source` is accepted as
     the same field - the critic's spec and the row's own four-valued field share the name, see
     DECISIONS 2026-12-05). A win whose read is null or "inferred:*" is a guess: exit 1.
  B. NO WIN FROM A ROOM INDEX. `kind == "round_advance"` must carry `outcome: null`. A room index
     that moved right does not say who won (critic 65a7ecf, the bug this file exists for).
  C. COUNTED, NOT ASSUMED. `rounds_won + rounds_lost + rounds_unresolved == len(outcome_events)`.
     A row that does not carry `rounds_unresolved` at all cannot be checked and is reported as such.
  D. NOTHING PAID ON A GUESS. A row with `rounds_won`/`rounds_lost` above 0, or a win-shaped
     `outcome_term` (`round_boundary`, `round_boundary+tally`) with row-level
     `outcome_evidence` in ("none", "inferred:*"), is a win-shaped term on an unobserved result.

Where the rows are: the LIVE rows are on the farm, `~/nf-p/pau86/results/runs/<batch>/episodes.jsonl`.
The repo's own `results/runs` holds no live rows, so with no argument this prints `nothing to check`
there - that is not a pass. On pippi:
  ~/nf-p/venv/bin/python3 code_pau/tools/rows_outcome_check.py ~/nf-p/pau86/results/runs/<batch>

Usage:
  python3 code_pau/tools/rows_outcome_check.py                      # newest run dir (see above)
  python3 code_pau/tools/rows_outcome_check.py results/runs/<dir>   # one dir
  python3 code_pau/tools/rows_outcome_check.py --json               # machine-readable on stdout
Exit: 0 all rows based, 1 a violation, 2 nothing to check.
"""
import argparse
import json
import os
import sys

BASES = ("left-arena", "ready-tally")
WIN_TERMS = ("round_boundary", "round_boundary+tally")
HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.abspath(os.path.join(HERE, "..", "..", "results", "runs"))


def newest_run_dir(runs=RUNS):
    dirs = [os.path.join(runs, d) for d in os.listdir(runs)] if os.path.isdir(runs) else []
    dirs = [d for d in dirs if os.path.isdir(d) and os.path.basename(d)[0].isdigit()]
    return max(dirs, key=lambda d: os.path.basename(d)) if dirs else None


def rows_of(run_dir):
    """Every row this dir stores, with where it came from.

    Measured 2026-12-06T00:2xZ: a batch writes `episodes.jsonl` (one row per line) and
    `arrays.jsonl` - NOT `rows.json`. A checker that only looked for `.json` reported "stores no
    rows" on a dir with 10 of them, which is the same class of mistake as the tally reader that was
    never run on the machine without ffmpeg.
    """
    out = []
    eps = os.path.join(run_dir, "episodes.jsonl")
    if os.path.isfile(eps):
        try:
            with open(eps) as fh:
                for i, line in enumerate(fh):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        out.append((f"episodes.jsonl[{i}]", json.loads(line)))
                    except Exception as exc:
                        out.append((f"episodes.jsonl[{i}]",
                                    {"__unreadable__": f"{type(exc).__name__}: {exc}"}))
            return out
        except Exception as exc:
            return [(eps, {"__unreadable__": f"{type(exc).__name__}: {exc}"})]
    for name in sorted(os.listdir(run_dir)):
        if not name.endswith(".json") or "meta" in name:
            continue
        path = os.path.join(run_dir, name)
        try:
            with open(path) as fh:
                data = json.load(fh)
        except Exception as exc:                     # a truncated row file is itself a finding
            out.append((name, {"__unreadable__": f"{type(exc).__name__}: {exc}"}))
            continue
        if isinstance(data, list):
            for i, d in enumerate(data):
                if isinstance(d, dict):
                    out.append((f"{name}[{i}]", d))
        elif isinstance(data, dict) and isinstance(data.get("rows"), list):
            for i, d in enumerate(data["rows"]):
                out.append((f"{name}.rows[{i}]", d))
        elif isinstance(data, dict):
            out.append((name, data))
    return out


def check_row(name, r):
    """-> list of violations (strings). Empty means every claim this row makes is based."""
    v = []
    if "__unreadable__" in r:
        return [f"{name}: UNREADABLE ({r['__unreadable__']})"]
    events = r.get("outcome_events")
    if events is None:
        return [f"{name}: NO outcome_events"]
    if not isinstance(events, list):
        return [f"{name}: outcome_events is {type(events).__name__}, not a list"]
    won = lost = unres = 0
    for i, e in enumerate(events):
        if not isinstance(e, dict):
            v.append(f"{name}[{i}]: event is {type(e).__name__}")
            continue                                       # A
        oc = e.get("outcome")
        basis = e.get("outcome_basis", e.get("outcome_source"))
        if oc not in (None, "won", "lost"):
            v.append(f"{name}[{i}]: outcome {oc!r} is not None/won/lost")
        elif oc is not None and basis not in BASES:
            v.append(f"{name}[{i}]: outcome {oc!r} with outcome_basis {basis!r} - "
                     f"a win paid on something that was not read from {BASES}")
        if oc is None and basis is not None:
            v.append(f"{name}[{i}]: no outcome but outcome_basis {basis!r} claims one")
        if oc == "won":
            won += 1
        elif oc == "lost":
            lost += 1
        else:
            unres += 1
        if e.get("kind") == "round_advance" and oc is not None:            # B
            v.append(f"{name}[{i}]: round_advance {e.get('from')}->{e.get('to')} carries "
                     f"outcome {oc!r} - the room index does not say who won")
    cc = r.get("rounds_won", 0) + r.get("rounds_lost", 0) + r.get("rounds_unresolved", 0)
    if "rounds_unresolved" not in r:                                       # C
        v.append(f"{name}: no rounds_unresolved field: {len(events)} event(s), "
                 f"rounds_won {r.get('rounds_won')}, rounds_lost {r.get('rounds_lost')} - "
                 f"counted, not assumed, cannot be checked")
    elif cc != len(events):
        v.append(f"{name}: rounds_won+rounds_lost+rounds_unresolved={cc} but "
                 f"{len(events)} event(s)")
    elif (won, lost, unres) != (r.get("rounds_won"), r.get("rounds_lost"), r.get("rounds_unresolved")):
        v.append(f"{name}: stored counts {r.get('rounds_won')}/{r.get('rounds_lost')}/"
                 f"{r.get('rounds_unresolved')} but its events resolve {won}/{lost}/{unres}")
    ev = str(r.get("outcome_basis", r.get("outcome_evidence")))            # D
    unbased = ev == "none" or ev.startswith("inferred:") or ev == "None"
    if r.get("rounds_won", 0) > 0 and ev not in ("read:room_counter",
                                                 "read:room_counter+ready_tally"):
        v.append(f"{name}: rounds_won {r.get('rounds_won')} with outcome_basis {ev!r}")
    if r.get("outcome_term") in WIN_TERMS and unbased:
        v.append(f"{name}: outcome_term {r.get('outcome_term')!r} with outcome_basis {ev!r} - "
                 f"a win-shaped term on an unobserved result")
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", nargs="?", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = a.run_dir or newest_run_dir()
    if not d or not os.path.isdir(d):
        print(f"nothing to check: no run dir ({d})", file=sys.stderr)
        return 2
    rows = rows_of(d)
    if not rows:
        print(f"nothing to check: {os.path.basename(d)} stores no rows "
              f"({', '.join(sorted(os.listdir(d))) or 'empty dir'})", file=sys.stderr)
        return 2
    row_basis, ev_basis, guessed, violations = {}, {}, 0, []
    for name, r in rows:
        rb = str(r.get("outcome_basis", r.get("outcome_evidence")))
        row_basis[rb] = row_basis.get(rb, 0) + 1
        for e in (r.get("outcome_events") or []):
            if isinstance(e, dict):
                b = e.get("outcome_basis", e.get("outcome_source"))
                k = "unresolved" if e.get("outcome") is None else f"read:{b}"
                ev_basis[k] = ev_basis.get(k, 0) + 1
        row_v = check_row(name, r)
        if any("unobserved result" in line or "rounds_won" in line for line in row_v):
            guessed += 1                       # a row whose reward carries a win-shaped term
        violations += row_v                   # on a basis of none / inferred:
    rep = {"run_dir": os.path.basename(d), "rows": len(rows), "violations": len(violations),
           "guessed_payout_rows": guessed, "rows_by_outcome_basis": row_basis,
           "events_by_basis": ev_basis, "detail": violations}
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        print(f"{rep['run_dir']}: {len(rows)} row(s), {rep['violations']} violation(s), "
              f"{guessed} row(s) paying a win on none/inferred:")
        for k in sorted(row_basis):
            print(f"  rows outcome_basis {k}: {row_basis[k]}")
        for k in sorted(ev_basis):
            print(f"  events {k}: {ev_basis[k]}")
        for line in violations[:40]:
            print(f"  VIOLATION {line}")
        if len(violations) > 40:
            print(f"  ... {len(violations) - 40} more")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
