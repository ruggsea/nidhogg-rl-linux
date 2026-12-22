#!/usr/bin/env python3
"""One source for "which object do we command", even in an episode whose press test measured nothing.

WHY (finding, 2026-12-05T02:1xZ, run 20261205-020203-p1808029 row g0i0r2): `ident_measure` cleared
`_MEASURED_TYPE` when the episode measured nothing while keeping `_MEASURED_ACTOR` (train_win.py:1104-1116,
"keep the entry's measurement"), and `_pick_pair` ended with `measured_type or 155` (train_win.py:600-607).
On a launch whose object is 244 with the entry id gone from the census, the sample then described the
OBJ155 record as us. In that row the probe said "me obj244 id 102939" and the row's own sample said
"src=census me_id=102936 them_id=102939 me_x=460.0" - 102936 is the obj155 record at x=460 - so `me_x`
was the opponent's position, the window's guard saw state and probe disagree, and the row was discarded
(the two 8- and 9-sample rows of that run).

cmd:      cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh && python3 tools/one_measured_type_test.py
falsifier: with the pre-patch expression (`_MEASURED_TYPE` alone, defaulting to 155) the same census
           returns the obj155 record as `me`, which is check 2b below and which this test asserts.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as tw  # noqa: E402

# the census of the failing row, verbatim from logs/soak25.log
CENSUS = [{"id": 102870, "type": 155, "addr": 0x190d800, "x": 1593.0, "y": 160.0},
          {"id": 102936, "type": 155, "addr": 0x192ac00, "x": 460.0, "y": 160.0},
          {"id": 102939, "type": 244, "addr": 0x1902c00, "x": 168.0, "y": 160.0},
          {"id": 102639, "type": 244, "addr": 0x190e000, "x": 1921.0, "y": 160.0}]


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    real_type, real_actor = tw._MEASURED_TYPE, tw._MEASURED_ACTOR
    try:
        # the state of the failing row: this episode measured nothing, the entry measured obj244
        tw._MEASURED_TYPE = None
        tw._MEASURED_ACTOR = {"type": 244, "id": 102927}      # the entry's actor, gone from the census
        check("_measured_type keeps the entry's word", tw._measured_type() == 244,
              f"got {tw._measured_type()}")

        me, them = tw._pick_pair(CENSUS, measured_id=102927, measured_type=tw._measured_type())
        check("the pair's me is the obj244 record", me["id"] == 102939, f"got me={me['id']}")
        check("...and its x is 168 (not the obj155 x=460)", me["x"] == 168.0, f"got {me['x']}")

        # 2b: the pre-patch world, asserted so the test says which one we were in
        me_old, _ = tw._pick_pair(CENSUS, measured_id=102927, measured_type=None)
        check("the pre-patch default reads the obj155 record as me", me_old["id"] == 102936,
              f"got {me_old['id']}")

        # 3: the episode reader must not swap the pair once it is the measured one
        d = {"me_x": 168.0, "me_y": 160.0, "them_x": 460.0, "them_y": 160.0,
             "me_id": 102939, "them_id": 102936, "roles_set": True, "src": "census"}
        real_ident = tw._IDENT
        tw._IDENT = {"actor_id": 102939}
        try:
            out = tw._roles(dict(d))
        finally:
            tw._IDENT = real_ident
        check("_roles leaves the measured pair alone", out["me_x"] == 168.0 and out["me_id"] == 102939,
              f"got me_x={out['me_x']} me_id={out['me_id']}")

        # 4: the one thing the row is judged on - sample me_x belongs to the actor the probe named
        check("the sample's me_id is the probe's actor id", me["id"] == 102939)
    finally:
        tw._MEASURED_TYPE, tw._MEASURED_ACTOR = real_type, real_actor

    print("ONE MEASURED TYPE:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
