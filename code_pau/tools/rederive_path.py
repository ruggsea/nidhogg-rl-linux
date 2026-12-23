#!/usr/bin/env python3
"""Re-derive a run's `path_px` from the watch it persisted, under the frozen rule (f6ead71).

Why: `docs/PROTOCOL.md` needs a number to be checkable against the inputs it came from, and the
travel rule's own bar is 150 px, so a row at 160 px that cannot be re-derived decides nothing. This
is the instrument for that, and the only one: it reads the run's own two files and applies the rule
as written - sum |dx| over samples, steps above JUMP_PX excluded and counted.

    python3 tools/rederive_path.py <run_dir> [--quiet]

Reports one line per row: the row's `path_px`, the recomputed value, the stride, and MATCH / LOWER /
RAISED. A stride above 1 can only understate the path (fewer samples, bigger steps that look like
jumps), so `LOWER` is expected for old rows and is evidence the file is not sufficient; `MATCH` is
the state after 2026-12-05T10:5xZ, when the cap was raised so a whole episode is stored at stride 1.

Exit code 0 when every row with a probe matches to 0.5 px, 1 otherwise.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.travel import JUMP_PX  # noqa: E402


def path_of(xs, jump=JUMP_PX):
    """The frozen rule: sum |dx|, a step above `jump` excluded and counted."""
    total, n, jumps, worst = 0.0, 0, 0, 0.0
    for i in range(1, len(xs)):
        d = abs(xs[i] - xs[i - 1])
        if d > jump:
            jumps += 1
            continue
        total += d
        n += 1
        worst = max(worst, d)
    return total, n, jumps, worst


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    run = argv[1]
    quiet = "--quiet" in argv
    rows = {}
    with open(os.path.join(run, "episodes.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            rows[r.get("tag")] = r
    bad, seen, match = 0, 0, 0
    with open(os.path.join(run, "arrays.jsonl")) as f:
        for line in f:
            a = json.loads(line)
            r = rows.get(a.get("tag"))
            if r is None:
                print("%-9s no row in episodes.jsonl" % a.get("tag"))
                bad += 1
                continue
            if r.get("path_px") is None:
                print("%-9s row has no path_px (pre-rule row)" % a.get("tag"))
                continue
            seen += 1
            got, n, jumps, worst = path_of(a.get("me_x") or [])
            row = float(r["path_px"])
            delta = got - row
            if abs(delta) <= 0.5:
                state = "MATCH"
                match += 1
            else:
                state = "LOWER" if delta < 0 else "RAISED"
                bad += 1
            if not quiet or state != "MATCH":
                print("%-9s row path_px=%8.1f recomputed=%8.1f delta=%+7.1f stride=%s jumps=%d "
                      "max_step=%.1f n=%d -> %s%s"
                      % (a.get("tag"), row, got, delta, a.get("stride"), jumps, worst, n, state,
                         "" if state == "MATCH" else
                         "  (the file cannot re-derive this row; a stride > 1 understates)"))
    print("%d rows with a persisted watch: %d match the rule to 0.5 px, %d do not" % (seen, match, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
