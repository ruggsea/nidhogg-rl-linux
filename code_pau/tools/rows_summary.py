"""Summarise the episode rows of a run directory (or the newest one).

    python3 tools/rows_summary.py                      # newest run dir
    python3 tools/rows_summary.py results/runs/<dir>
    python3 tools/rows_summary.py --all                # every run dir with rows, newest first

Counts what the protocol asks for, and applies the SAMPLE FLOOR ruled on 2026-12-05:

- **The valid count is taken from the row's `validity` field, never from `exit`.** `exit` says how the
  window closed (`window-complete` is true of good and bad rows alike). A row that exited
  `window-complete` with `validity: invalid:not-live` is a failure and is counted as one.
- **Every row carries the floor verdict.** A row counts only if `id_change.n_pos >= 50` (~1 s at the
  measured 48 Hz) and `id_change.live` is true; below that it is counted as
  `invalid:window-aborted` and its `fitness` enters no per-instance average. The recorded `validity`
  is still printed beside it, so a row that the writer called valid but the floor rejects shows up as
  `FLOOR-CONFLICT` instead of disappearing.
- **Per-instance averages are computed twice**, once over the raw rows and once with the floor, so the
  difference the floor makes is visible rather than asserted.

What this cannot do: recover the number the trainer printed for an invalid episode. Rows carry
`fitness: None` whenever the episode was not scored (`fitness_note: not-scored: …`), so an invalid
row that the trainer nevertheless averaged (e.g. `fit=3.0`) left no trace here. The floor has to be
applied inside the trainer to stop that; this file only makes the tally agree with the ruling.
"""
import argparse
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent   # ~/nf-p/pau86

FLOOR_N = 50          # samples; 50 is ~1 s at the measured 48 Hz (2158 samples / 45 s)
_LIVE_CONFLICTS = 0   # rows where the three liveness fields disagree (must stay 0)
_LIVE_MISSING = 0     # rows carrying no liveness field at all (schema before 2026-12-05T07:5xZ)


def live_of(r):
    """The row's liveness from the ONE canonical field, with a fallback for the old schema.

    The row writes `live` (with `live_basis` saying how it was computed). Before
    2026-12-05T07:5xZ it wrote the value only as `id_live` (plus a copy inside `id_change`),
    so `.get("live")` was None on every row and the tally and the floor disagreed about all of
    them (orchestrator 07:35Z). All three are read so a disagreement is counted instead of
    hidden; a row carrying none is `live-missing`, not `False`, because a field it never had is
    not a failed liveness test.
    """
    global _LIVE_CONFLICTS, _LIVE_MISSING
    ic = (r.get("id_change") or {}).get("live")
    top = r.get("live")
    alias = r.get("id_live")
    vals = [v for v in (top, alias, ic) if v is not None]
    if len(set(bool(v) for v in vals)) > 1:
        _LIVE_CONFLICTS += 1
    if not vals:
        _LIVE_MISSING += 1
        return None
    for v in (top, alias, ic):
        if v is not None:
            return bool(v)
    return None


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


def floor_verdict(r):
    """(long_enough, live, n_pos) for one row: the two independent terms of the 2026-12-05 ruling."""
    ic = r.get("id_change") or {}
    n = ic.get("n_pos")
    if n is None:
        n = r.get("samples") or 0
    # A ROW CARRIES ONE LIVENESS FIELD, `live`, READ BY `live_of()` ABOVE. Until
    # 2026-12-05T07:5xZ the value appeared only as `id_change.live` and the row-level `id_live`,
    # so `r.get("live")` returned None - the reading that produced "live is None on all five
    # rows" and made the tally and the floor disagree about every row (orchestrator 07:35Z).
    # The old keys still work for old rows; a row with none is counted `live-missing`, not called
    # a violation for a field it never had.
    live = live_of(r)
    return (n >= FLOOR_N), (True if live is None else live is True), n


def tally_label(r):
    """The label the tally counts.

    Below the sample floor the row is a window abort whatever the writer said. Above it, the writer's
    label stands: a long window that failed the liveness test is `invalid:not-live` (the fighter
    really did not travel), not an abort.
    """
    long_enough, _live, _n = floor_verdict(r)
    if not long_enough:
        return "invalid:window-aborted"
    return str(r.get("validity") or "?")


def instance_means(rows, apply_floor):
    """{(gen, ind): (mean, n)} over rows that carry a number, with or without the floor."""
    acc = {}
    for r in rows:
        if r.get("fitness") is None:
            continue
        if apply_floor:
            long_enough, live, _n = floor_verdict(r)
            if not (long_enough and live):
                continue
        key = (r.get("gen"), r.get("ind"))
        acc.setdefault(key, []).append(float(r["fitness"]))
    return {k: (sum(v) / len(v), len(v)) for k, v in acc.items()}


def summarise(path, show=6):
    rows = rows_of(path)
    labels = [tally_label(r) for r in rows]
    recorded = [str(r.get("validity") or "?") for r in rows]
    valid = sum(1 for v in recorded if v.startswith("valid"))       # from the writer's field
    aborted = sum(1 for v in labels if v == "invalid:window-aborted")
    notlive = sum(1 for v in labels if v == "invalid:not-live")
    other = len(rows) - valid - aborted - notlive
    conflict = sum(1 for v, lab in zip(recorded, labels)
                   if v.startswith("valid") and lab == "invalid:window-aborted")
    # the floor's teeth: a row that carries a NUMBER while being short or not live would enter an
    # average, so it is counted and shouted about here rather than silently averaged.
    violations = 0
    for r in rows:
        if r.get("fitness") is None:
            continue
        long_enough, live, _n = floor_verdict(r)
        if not (long_enough and live):
            violations += 1
    reward = sum(1 for r in rows if r.get("fitness") is not None)

    before = instance_means(rows, apply_floor=False)
    after = instance_means(rows, apply_floor=True)

    print(f"{path}  rows={len(rows)}  valid:*={valid}  window-aborted={aborted}  "
          f"not-live={notlive}  other-invalid={other}  non-null fitness={reward}  "
          f"floor-violations={violations}  live-conflicts={_LIVE_CONFLICTS}  "
          f"live-missing={_LIVE_MISSING}")
    for key in sorted(before, key=lambda k: (k[0] if k[0] is not None else -1,
                                             k[1] if k[1] is not None else -1)):
        b, bn = before[key]
        a, an = after.get(key, (None, 0))
        print("   inst g{}i{}  fit before={:.3f} (n={})  after={} (n={})".format(
            key[0], key[1], b, bn, "none" if a is None else f"{a:.3f}", an))
    if violations:
        print(f"   FLOOR-VIOLATION {violations} numbered row(s) are below the {FLOOR_N}-sample floor "
              f"or not live; they are excluded from the 'after' averages above")
    if conflict:
        print(f"   FLOOR-CONFLICT {conflict} row(s) written valid:* are below the {FLOOR_N}-sample "
              f"floor; the valid:* count above is the writer's, not the tally's")
    shown = list(zip(rows, labels))
    for r, lab in (shown[-show:] if show > 0 else []):
        tag = r.get("tag", "?")
        print("   {:10s} tally={:22s} written={:22s} n={:5s} fitness={} samples={} "
              "kills={} deaths={} span={}".format(
                  str(tag), lab, str(r.get("validity")), str((r.get("id_change") or {}).get("n_pos")),
                  r.get("fitness"), r.get("samples"), r.get("kills"), r.get("deaths"),
                  r.get("id_me_span")))
    if _LIVE_CONFLICTS:
        print(f"   LIVE-CONFLICT {_LIVE_CONFLICTS} row(s): `live`, `id_live` and `id_change.live` "
              f"disagree; the row's `live_basis` names the numbers behind the canonical value")
    if _LIVE_MISSING:
        print(f"   LIVE-MISSING {_LIVE_MISSING} row(s): no `live`/`id_live`/`id_change.live` at all "
              f"(schema before the 2026-12-05 one-field fix); they are not counted as not-live")
    return len(rows), valid, aborted, notlive, other, reward, violations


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
    total = [0, 0, 0, 0, 0, 0, 0]
    for p in paths:
        if not os.path.exists(p):
            print(f"{p}: missing")
            continue
        t = summarise(p, args.show)
        total = [a + b for a, b in zip(total, t)]
    if len(paths) > 1:
        print(f"TOTAL rows={total[0]} valid:*={total[1]} window-aborted={total[2]} "
              f"not-live={total[3]} other-invalid={total[4]} non-null fitness={total[5]} "
              f"floor-violations={total[6]}"
              f"   (floor {FLOOR_N} samples and live)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
