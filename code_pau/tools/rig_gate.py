"""Is instance 0 in a live, drivable match? One line: both fighters' x over 30 s.

The rig, not the kill channel, is the blocker, and the measurement that explains it is L82: a
binding to object 155 goes stale in ~0.29 s (a press stops moving its x) while the game stays in
the arena and the opponent's own keys keep working (one P2 Right press moved 244 by 130 px at the
exact instant ours moved nothing). A read of x = 0.0, or a read that fails, means the fighter has
moved to a new 0x200 slot -- not that it died.

So the binding is continuous, not made once: a press-test every CHECK_S seconds ("does d still
move this record's x?") and an immediate re-bind on any zero or lost read. The test is one press
(0.12 s) and two reads, so it fits inside a 30 s walk without eating the tick budget (~15 tests
per episode).

Prints:
  bound 155@.. 244@..     (once, and again on every re-bind, with the px that proved it)
  GATE 155 span=.. px under d/a (drivable=..)  244 span=.. px under P2 keys (drivable=..)
Exit 0 only if BOTH fighters answered their own keys. P2 is the keyboard in this entry (local
versus), so the opponent is tested with Left/Right, not "moving on its own".
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.p1_impact_probe import fields, GATE_PX, P1, P2, WALK_HOLD  # noqa: E402

SECONDS, KEY_S = 30.0, 10.0
CHECK_S = 2.0        # re-bind cadence; must be shorter than the 0.29 s staleness is not needed --
STALE_X = 1.0        # ... the test is what catches it, the cadence just bounds how long it lasts
MIN_PX = 2.0


def press_test(pid, addr, key="d"):
    """Move x? One press, two reads: our cheapest test that this record is still the fighter."""
    f0 = fields(pid, addr)
    if f0 is None:
        return None
    n.key(0, key, hold=0.12)
    f1 = fields(pid, addr)
    if f1 is None:
        return None
    return f1["x"] - f0["x"]


def bind(pid, label):
    """155 = the candidate whose x a press moves; 244 = the nearest 244 record to it."""
    cands = dd.find_player_candidates(pid)
    for addr, rid, spr in cands.get(P1, []):
        dx = press_test(pid, addr)
        if dx is not None and abs(dx) >= MIN_PX:
            near = None
            if cands.get(P2):
                near = min(cands[P2], key=lambda c: abs(c[0] - addr))
            print(f"  {label} 155@{addr:#x} id={rid} (d moved {dx:+.1f} px), "
                  f"244@{near[0]:#x} id={near[1]}" if near else f"  {label} 155@{addr:#x} "
                  f"id={rid} (d moved {dx:+.1f} px), no 244 found", flush=True)
            return (addr, rid, spr), near, abs(dx)
    return None, None, 0.0


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"GATE FAIL no bound pair (how={how} trace={trace})")
        return 1
    p1, p2, moved = bind(pid, "bound")
    if not p1 or not p2:
        # Say WHERE the 155 candidates are sitting, not just that they ignored us: a fighter
        # parked by enter_ready sits at y = 160.0 (wall -/+ 0.333 W) and ignores keys, the one
        # on the ground sits at y = 192.0 and answers (measured 2026-11-30T12:11Z, room 29).
        cands = dd.find_player_candidates(pid)
        where = []
        for addr, rid, spr in cands.get(P1, [])[:4]:
            f = fields(pid, addr)
            where.append(f"155@{addr:#x} id={rid} "
                         f"x={f['x']:.1f} y={f['y']:.1f}" if f else f"155@{addr:#x} unreadable")
        print(f"GATE FAIL no 155 answered the keys at entry (best {moved:.1f} px) on pid {pid} "
              f"room={rsp.room_index(0)} candidates={' | '.join(where) or 'none'}")
        return 2
    a1, a2 = p1[0], p2[0]
    print(f"bound pid={pid} how={how} display={(n._pids().get('0') or {}).get('display')} "
          f"155@{a1:#x} id={p1[1]} 244@{a2:#x} id={p2[1]} bind moved {moved:.1f} px, "
          f"walk starts now", flush=True)

    xs1, xs2, rebinds, t_check = [], [], 0, 0.0
    t0 = time.time()
    while time.time() - t0 < SECONDS:
        t = time.time() - t0
        f1 = fields(pid, a1)
        due = time.time() - t_check >= CHECK_S
        stale = f1 is None or f1["x"] <= STALE_X
        if stale or due:                     # re-bind on a cleared read, else on the cadence
            got, near, m = bind(pid, "rebind" if stale else "check")
            if got and near:
                a1, a2 = got[0], near[0]
                p1, p2 = got, near
                rebinds += 1
            t_check = time.time()
            continue
        if t < KEY_S:
            n.key(0, "d", hold=WALK_HOLD)
        elif t < 2 * KEY_S:
            n.key(0, "a", hold=WALK_HOLD)
        f1, f2 = fields(pid, a1), fields(pid, a2)
        if f1 and f2:
            xs1.append(f1["x"])
            xs2.append(f2["x"])
    sp1 = max(xs1) - min(xs1) if xs1 else 0.0

    # P2 keys: the opponent is the keyboard player in this entry, so press its keys. If its
    # record cleared, take the nearest 244 to our own 155 (same rule as everywhere else).
    f = fields(pid, a2)
    if f is None or f["x"] <= STALE_X:
        cands = dd.find_player_candidates(pid, types=(P2,))
        if cands.get(P2):
            a2 = min(cands[P2], key=lambda c: abs(c[0] - a1))[0]
    p2xs = []
    for k in ("Left", "Right"):
        n.key(0, k, hold=1.0)
        time.sleep(0.2)
        f2 = fields(pid, a2)
        if f2:
            p2xs.append(f2["x"])
    sp2 = max(p2xs) - min(p2xs) if len(p2xs) > 1 else 0.0
    ok = sp1 >= GATE_PX and sp2 >= GATE_PX
    print(f"GATE 155 span={sp1:.0f} px over {len(xs1)} samples under d/a "
          f"(drivable={sp1 >= GATE_PX})  244 span={sp2:.0f} px under P2 keys "
          f"(drivable={sp2 >= GATE_PX})  rebinds={rebinds}  => {'LIVE' if ok else 'NOT LIVE'}",
          flush=True)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
