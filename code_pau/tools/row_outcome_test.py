#!/usr/bin/env python3
"""Does a row that saw a round boundary still say `outcome_term: "absent"`?

The defect: `train_win.py` wrote the module constant `OUTCOME_TERM` into every row, so run
20261205-173858 g1i0r0 carried `outcome_term: "absent"` beside `rounds_won: 1` while its log printed
`ROOM_CHANGE 29->... -> round won`. `tools/row_outcome.py` builds the term from the boundaries the
episode saw (classified by `outcome_events.round_boundary`, which has its own fixture test) plus one
READY-screen tally read. This test holds the claim - "a completed round can never be absent" - against
the module and against the writer in `train_win.py` read as text, so an edit back to the constant
fails here.

    python3 tools/row_outcome_test.py
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tools import row_outcome as ro   # noqa: E402

FAIL = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{('  ' + detail) if detail else ''}")
    if not ok:
        FAIL.append(name)


# ---- the term, from the boundaries the episode saw ----------------------------------------------
check("no boundary -> absent", ro.outcome([])["term"] == ro.TERM_ABSENT)

adv = ro.event(29, 35, 12.5)                        # arena -> a different arena
check("an arena advance is a boundary", adv is not None and adv["kind"] == "round_advance",
      json.dumps(adv))
check("one boundary -> not absent (a completed round cannot be absent)",
      ro.outcome([adv])["term"] != ro.TERM_ABSENT, ro.outcome([adv])["term"])
check("one boundary -> round_boundary", ro.outcome([adv])["term"] == ro.TERM_ROUND)

end = ro.event(29, 20, 40.0, outcome="lost")        # arena -> rMatchStats
check("arena -> rMatchStats is a match end", end is not None and end["kind"] == "round_match_end")
check("the caller's own won/lost reading rides beside the classified kind",
      end["outcome"] == "lost" and end["kind"] == "round_match_end")

check("navigation to a menu is NOT a round", ro.event(29, 4, 1.0) is None)
check("menu -> arena is NOT a round either", ro.event(4, 29, 1.0) is None)
check("no room at all is not a round", ro.event(None, 29, 1.0) is None)

two = ro.outcome([adv, end])
check("two boundaries are kept in order",
      [e["from"] for e in two["events"]] == [29, 29] and
      [e["kind"] for e in two["events"]] == ["round_advance", "round_match_end"])
check("a boundary names both rooms, the time and its classifier",
      all(k in two["events"][0] for k in ("from", "to", "at_s", "kind", "source",
                                          "from_name", "to_name")),
      json.dumps(two["events"][0]))

# ---- a match end READ at the window's close ------------------------------------------------------
close_end = ro.close_event(29, 20)
check("a window closing on rMatchStats is a match end", close_end is not None and
      close_end["kind"] == "round_match_end", json.dumps(close_end))
check("it is labelled as read at the close, not as a transition seen in the window",
      close_end.get("at_window_close") is True)
check("it names both rooms", close_end["from"] == 29 and close_end["to"] == 20)
check("a window closing on the arena adds NOTHING (running out of time is not a round end)",
      ro.close_event(29, 29) is None and ro.close_event(29, 35) is None)
check("no room read at all adds nothing", ro.close_event(29, None) is None)
# The other half of that case: the stats screen IS the evidence, so a close on it counts even when
# the window never managed a previous room read - and it says `from: None` rather than inventing one.
_bare = ro.close_event(None, 20)
check("a close on rMatchStats with no previous read is still a match end, from=None",
      _bare is not None and _bare["from"] is None and _bare["to"] == 20, json.dumps(_bare))

# ---- why a played row may still say absent ------------------------------------------------------
note = ro.outcome_note([], -17.0)
check("a row with a fitness and no boundary says why it is absent",
      note is not None and "shaping only" in note, str(note))
check("a row WITH a boundary needs no note", ro.outcome_note([adv], 5.0) is None)
check("a row with no fitness needs no note either", ro.outcome_note([], None) is None)

# ---- the tally is only worth a grab at a match end ----------------------------------------------
check("an arena advance does NOT ask for a tally", ro.needs_tally([adv]) is False)
check("a match end DOES ask for a tally", ro.needs_tally([end]) is True)
check("no boundary, no tally", ro.needs_tally([]) is False)
check("a match end read at the close DOES ask for a tally",
      ro.needs_tally([close_end]) is True)

# ---- the tally, when there is one ---------------------------------------------------------------
with_tally = ro.outcome([adv], {"ready": True, "yellow": 1, "orange": 0})
check("a READY tally on top of a boundary -> round_boundary+tally",
      with_tally["term"] == ro.TERM_ROUND_TALLY, with_tally["term"])
check("the tally is carried as read", with_tally["tally"]["yellow"] == 1)

failed_tally = ro.outcome([adv], {"ready": None, "why": "grab failed"})
check("a FAILED tally does not downgrade the boundary, and keeps its why",
      failed_tally["term"] == ro.TERM_ROUND and "grab failed" in failed_tally["tally"]["why"],
      failed_tally["term"])
check("no tally at all -> the boundary alone",
      ro.outcome([adv], None)["term"] == ro.TERM_ROUND and ro.outcome([adv], None)["tally"] is None)

# ---- the writer in train_win.py, read as text ---------------------------------------------------
src = (HERE.parent / "train_win.py").read_text()
row = re.search(r'"tag": tag, "gen": _row_gen.*?"run_validity": VALIDITY,\n', src, re.S)
check("the episode row block was found", row is not None)
if row:
    body = row.group(0)
    check("the row's outcome_term is NOT the module constant",
          '"outcome_term": OUTCOME_TERM' not in body)
    check("the row computes its term per episode", '"outcome_term": _oc["term"]' in body)
    check("the row carries its evidence",
          '"outcome_events": _oc["events"]' in body and '"outcome_tally": _oc["tally"]' in body)
check("a boundary is recorded when it is seen (not inferred at the end)",
      "_ev = _ro.event(prev_room, _room" in src and "outcome_events.append(_ev)" in src)
check("the tally is read only at a match end",
      "_ro.tally_read(mgr.iid) if _ro.needs_tally(outcome_events) else None" in src)
check("meta.json names the run default as a default",
      re.search(r'"outcome_term_default": OUTCOME_TERM', src) is not None)
check("the row's validity is the row's own label", '"validity": row_validity(' in src)
check("the window close is read for a match end",
      "_close_ev = _ro.close_event(prev_room, read_room_now(mgr.iid))" in src)
check("the row says which kind of fitness it carries",
      '"fitness_kind": ("shaping+outcome" if _oc["events"] else "shaping-only")' in src)
check("the row says why an absent term still has a fitness",
      '"outcome_note": (_ro.outcome_note(' in src)

# ---- READ OR INFERRED: the basis on the row (supervisor 2026-12-05T22:33Z) ----------------------
check("no boundary, no round on the reward side -> basis none",
      ro.outcome([])["basis"] == ro.BASIS_NONE, ro.outcome([])["basis"])
check("a boundary in the window -> read:room_counter",
      ro.outcome([adv])["basis"] == ro.BASIS_READ_ROOM)
check("a boundary plus a READY tally -> read:room_counter+ready_tally",
      ro.outcome([end], {"ready": True, "yellow": 2, "orange": 0,
                         "source": "scripts/tally.py:read(decoder=pillow)"})["basis"]
      == ro.BASIS_READ_TALLY)
check("a tally that was NOT drawn leaves the basis at the boundary",
      ro.outcome([end], {"ready": False, "yellow": 0, "orange": 0})["basis"] == ro.BASIS_READ_ROOM)
inf = ro.outcome([], inferred_rounds=1)
check("rounds only on the reward side -> inferred, and named as inferred",
      inf["basis"] == ro.BASIS_INFERRED and "INFERRED" in inf["source"], inf["source"])
check("an inferred round still does NOT invent a boundary: the term stays absent",
      inf["term"] == ro.TERM_ABSENT and inf["events"] == [])
check("every basis is one of the four allowed values",
      all(ro.outcome(args).get("basis") in ro.BASES for args in ([], [adv], [end]))
      and ro.BASIS_READ_TALLY in ro.BASES)

# ---- the tally reader decodes WITHOUT ffmpeg (absent on the farm) ---------------------------------
try:
    import numpy as _np
    from PIL import Image as _Image
    import tempfile as _tf

    def _png(path, colour=(166, 166, 0), yellow_bars=2):
        a = _np.zeros((200, 320, 3), dtype=_np.uint8)
        for who, (x0, y0, x1, y1) in ro._load_tally().RECTS.items():
            col = colour if who == "yellow" else ro._load_tally().COLOURS["orange"]
            if who == "yellow":
                for b in range(yellow_bars):          # each bar: 2 columns x 11 rows
                    a[y0 + 3:y0 + 14, x0 + 3 + b * 6:x0 + 5 + b * 6] = col
            else:
                a[y0 + 3:y0 + 6, x0 + 3] = col        # 3 px only: counts as drawn, never as a bar
        _Image.fromarray(a).save(path)

    _d = _tf.mkdtemp(prefix="ro_tally_")
    _two, _none = _d + "/two.png", _d + "/fault.png"
    _png(_two)
    _png(_none, colour=(255, 0, 0), yellow_bars=2)     # the planted fault: wrong colour
    _m = ro._load_tally()
    check("the pillow decoder reads a PNG with no ffmpeg in the path",
          _m._decode_pillow(_two) is not None and _m._decode_pillow(_two).shape[1] == 320)
    _r2 = _m.read(_m._decode_pillow(_two))
    check("two drawn bars read as yellow=2 with the HUD up", _r2["yellow"] == 2 and _r2["ready"],
          json.dumps(_r2))
    _rf = _m.read(_m._decode_pillow(_none))
    check("PLANTED FAULT: a glyph of the wrong colour is not a bar (ready False)",
          _rf["ready"] is False and _rf["yellow"] == 0, json.dumps(_rf))
    check("load() names its decoder", _m.load(_two) is not None and _m.DECODER in ("pillow", "ffmpeg"),
          f"decoder={_m.DECODER}")
except ImportError:
    check("pillow present (the farm venv has it; ffmpeg is NOT installed there)", False,
          "PIL/numpy missing")

# ---- the wiring in train_win: the row carries the basis and what the reward side counted ----------
check("the row writes the basis", '"outcome_basis": _oc["basis"]' in src)
# The reward side must no longer count rounds it did not observe (critic 65a7ecf): the row's counts
# come from its events, and a boundary nobody resolved is counted as unresolved, not as a win.
check("the row's counts come from its events", "_ro.outcome_counts(outcome_events)" in src)
check("the row carries the unresolved boundary count", '"rounds_unresolved": _rounds_unres' in src)
check("the winner colour has no default", "ME_YELLOW = None" in src)
check("a missing winner colour yields no winner", "if me_yellow is None:\n        return None" in src)
check("the event is recorded whether or not it pays",
      "_ev = _ro.event(prev_room, _room, time.time() - t0, _rc_now," in src)

print(f"\n{len(FAIL)} failure(s)" + (": " + ", ".join(FAIL) if FAIL else ""))
sys.exit(1 if FAIL else 0)
