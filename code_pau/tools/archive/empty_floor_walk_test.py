#!/usr/bin/env python3
"""An arena room with an empty floor WALKS into the match; it does not relaunch the game.

WHY (run 20261205-051642, log logs/soak_loop_20261205-051637.log lines 15-18, verbatim):
    ensure_entry: stuck verdict live (room 29 is an arena); census records=2 ids=[... 5 ids ...]
    ensure_entry: verdict live but the floor is empty (room=30, census 5 records, heights [160.0,
      160.0, 160.0, 160.0, 180.0], 1 at or above y>=170) -> stale live verdict, relaunching
    RELAUNCH-CAP count 1/3 (stage=relaunch)
The three reads of that ONE decision disagreed: the two that gated it saw no record at y>=170, the
third (the one printed) saw 1 of 5 and room 30 where the verdict said 29 - a scroll transition in
flight. The relaunch was a full game restart and 1 of 3 cap units; the walk it refused to try then
took 15.5 s (`live_match after Return +6.5s` -> `enter_match_v2 returned True after 15.5 s`).

cmd:       cd ~/nf-p/pau86 && source env.sh && ~/nf-p/venv/bin/python3 ~/nf-p/code_pau/tools/empty_floor_walk_test.py
falsifier: on the pre-patch code (empty-floor branch calls relaunch and returns False if it fails)
           the same stub world shows relaunch_calls == 1 and the test fails - that is the planted
           fault below: `check("the game is NOT relaunched ...", relaunch_calls == 0)`.
"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import entry_health as eh  # noqa: E402


def main():
    calls = {"relaunch": 0, "emv": 0, "settle": 0, "note_live": 0}
    logs = []

    def bump(k, val=True):
        calls[k] += 1
        return val

    # the world of the failing run: verdict live on an arena room, the census read that decides sees
    # nothing at y>=170 (the print of the read that gated the old branch)
    eh.snapshot = lambda name, iid=0, **kw: {"room": 30, "fv": True}
    eh.stuck = lambda iid=0, **kw: ("live", "room 29 is an arena")
    eh.records_now = lambda iid=0: (0, [(102756, 155, 1781, 160.0)])
    eh.floor_report = lambda iid=0: (0, [160.0, 160.0, 160.0, 160.0], 4)
    eh.relaunch = lambda iid=0: bump("relaunch")
    eh.settle_ready = lambda iid=0: bump("settle")
    eh.live_room = lambda s: True
    eh.drivable_now = lambda iid=0: True
    eh.note_live = lambda iid=0: bump("note_live")
    eh.pid = lambda iid=0: 4242
    eh.ns = types.SimpleNamespace(enter_match_v2=lambda iid=0, verbose=True: bump("emv"))

    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    result = eh.ensure_entry(0, log=lambda m: logs.append(str(m)))
    check("ensure_entry returned True", result is True, f"{result}")
    check("the game is NOT relaunched on an empty floor", calls["relaunch"] == 0, f"relaunch={calls}")
    check("the match walk was tried once", calls["emv"] == 1, f"emv={calls}")
    check("no relaunch settle path ran", calls["settle"] == 0, f"settle={calls}")
    check("the live match was recorded", calls["note_live"] == 1, f"{calls}")

    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry_health.py")).read()
    check("the branch says it walks instead of relaunching",
          "walking into enter_match_v2, NOT relaunching" in src)
    seg = src.split('elif verdict == "live":', 1)[1].split('_st("enter_match_v2 call")', 1)[0]
    check("that branch calls no relaunch()", "relaunch(" not in seg, seg.count("relaunch("))
    check("that branch logs the read that decided it", "NOT relaunching" in seg)
    # NOT DECORATIVE (critic 2026-12-05T06:5xZ): the old form ORed in `'elif verdict == "live":' in
    # src`, which is true whenever the branch exists, so it passed on any code. Assert the one read
    # is the first statement of the branch and that the branch tests its own result.
    check("one floor_report call opens that branch, and n_floor decides it",
          'elif verdict == "live":\n        n_floor, heights, n_recs = floor_report(iid)' in src
          and "if n_floor == 0:" in src)

    # ---- the two defects the critic found around this one, same shape: a decision from two reads ----
    # (a) stuck(): the room must come from the caller's read, not a second one.
    seen = {"snapshot": 0}
    eh.snapshot = lambda tag, iid=0, **kw: (seen.__setitem__("snapshot", seen["snapshot"] + 1),
                                            {"room": 29})[1]
    eh.read_xy = lambda iid=0: (1.0, 2.0)
    v_given = eh.stuck(0, room=29, xy=(1.0, 2.0))
    check("stuck() with a room given reads the screen zero times", seen["snapshot"] == 0,
          f"snapshot calls={seen['snapshot']}")
    check("stuck() with a room given still returns the arena verdict", v_given[0] == "live", str(v_given))

    # (b) records_now(): the count is the census length, not a cap of 2. Run in a FRESH interpreter:
    # replacing sys.modules["train_win"] inside this process is not reliable because the ensure_entry
    # call above already imported the real module (a fresh process measured the same code at 5).
    import subprocess
    code = (
        "import sys, types; sys.path.insert(0, %r)\n"
        "from tools import entry_health as eh\n"
        "f = types.ModuleType('train_win')\n"
        "f._census_pair = lambda iid=0: ({'x':1.0},{'x':2.0},{'ids':[1,2,3,4,5]})\n"
        "sys.modules['train_win'] = f\n"
        "print(eh.records_now(0)[0])\n" % (os.path.dirname(os.path.dirname(os.path.abspath(__file__))),)
    )
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    check("records_now() reports the whole census (5), not its old cap of 2",
          r.stdout.strip() == "5", (r.stdout.strip() or r.stderr.strip()[-160:]))

    print("EMPTY FLOOR WALK:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
