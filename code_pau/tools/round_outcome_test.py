#!/usr/bin/env python3
"""Does a row that saw a round boundary still say `outcome_term: "absent"`?

The defect this checks: `train_win.py` wrote the module constant `OUTCOME_TERM` into every row, so run
20261205-173858 g1i0r0 carried `outcome_term: "absent"` beside `rounds_won: 1` and the log printed
`ROOM_CHANGE 29->... -> round won`. `tools/round_outcome.py` computes the term from the transitions
the episode saw. This test holds the claim - "a completed round can never be absent" - against the
module, and against the writer in `train_win.py` read as text, so an edit that goes back to the
constant fails here.

    python3 tools/round_outcome_test.py
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tools import round_outcome as ro   # noqa: E402

FAIL = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{('  ' + detail) if detail else ''}")
    if not ok:
        FAIL.append(name)


# ---- the term, from the transitions the episode saw ---------------------------------------------
check("no transition -> absent", ro.outcome([])["term"] == ro.TERM_ABSENT)

one = ro.outcome([ro.event(29, 30, 12.5, "won")])
check("one transition -> not absent (a completed round cannot be absent)",
      one["term"] != ro.TERM_ABSENT, one["term"])
check("one transition -> room_change", one["term"] == ro.TERM_ROOM)

two = ro.outcome([ro.event(26, 29, 3.0, "lost"), ro.event(29, 30, 40.0, "won")])
check("two transitions keep both, in order",
      [e["from"] for e in two["events"]] == [26, 29] and [e["outcome"] for e in two["events"]] == ["lost", "won"])

e = two["events"][0]
check("an event names both rooms, the time and its source",
      all(k in e for k in ("from", "to", "at_s", "outcome", "source", "from_name", "to_name")),
      json.dumps(e))

# ---- the tally, when there is one ---------------------------------------------------------------
with_tally = ro.outcome([ro.event(29, 30, 12.5, "won")], {"ready": True, "yellow": 1, "orange": 0})
check("a READY tally on top of a transition -> room_change+tally",
      with_tally["term"] == ro.TERM_ROOM_TALLY, with_tally["term"])
check("the tally is carried as read", with_tally["tally"]["yellow"] == 1)

failed_tally = ro.outcome([ro.event(29, 30, 12.5, "won")], {"ready": None, "why": "grab failed"})
check("a FAILED tally does not downgrade the transition, and keeps its why",
      failed_tally["term"] == ro.TERM_ROOM and "grab failed" in failed_tally["tally"]["why"],
      failed_tally["term"])

no_tally = ro.outcome([ro.event(29, 30, 12.5, "won")], None)
check("no tally at all -> the transition alone",
      no_tally["term"] == ro.TERM_ROOM and no_tally["tally"] is None)

# ---- the writer in train_win.py, read as text ---------------------------------------------------
src = (HERE.parent / "train_win.py").read_text()
row = re.search(r'"tag": tag, "gen": _row_gen.*?"run_validity": VALIDITY,\n', src, re.S)
check("the episode row block was found", row is not None)
if row:
    body = row.group(0)
    check("the row's outcome_term is NOT the module constant",
          '"outcome_term": OUTCOME_TERM' not in body)
    check("the row computes its term per episode",
          '"outcome_term": _oc["term"]' in body)
    check("the row carries its evidence",
          '"outcome_events": _oc["events"]' in body and '"outcome_tally": _oc["tally"]' in body)
check("the transition is recorded when it is seen (not inferred at the end)",
      "outcome_events.append(_ro.event(prev_room, _room" in src)
meta = re.search(r'"outcome_term_default": OUTCOME_TERM', src)
check("meta.json names the run default as a default", meta is not None)
check("the row's validity is the row's own label", '"validity": row_validity(' in src)

print(f"\n{len(FAIL)} failure(s)" + (": " + ", ".join(FAIL) if FAIL else ""))
sys.exit(1 if FAIL else 0)
