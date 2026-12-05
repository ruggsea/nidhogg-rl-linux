#!/usr/bin/env python3
"""Item 2 (two-sided travel): the decision's keys go DOWN and stay down until the decision changes.

WHY: `mgr.press(code)` is keydown + 0.12 s + keyup, issued once per HOLD_TICKS=8 samples, so at
~2.5 samples/s the keys were down about 4% of a 45 s window and our fighter travelled 26-84 px
against the liveness floor of 150 px (run 20261204-225848-p1449932: id_me_span 84.0/27.0/29.0).

cmd:       cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh && python3 tools/hold_decision_test.py
           (set comparisons: the keys go down in the decision's own order, which is not the assertion)
falsifier: with `mgr.press` (the tap path) the same sequence yields a keyup for every keydown inside
           one decision, i.e. duty 0 between decisions; this test asserts the opposite.
"""
import os
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as tw  # noqa: E402


class Rec:
    def __init__(self):
        self.downs = []
        self.ups = []


def main():
    rec = Rec()
    tw._n_keydown = lambda iid, k: rec.downs.append((iid, k))
    tw._n_keyup = lambda iid, k: rec.ups.append((iid, k))
    mgr = types.SimpleNamespace(iid=0)

    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    # 1. inside an arena, a decision puts our key AND its P2 mirror down, once
    tw.read_room_now = lambda iid=0: 29
    tw.reset_hold(mgr)
    check("hold_decision(29, d=68) -> True", tw.hold_decision(mgr, 68) is True)
    check("d and Right are down", set(rec.downs) == {(0, "d"), (0, "Right")}, f"{rec.downs}")
    check("nothing released yet", rec.ups == [], f"{rec.ups}")

    # 2. the same decision again must not re-press (that is the whole point)
    tw.hold_decision(mgr, 68)
    check("same decision does not re-press", set(rec.downs) == {(0, "d"), (0, "Right")}, f"{rec.downs}")
    check("one switch so far", tw.hold_stats(0)[1] == 1, f"{tw.hold_stats(0)}")

    # 3. a changed decision releases the old pair and holds the new one
    tw.hold_decision(mgr, 65)          # a -> Left for P2
    check("a and Left are down", set(rec.downs[-2:]) == {(0, "a"), (0, "Left")}, f"{rec.downs}")
    check("d and Right were released", set(rec.ups) == {(0, "d"), (0, "Right")}, f"{rec.ups}")
    check("two switches", tw.hold_stats(0)[1] == 2, f"{tw.hold_stats(0)}")

    time.sleep(0.05)
    duty, _ = tw.hold_stats(0)
    check("duty > 0 while held", duty is not None and duty > 0.5, f"duty={duty}")

    # 4. outside an arena nothing may be held (rule 2: D/A in a menu are sliders)
    tw.read_room_now = lambda iid=0: 4
    tw.hold_decision(mgr, 68)
    check("outside an arena it releases and presses nothing",
          set(rec.ups) >= {(0, "a"), (0, "Left")} and tw._HELD.get(0) in ((), None),
          f"ups={rec.ups} held={tw._HELD.get(0)}")
    n_before = len(rec.downs)
    tw.hold_decision(mgr, 68)
    check("no new keydown outside an arena", len(rec.downs) == n_before, f"{rec.downs}")

    # 5. release_held clears the state (every exit path calls it)
    tw.read_room_now = lambda iid=0: 29
    tw.hold_decision(mgr, 68)
    tw.release_held(mgr)
    check("release_held clears", tw._HELD.get(0) in ((), None), f"{tw._HELD.get(0)}")
    tw.reset_hold(mgr)
    check("reset_hold starts from zero", tw.hold_stats(0) == (None, 0) or tw.hold_stats(0)[1] == 0,
          f"{tw.hold_stats(0)}")

    print("HOLD DECISION:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
