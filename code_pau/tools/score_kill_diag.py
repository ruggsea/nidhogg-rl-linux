"""One attack at contact: does it kill us, and does any named-variable word move at that instant?

No chase, no loop. Reads the 244/155 records, presses f, then prints what changed on both
objects and on every name-table entry (kills/deaths/winner/matchOver/alive/suicides), word by
word. A kill on demand would show as a counter word moving in the same second.
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import score_var_probe as svp      # noqa: E402

PID = 2216428


def rd(pid, addr, off, nbytes=4):
    r = n.memory(pid, addr + off, nbytes, "/tmp/skd.bin")
    return r


def fx(raw):
    return struct.unpack("<f", raw)[0] if raw and len(raw) == 4 else None


def obj_report(pid, a1, a2):
    out = {}
    for nm, a in (("244", a1), ("155", a2)):
        i = rd(pid, a, 0xB4)
        x, y = rd(pid, a, 0xEC), rd(pid, a, 0xF0)
        out[nm] = (struct.unpack("<I", i)[0] if i else None, fx(x), fx(y), a)
    return out


def main():
    pid = PID
    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 155/244 pair")
        return 1
    a1, a2 = objs[244][0], objs[155][0]
    entries, _ = svp.resolve_entries(pid)
    print("before:", obj_report(pid, a1, a2))
    snap = svp.sample(pid, entries)
    n.key(0, "f", hold=0.12)
    time.sleep(1.2)
    after = obj_report(pid, a1, a2)
    print("after :", after)
    print(f"dx={None if after['155'][1] is None else after['155'][1] - after['244'][1]:+.1f} "
          f"dy={None if after['155'][2] is None else after['155'][2] - after['244'][2]:+.1f}")
    cur = svp.sample(pid, entries)
    moved = 0
    for key, raw in cur.items():
        old = snap.get(key)
        if not raw or not old or len(raw) != len(old):
            print(f"  {key[0].decode()}[{key[1]}] window unreadable/unstable")
            continue
        wo, wn = svp.words(old), svp.words(raw)
        for i, (x, y) in enumerate(zip(wo, wn)):
            if x != y:
                moved += 1
                print(f"  MOVED {key[0].decode()}[{key[1]}] off{-svp.W_LO + i * 4:+d} {x} -> {y}")
    print(f"{moved} word(s) moved across the attack")
    objs2 = dd.find_player_objects(pid)
    if objs2:
        print("re-resolved:", {k: hex(v[0]) for k, v in objs2.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
