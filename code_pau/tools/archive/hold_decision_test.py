#!/usr/bin/env python3
"""Item 2 (two-sided travel): the decision's keys go DOWN and stay down until the decision changes.

WHY: `mgr.press(code)` is keydown + 0.12 s + keyup, issued once per HOLD_TICKS=8 samples, so at
~2.5 samples/s the keys were down about 4% of a 45 s window and our fighter travelled 26-84 px
against the liveness floor of 150 px (run 20261204-225848-p1449932: id_me_span 84.0/27.0/29.0).

Case 6 adds PULSE MODE (off by default, `NID_HOLD_MODE=pulse`): the decision's keys are re-issued as
press events every `NID_PULSE_PERIOD` while the decision stays the same. Run 20261205-040517 moved
our fighter 0-141 px in 45 s windows at hold_duty 0.95-0.99, and four of its rows moved exactly 0.0 px
over 2073-2155 samples while the control gate then moved the same fighter 18/52/52/76 px with one
press (log `soak_loop_20261205-040512.log`). A press is the actuator that works on this build; pulse
mode is how the window gives the game presses without changing the decision at sample rate.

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
    duty, _sw, _pulses = tw.hold_stats(0)
    check("duty > 0 while held", duty is not None and duty > 0.5, f"duty={duty}")
    check("hold mode issues no refresh presses", _pulses == 0, f"pulses={_pulses}")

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
    check("reset_hold starts from zero", tw.hold_stats(0) == (None, 0, 0) or tw.hold_stats(0)[1] == 0,
          f"{tw.hold_stats(0)}")

    # 6. PULSE MODE (NID_HOLD_MODE=pulse, off by default): the same decision re-issues the keys as
    # press EVENTS while it stays unchanged. The 45 s windows of run 20261205-040517 moved our
    # fighter 0-141 px at duty 0.95-0.99 while one press from the control gate moved it 18-76 px,
    # so a press is the actuator that works on this build. Falsifier: with pulse mode off (case 5)
    # the count stays 0 and no refresh keydown appears, which is exactly what this case asserts.
    #
    # (Also: the top of _pulse() appears in the row as hold_pulses so the cost is reported.)
    old_mode, old_period = tw.HOLD_MODE, tw.PULSE_PERIOD
    try:
        tw.HOLD_MODE, tw.PULSE_PERIOD = "pulse", 0.01
        rec.downs.clear()
        rec.ups.clear()
        tw.reset_hold(mgr)
        for _ in range(6):
            tw.hold_decision(mgr, 68)
            time.sleep(0.02)
        _duty, sw, pulses = tw.hold_stats(0)
        check("pulse mode presses the decision's keys repeatedly", pulses >= 4, f"pulses={pulses}")
        check("pulse mode still counts ONE switch", sw == 1, f"switches={sw}")
        check("each pulse is a keyup+keydown pair",
              len(rec.ups) >= pulses and len(rec.downs) >= pulses,
              f"downs={len(rec.downs)} ups={len(rec.ups)} pulses={pulses}")
        check("pulse mode holds nothing after release_held",
              (tw.release_held(mgr) or tw._HELD.get(0) in ((), None)), f"{tw._HELD.get(0)}")
    finally:
        tw.HOLD_MODE, tw.PULSE_PERIOD = old_mode, old_period

    # 7. WHICH ACTION the window held, in per cent: the field that answers "the actuator moves 219 px in
    # 2 s at entry, so why did a 45 s window move 0-141 px". A window whose keys are mostly attack and
    # jump holds keys down (duty ~1) and cannot travel. Falsifier: with `_act_tick` never called the
    # dict is empty, which is what a row of the run before this change would report.
    tw.reset_hold(mgr)
    t0 = time.monotonic()
    tw._act_tick(0, 68, t0)              # D_right
    tw._act_tick(0, 68, t0 + 3.0)
    tw._act_tick(0, 70, t0 + 6.0)        # F_attack
    tw._act_tick(0, None, t0 + 8.0)      # IDLE
    tw._act_tick(0, None, t0 + 10.0)     # close the IDLE interval too, or it has 0 s
    pct = tw.act_stats(0)
    check("act_stats names the actions held", set(pct) == {"D_right", "F_attack", "IDLE"}, f"{pct}")
    check("act_stats splits D_right 60 / F_attack 20 / IDLE 20",
          pct == {"D_right": 60.0, "F_attack": 20.0, "IDLE": 20.0}, f"{pct}")
    check("act_stats is in per cent of the window", abs(sum(pct.values()) - 100.0) < 0.2, f"{pct}")
    check("the biggest share comes first", list(pct)[0] == "D_right", f"{list(pct)}")

    print("HOLD DECISION:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
