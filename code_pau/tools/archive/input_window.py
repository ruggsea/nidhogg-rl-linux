"""How long after entry does a key press still move our fighter? One live match, one log.

Ruggero 2026-11-30T12:39Z: the match answers the keys for about a second and then stops. That
is consistent with the rig-gate loop (one pass in six; launch 1 bind moved 41 px then 7 px over
30 s; launch 6 1370 px over 30 s). Every route needs to know the real window: does a route have
to finish inside ~1 s per press, or can the input path be kept alive?

Method: clean relaunch, enter through the multiplayer route, bind 155 to the record whose x
answers our keys, then press once every ~0.35 s (d/a alternating) and record the change in
155+0xEC each time. At the FIRST press that moves nothing, capture the boundary: room index,
whether the game process is alive, both instance ids, and whether a P2 key (Right) still moves
object 244 -- that separates "our input path died" from "the game left the arena".

Prints one line per press plus a summary; exits 0 when a boundary was found and described, 2 when
the window outlived the 120 s budget (which is itself the answer: the input path does not die).
"""
import os
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.p1_impact_probe import bind_pair, fields, P1, P2  # noqa: E402

BUDGET_S = 120.0
MIN_PX = 2.0


def alive(pid):
    return os.path.exists(f"/proc/{pid}/maps")


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    pair, moved = bind_pair(pid)
    if not pair:
        print(f"FAIL no 155 answered the keys at bind time (best {moved:.1f} px) on pid {pid}")
        return 1
    a1, a2 = pair[P1][0], pair[P2][0]
    t0 = time.time()
    print(f"bound pid={pid} how={how} display={(n._pids().get('0') or {}).get('display')} "
          f"155@{a1:#x} id={pair[P1][1]} 244@{a2:#x} id={pair[P2][1]} "
          f"bind moved {moved:.1f} px, window starts now", flush=True)

    rows, fails, boundary = [], 0, None
    while time.time() - t0 < BUDGET_S:
        t = time.time() - t0
        f0 = fields(pid, a1)
        key = "d" if int(t / 4.0) % 2 == 0 else "a"
        n.key(0, key, hold=0.25)
        f1 = fields(pid, a1)
        if f0 is None or f1 is None:
            print(f"press t={t:6.2f}s {key} READ LOST", flush=True)
            break
        dx, ok = f1["x"] - f0["x"], abs(f1["x"] - f0["x"]) >= MIN_PX
        rows.append((round(t, 2), key, round(dx, 1), ok))
        print(f"press t={t:6.2f}s key={key} x {f0['x']:7.1f} -> {f1['x']:7.1f} "
              f"dx={dx:+7.1f} moved={ok}", flush=True)

        if ok:
            fails = 0
            continue
        fails += 1
        if fails == 1:                     # the boundary: describe it once, at first failure
            room = rsp.room_index(0)
            f2a = fields(pid, a2)
            n.key(0, "Right", hold=1.0)
            time.sleep(0.2)
            f2b = fields(pid, a2)
            p2dx = None if (f2a is None or f2b is None) else round(f2b["x"] - f2a["x"], 1)
            boundary = {"t": round(t, 2), "room": room, "alive": alive(pid),
                        "id155": f1["id"], "id244": None if f2b is None else f2b["id"],
                        "x155": round(f1["x"], 1), "p2_dx": p2dx}
            print(f"BOUNDARY t={t:.2f}s room={room} game_alive={boundary['alive']} "
                  f"id155={boundary['id155']} id244={boundary['id244']} "
                  f"x155={boundary['x155']} p2_right_dx={p2dx} "
                  f"({'input path dead, opponent still answers' if (p2dx or 0) >= MIN_PX else 'opponent does not answer either'})",
                  flush=True)
        if fails >= 3:
            break

    oks = [r for r in rows if r[3]]
    last_ok = oks[-1][0] if oks else None
    print(f"SUMMARY presses={len(rows)} moved={len(oks)} "
          f"last_press_that_moved={last_ok}s after entry "
          f"boundary={boundary if boundary else 'none within %.0fs' % BUDGET_S}", flush=True)
    return 0 if boundary else 2


if __name__ == "__main__":
    sys.exit(main())
