"""One launch: set input focus to the game window at entry, then does a press move a fighter?

The claim under test (2026-11-30T13:1xZ): the rig gate fails because a WM-less :88 never gives
the game window input focus, so wine stays paused on focus loss. What this prints, in both
states, is the focus id and whether it is the game window (no WM is installed: `wm=False` is
expected, and the fix under test is explicit `XSetInputFocus`, not a WM).

Stages, one launch, no relaunch loop:
  1. `enter_bound(relaunch=True)` -- the same entry the gate uses.
  2. focus read -> explicit set -> focus read again.
  3. a `d` press with a 1.6 s settle (a 1.6 s settle, because a press takes 0.5-1.1 s to land,
     L87): dx of every plausible 155/244 record, the drawn yellow/orange centroid, and a frame.
  4. a second `d` press, same measurement, plus the pause-menu-free frame. Two presses so a
     one-off cannot be read as a fix.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/focus_entry_test.py
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import death_detector as dd            # noqa: E402
from tools import room_sequence_proof as rsp      # noqa: E402
from tools import x_focus                         # noqa: E402
from tools.p1_impact_probe import fields          # noqa: E402
from tools.pair_frame_table import grab, fighter  # noqa: E402

SETTLE = 1.6


def recs(pid):
    c = dd.find_player_candidates(pid)
    out = {}
    for t in (155, 244):
        for a, r, _s in (c.get(t) or [])[:3]:
            f = fields(pid, a)
            if f and 90000 <= r <= 200000:
                out[f"{t}@{a:#x}"] = (f["id"], round(f["x"], 1), round(f["y"], 1))
    return out


def drawn(disp=":88"):
    px = grab(disp)
    if not px:
        return None
    y, o = fighter(px, "yellow"), fighter(px, "orange")
    return {"yellow": y and round(y["xc"], 1), "orange": o and round(o["xc"], 1)}


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FOCUSENTRY FAIL no bound pair how={how} trace={trace}")
        return 1
    print(f"FOCUSENTRY pid={pid} how={how} room={rsp.room_index(0)}")
    print(f"FOCUS at entry      {x_focus.state(0)}")
    x_focus.set_focus(0)
    time.sleep(0.8)
    print(f"FOCUS after set     {x_focus.state(0)}")
    for i in (1, 2):
        f0, d0 = recs(pid), drawn()
        n.key(0, "d", hold=0.30)
        time.sleep(SETTLE)
        f1, d1 = recs(pid), drawn()
        shot = f"/tmp/focus_entry_{i}.png"
        n.grab(0, shot)
        print(f"PRESS {i} d  recs {f0} -> {f1}  drawn {d0} -> {d1}  room={rsp.room_index(0)} "
              f"shot={shot}")
        moved = bool(f0) and any(f0.get(k, (0,))[1] != v[1] for k, v in f1.items() if k in f0)
        print(f"PRESS {i} moved={moved} focus_now={x_focus.state(0)['same']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
