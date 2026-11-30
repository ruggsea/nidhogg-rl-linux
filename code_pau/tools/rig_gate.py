"""Is instance 0 in a live, drivable match? One line: both fighters' x over 30 s.

The rig, not the kill channel, is the blocker: three reruns of the impact probe produced
drivable=False on every episode because no live match was up ("RELAUNCH stuck instance 0"), and
both the goal-line route and any kill route need exactly this. So: clean relaunch, enter through
the multiplayer route, bind 155 to the record whose x answers our keys, then hold d for 10 s,
a for 10 s, and leave it alone for 10 s, sampling both objects.

Prints:
  GATE 155 span=.. px under d/a (drivable=..)  244 span=.. px under P2 keys (drivable=..)
Exit 0 only if BOTH fighters answered their own keys. P2 is the keyboard in this entry (local
versus), so "the opponent moves on its own" is the wrong test and read 0 px on a live match;
244 is tested with Left/Right instead (measured 2026-11-30 13:05Z: 1058.0 -> 1056.0 -> 1185.0).
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.p1_impact_probe import (bind_pair, fields, GATE_PX, P1, P2,  # noqa: E402
                                   WALK_HOLD)

SECONDS, KEY_S = 30.0, 10.0


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"GATE FAIL no bound pair (how={how} trace={trace})")
        return 1
    pair, moved = bind_pair(pid)
    if not pair:
        print(f"GATE FAIL no 155 answered the keys (best moved {moved:.1f} px) on pid {pid}")
        return 2
    a1, a2 = pair[P1][0], pair[P2][0]
    print(f"bound pid={pid} how={how} 155@{a1:#x} id={pair[P1][1]} 244@{a2:#x} "
          f"id={pair[P2][1]} bind moved {moved:.1f} px", flush=True)

    xs1, xs2 = [], []
    t0 = time.time()
    while time.time() - t0 < SECONDS:
        t = time.time() - t0
        if t < KEY_S:
            n.key(0, "d", hold=WALK_HOLD)
        elif t < 2 * KEY_S:
            n.key(0, "a", hold=WALK_HOLD)
        f1, f2 = fields(pid, a1), fields(pid, a2)
        if f1 and f2:
            xs1.append(f1["x"])
            xs2.append(f2["x"])
    sp1 = max(xs1) - min(xs1) if xs1 else 0.0
    # P2 keys: the opponent is the keyboard player in this entry, so press its keys.
    p2 = []
    for k in ("Left", "Right"):
        n.key(0, k, hold=1.0)
        time.sleep(0.2)
        f2 = fields(pid, a2)
        if f2:
            p2.append(f2["x"])
    sp2 = max(p2) - min(p2) if len(p2) > 1 else 0.0
    ok = sp1 >= GATE_PX and sp2 >= GATE_PX
    print(f"GATE 155 span={sp1:.0f} px over {len(xs1)} samples under d/a "
          f"(drivable={sp1 >= GATE_PX})  244 span={sp2:.0f} px under P2 Left/Right "
          f"(drivable={sp2 >= GATE_PX})  => {'LIVE' if ok else 'NOT LIVE'}", flush=True)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
