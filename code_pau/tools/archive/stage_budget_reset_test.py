#!/usr/bin/env python3
"""The reset's work runs on its own 300 s stage clock, not on the previous episode's expired one.

WHY (2026-12-05T03:04-03:09Z, cycle 2 of logs/soak_loop_20261205-025051.log): `stage()` is what starts the
stage budget (`STAGE_MAX`, enforced by `_arm_stage_remaining`), and the reset path never called it. Episode
g0i1r2 ended 03:04:48, the reset relaunched the pool at 03:08:10, `ensure_entry` found the fresh instance
live-but-empty-floored and relaunched it, and at 03:09:50 - 300 s after the STALE acquire stage started -
the run died with `STALL stage=acquire: identity test (jump, then x-rate) ... used 300s - exiting 3` while
inside `start_ids`. The budget is per piece of work; the reset is a piece of work.

cmd:      cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh && python3 tools/stage_budget_reset_test.py
falsifier: with the stale clock (no `stage()` call) `_arm_stage_remaining()` leaves under 15 s of budget -
check 2 below asserts exactly that - and the run then dies mid-relaunch as it did at 03:09:50.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as tw  # noqa: E402


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    # 1. the stale world: a stage that started 290 s ago leaves almost nothing (that is what killed cycle 2)
    tw._STAGE[0] = "acquire: identity test (jump, then x-rate)"
    tw._STAGE_T[0] = time.time() - (tw.STAGE_MAX - 10.0)
    tw._arm_stage_remaining()
    stale = tw._LIMIT[0]
    check("a nearly expired stage leaves < 15 s", stale < 15.0, f"left {stale:.1f}s")

    # 2. the fix: naming the reset's work gives it the full budget
    tw.stage("reset: entry")
    tw._arm_stage_remaining()
    fresh = tw._LIMIT[0]
    check("naming the reset's work restores the budget", fresh > 200.0, f"left {fresh:.1f}s")
    check("...and the stage name says so", tw._STAGE[0] == "reset: entry", tw._STAGE[0])

    # 3. and the two names are actually in reset_all, in order (source, because launching a game here is
    #    not something a test may do)
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "train_win.py")).read()
    body = src.split("def reset_all(", 1)[1].split("\ndef ", 1)[0]
    check("reset_all names the pool relaunch", 'stage("reset: relaunch pool")' in body)
    check("reset_all names the entry, after the launch",
          'stage("reset: entry")' in body
          and body.index('stage("reset: entry")') > body.index("m.launch()"))

    # leave the module as we found it
    tw._STAGE[0] = None
    tw._STAGE_T[0] = time.time()
    tw._LIMIT[0] = tw.STALL_S
    print("STAGE BUDGET ON RESET:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
