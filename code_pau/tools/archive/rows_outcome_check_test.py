#!/usr/bin/env python3
"""The checker must fail on tonight's rows and pass on rows that are actually based.

Run: python3 code_pau/tools/rows_outcome_check_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "rows_outcome_check.py")

# The shape measured on disk 2026-12-05T23:4xZ, before the fix: `room_change_round` defaulted
# `me_yellow` to True and no caller passed it, so an arena index that moved right was declared a win.
TONIGHT = {"tag": "g0i0r1", "outcome_term": "round_boundary", "outcome_evidence": "read:room_counter",
           "rounds_won": 1, "rounds_lost": 0,
           "outcome_events": [{"kind": "round_advance", "from": 29, "to": 30, "at_s": 12.3,
                               "advanced_right": True, "outcome": "won"}]}
BASED = {"tag": "g0i0r0", "outcome_term": "round_boundary", "outcome_evidence": "read:room_counter",
         "rounds_won": 0, "rounds_lost": 1, "rounds_unresolved": 0,
         "outcome_events": [{"kind": "round_match_end", "from": 29, "to": 20, "at_s": 28.9,
                             "outcome": "lost", "outcome_basis": "left-arena"}]}
UNRESOLVED = {"tag": "g0i0r2", "outcome_term": "round_boundary", "outcome_evidence": "read:room_counter",
              "rounds_won": 0, "rounds_lost": 0, "rounds_unresolved": 1,
              "outcome_events": [{"kind": "round_advance", "from": 29, "to": 30, "at_s": 9.1,
                                  "outcome": None, "outcome_basis": None}]}
PLANTED = {"tag": "g0i0r3", "outcome_term": "round_boundary", "outcome_evidence": "read:room_counter",
           "rounds_won": 1, "rounds_lost": 0, "rounds_unresolved": 0,
           "outcome_events": [{"kind": "round_advance", "from": 29, "to": 30, "at_s": 4.4,
                               "outcome": "won", "outcome_basis": "inferred:room_transition_direction"}]}

FAILS = 0


def check(name, dir_rows, want_rc, want_in=None):
    global FAILS
    d = tempfile.mkdtemp(prefix="rowchk_")
    with open(os.path.join(d, "rows.json"), "w") as fh:
        json.dump(dir_rows, fh)
    p = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True)
    ok = p.returncode == want_rc
    if ok and want_in:
        ok = any(s in p.stdout for s in want_in)
    if not ok:
        FAILS += 1
    print(f"{'ok  ' if ok else 'FAIL'} {name}: rc={p.returncode} (want {want_rc})")
    if not ok:
        print(p.stdout.strip() or p.stderr.strip())
    return p.stdout


check("a row with a win claimed from the room index exits 1", [TONIGHT], 1, ["round_advance 29->30"])
check("a row that read the arena exit exits 0", [BASED, UNRESOLVED], 0)
check("a win with an inferred basis exits 1", [PLANTED], 1, ["inferred"])
check("an empty dir has nothing to check", [], 2)
check("a row without rounds_unresolved cannot be checked", [{k: v for k, v in TONIGHT.items()
                                                             if k != "rounds_unresolved"}], 1,
      ["counted, not assumed"])
def check_jsonl(name, lines, want_rc):
    """The shape a real batch writes: episodes.jsonl, one row per line."""
    global FAILS
    d = tempfile.mkdtemp(prefix="rowchk_")
    with open(os.path.join(d, "episodes.jsonl"), "w") as fh:
        for r in lines:
            fh.write(json.dumps(r) + "\n")
    p = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True)
    ok = p.returncode == want_rc
    FAILS += 0 if ok else 1
    print(f"{'ok  ' if ok else 'FAIL'} {name}: rc={p.returncode} (want {want_rc})")


check_jsonl("episodes.jsonl with tonight's guessed win exits 1", [TONIGHT, BASED], 1)
check_jsonl("episodes.jsonl with no guessed win exits 0", [BASED, UNRESOLVED], 0)
check("a row whose stored counts disagree with its events exits 1",
      [dict(BASED, rounds_lost=0, rounds_won=1, rounds_unresolved=0)], 1, ["but its events resolve"])
print("rows_outcome_check_test:", "FAIL" if FAILS else "all checks passed", f"({FAILS} failure(s))")
raise SystemExit(1 if FAILS else 0)
