"""Does a P2 key move P2? The mirror in train_win.play() is only useful if it does.

Enters one live arena through the proved `room_sequence_proof.enter_bound(relaunch=True)`
envelope, then presses P2 Right, holds, presses P2 Left, holds, and prints p2_x after each
step. P2 x is field 0 of /tmp/nid_state_0.txt (nid_state_bridge.py:52).

Exit 0 when |Right delta| and |Left delta| are both >= MIN_MOVE px and they have opposite
signs; 1 otherwise. One episode, ~90 s, prints numbers, no scoring.
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n              # noqa: E402
from tools import room_sequence_proof as rsp   # noqa: E402

MIN_MOVE = 20.0
STATE = "/tmp/nid_state_0.txt"


def read6():
    try:
        v = open(STATE).read().split()
        return [float(t) for t in v[:6]] if len(v) >= 6 else None
    except (OSError, ValueError):
        return None


def p2x():
    v = read6()
    return v[0] if v else None


def hold(key, seconds, iid=0):
    """Press `key` repeatedly for `seconds` so GameMaker sees a held direction."""
    t0 = time.time()
    while time.time() - t0 < seconds:
        n.key(iid, key, hold=0.12)
        time.sleep(0.03)


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    print(f"bound pid={pid} how={how}")
    t0 = time.time()
    while time.time() - t0 < 90:
        v = read6()
        if v and v[0] > 0 and v[2] > 0:
            break
        time.sleep(0.5)
    print(f"live_state={read6()}")
    # THREE PHASES, alternating: if p2_x follows Left, Right, Left, the keys are ours. The
    # CPU also drives orange on its own (40 s idle showed p2x_range 1191 in 082013Z), so a
    # single move proves nothing; a direction that reverses with the key does.
    xs = []
    for key in ("Left", "Right", "Left"):
        hold(key, 2.5)
        time.sleep(0.3)
        xs.append(p2x())
    print(f"p2_x after Left/Right/Left = {xs}")
    if any(x is None for x in xs):
        print("FAIL no p2_x reading")
        return 1
    d1, d2 = xs[1] - xs[0], xs[2] - xs[1]
    ok = abs(d1) >= MIN_MOVE and abs(d2) >= MIN_MOVE and d1 * d2 < 0
    print(f"delta_1={d1:+.1f} delta_2={d2:+.1f} min_move={MIN_MOVE} "
          f"verdict={'P2 FOLLOWS KEYS' if ok else 'P2 DOES NOT FOLLOW KEYS'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
