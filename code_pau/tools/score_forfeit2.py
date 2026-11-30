"""Forfeit from an already-open pause menu, watching the named variables (see score_forfeit_probe).

Cursor is at USERNAME with the menu open, so one Down reaches FORFEIT and Return accepts. Prints
the room index and every word of every name-table entry that moves in the 25 s after the press.
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidmem_room as mr                      # noqa: E402
from tools import score_var_probe as svp      # noqa: E402

PID = int(sys.argv[1]) if len(sys.argv) > 1 else 2216428
AFTER_S = 25.0


def main():
    pid = PID
    print(f"room_before={mr.read_room(0)}")
    entries, _ = svp.resolve_entries(pid)
    prev = svp.sample(pid, entries)
    n.key(0, "Down", hold=0.12)
    time.sleep(0.4)
    n.key(0, "Return", hold=0.12)
    print("pressed Down, Return (FORFEIT)")
    changed, t0 = {}, time.time()
    while time.time() - t0 < AFTER_S:
        t = time.time() - t0
        cur = svp.sample(pid, entries)
        for key, raw in cur.items():
            old = prev.get(key)
            if not raw or not old or len(raw) != len(old):
                continue
            for i, (x, y) in enumerate(zip(svp.words(old), svp.words(raw))):
                if x != y:
                    ck = (key[0], key[1], -svp.W_LO + i * 4)
                    if ck not in changed:
                        changed[ck] = [round(t, 1), x, y, 1]
                        print(f"  [{t:6.1f}s] {key[0].decode()}[{key[1]}] off{ck[2]:+d} {x} -> {y}")
                    else:
                        changed[ck][2] = y
                        changed[ck][3] += 1
        prev = cur
        time.sleep(0.05)
    print(f"room_after={mr.read_room(0)}  words_moved={len(changed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
