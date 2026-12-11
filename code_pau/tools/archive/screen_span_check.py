#!/usr/bin/env python3
"""Read run rows and logs, and print what the OLD and the NEW main-screen rule say about each.

No game, no probe, no key press: this only re-judges episodes that already happened. The point
is to prove the fix on the rows that failed instead of spending a launch on it.

    python3 tools/screen_span_check.py results/runs/<run-dir> [more run dirs ...]

OLD  = train_state.screen_kind, imported nowhere: `max(|me_x|, |them_x|) > 1200` -> menu.
NEW  = train_win.main_screen(me_span, them_span, me_x, them_x, room, ident).

Where a row does not store raw coordinates (it stores spans), the coordinate the old rule used is
taken from the log's DISCARDED line for that row, and from me_span_range[1] otherwise; a missing
opponent coordinate is printed as `-` and the old rule is then decided on what the log has.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from train_win import main_screen, SCREEN_WIDTH_PX, MENU_LOGO_BAND   # noqa: E402

DISCARD = re.compile(r"(?P<tag>g\d+i\d+r\d+): DISCARDED - .*MAIN SCREEN.*?"
                     r"me_x=(?P<me>[-\d.]+), them_x=(?P<them>[-\d.]+)")


def log_coords(path):
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, errors="replace"):
        m = DISCARD.search(line)
        if m:
            out[m.group("tag")] = (float(m.group("me")), float(m.group("them")))
    return out


def rows_of(run):
    path = os.path.join(run, "episodes.jsonl")
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path) if l.strip()]


def old_verdict(me_x, them_x):
    xs = [x for x in (me_x, them_x) if x is not None]
    return (max(abs(x) for x in xs) > 1200.0) if xs else None


def main(argv):
    print(f"arena/screen width {SCREEN_WIDTH_PX:.0f} px, logo band "
          f"{MENU_LOGO_BAND[0]:.0f}-{MENU_LOGO_BAND[1]:.0f}, fighter press max 60 px")
    for run in argv:
        rows = rows_of(run)
        log = os.path.join(os.path.dirname(run.rstrip("/")),
                           "train_shaping_" + os.path.basename(run.rstrip("/").split("-p")[0])
                           .replace("-", "T", 1) + "Z.log")
        coords = log_coords(log if os.path.exists(log) else "")
        print(f"\n== {os.path.basename(run.rstrip('/'))}  rows={len(rows)}  log={os.path.basename(log)}")
        flips = 0
        for r in rows:
            tag = r.get("tag")
            span = r.get("me_span_range") or [None, None]
            # coordinates only where the log recorded them: inventing one from a span end is how
            # the old rule got its false positives in the first place
            me_x, them_x = coords.get(tag, (None, None))
            new, why = main_screen(span[-1], r.get("opp_span"), me_x, them_x, r.get("room"),
                                   {"consistent": r.get("consistent"),
                                    "key_d_delta": r.get("key_d_delta")})
            old = old_verdict(me_x, them_x)
            flip = (old is True and new is False)
            flips += 1 if flip else 0
            print(f"  {tag:8s} room={r.get('room')} me_span={span[0]:.0f}..{span[-1]:.0f} "
                  f"opp_span={r.get('opp_span')} me_x={me_x} them_x={them_x} "
                  f"| OLD={'menu' if old else ('arena' if old is False else '-')} "
                  f"NEW={'menu' if new else 'arena'} | {why} "
                  f"| key_d={r.get('key_d_delta')} | {r.get('validity')}"
                  + ("  <-- FLIP" if flip else ""))
        print(f"  flipped by the fix: {flips} of {len(rows)}")
    print("\n-- menu branch control, from the recorded band (no such row exists on disk: 0 rows in "
          "any run were classified menu, so the negative side has no live case yet) --")
    for me_x, them_x, room in ((1300.0, 1350.0, 17), (1300.0, 1350.0, 29)):
        new, why = main_screen(0.0, 0.0, me_x, them_x, room, None)
        print(f"  me_x={me_x} them_x={them_x} room={room} -> {'menu' if new else 'arena'} ({why})")
    for span in (1800.0, 1943.0):
        new, why = main_screen(span, 0.0, 900.0, 1000.0, 17, None)
        print(f"  me_span={span} room=17 -> {'menu' if new else 'arena'} ({why})")


if __name__ == "__main__":
    main(sys.argv[1:])
