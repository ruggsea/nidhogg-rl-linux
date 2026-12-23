#!/usr/bin/env python3
"""A fresh instance that never produces a game pid is a failed INSTANCE, not a dead run.

WHY: run results/runs/20261205-013225-p1746539 ended at the first `reset_all`, inside the relaunch:
the alarm stack was
    train_win.py:3063 <module> -> 2981 main -> 99 reset_all -> train_state.py:1397 run_entry ->
    entry_health.py:475 ensure_entry -> 314 relaunch -> nidlinux.py:349 start_ids -> 162 _wait_game_pid
so the python waited for a game pid that never came, the alarm killed the run, and the instance it had
just started stayed up holding :88.

This test touches no game: it stubs nidlinux and only drives the decision path.

cmd:      cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh && python3 tools/game_pid_timeout_test.py
falsifier: against `git show HEAD~1:code_pau/tools/entry_health.py` the same stubbed raise propagates
           out of relaunch() (no GamePidTimeout handling exists), i.e. it reaches the caller and kills
           the run through the alarm.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidlinux as n  # noqa: E402
import tools.entry_health as eh  # noqa: E402


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    # 1. the wait is bounded
    real_gp = n._game_pid
    n._game_pid = lambda i: None
    try:
        t0 = time.time()
        r = n._wait_game_pid(0, timeout=1.0, step=0.2)
        dt = time.time() - t0
    finally:
        n._game_pid = real_gp
    check("_wait_game_pid returns None at its bound", r is None, f"got {r}")
    check("...and does not overshoot", dt < 3.0, f"{dt:.2f}s")

    # 2. the failed launch raises, and kills the instance before it does
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "nidlinux.py")).read()
    body = src.split("def start_ids(", 1)[1].split("\ndef ", 1)[0]
    check("start_ids raises GamePidTimeout", "raise GamePidTimeout(" in body)
    check("start_ids kills the instance first",
          body.index("stop_id(i)") < body.index("raise GamePidTimeout("))

    # 3. relaunch turns that into a bounded False instead of letting it reach the alarm
    real_si, real_sd, real_write, real_read = n.start_ids, n.stop_id, eh._relaunch_write, eh._relaunch_read
    real_snap = eh.snapshot
    n.start_ids = lambda ids, fresh=False: (_ for _ in ()).throw(n.GamePidTimeout("stub: no game pid"))
    n.stop_id = lambda i: None
    eh._relaunch_write = lambda v: None
    eh._relaunch_read = lambda: 0
    eh.snapshot = lambda name, iid=None: {}
    eh._RELAUNCH_N.clear()
    try:
        t0 = time.time()
        r = eh.relaunch(0)
        dt = time.time() - t0
    except Exception as e:
        r, dt = f"raised {type(e).__name__}: {e}", time.time() - t0
    finally:
        n.start_ids, n.stop_id = real_si, real_sd
        eh._relaunch_write, eh._relaunch_read = real_write, real_read
        eh.snapshot = real_snap
        eh._RELAUNCH_N.clear()
    check("relaunch() returns False on GamePidTimeout", r is False, f"got {r!r}")
    check("...quickly, not after a 90 s wait", dt < 10.0, f"{dt:.2f}s")

    print("GAME PID TIMEOUT:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
