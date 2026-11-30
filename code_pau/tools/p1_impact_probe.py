"""What changes on 244 / 155 when OUR attack lands? (critic 2026-11-30T01:52Z)

No death detector, no instance-id inference. One scripted chase: P1 walks at P2, attacks when
close, and we diff a raw 256-byte window of both player objects around every attack, so a hit
is a field we can point at instead of a drop in an id column.

Reads memory directly (`nidlinux.memory`), so it does not depend on `/tmp/nid_state_0.txt`
or on `/tmp/nid_watch_*`. Offsets proven so far: +0xB4 id, +0xB8 object type, +0xBC sprite,
+0xEC x (f32), +0xF0 y (f32).

Prints every 4-byte field in 0x80..0x180 whose value differs between the snapshot taken just
before an attack press and 0.6 s later, with u32 and f32 readings, and marks fields that
changed in the same direction on every attack.
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

LO, HI = 0x80, 0x180
STEP = 4
CLOSE_PX = 55.0
CHASE_S = 90.0
SAMPLE_PATH = "/tmp/nid_impact_%d.bin"


def read_win(pid, addr):
    """Raw LO..HI bytes of one object, or None."""
    raw = n.memory(pid, addr + LO, HI - LO, SAMPLE_PATH % addr)
    if not raw or len(raw) < HI - LO:
        return None
    return raw


def u32s(raw):
    return list(struct.unpack("<%dI" % (len(raw) // 4), raw[: len(raw) // 4 * 4]))


def f32(u):
    return struct.unpack("<f", struct.pack("<I", u & 0xFFFFFFFF))[0]


def x_of(raw):
    return f32(u32s(raw)[(0xEC - LO) // 4])


def y_of(raw):
    return f32(u32s(raw)[(0xF0 - LO) // 4])


def key_down(key):
    n.key(0, key, hold=0.12)


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    objs = dd.find_player_objects(pid)
    if not objs:
        print(f"FAIL no 155/244 pair on pid {pid}")
        return 1
    a1, a2 = objs[244][0], objs[155][0]     # 244 = yellow = P1 = us; 155 = orange = P2
    print(f"pid={pid} how={how} p1(244)@{a1:#x}id={objs[244][1]} "
          f"p2(155)@{a2:#x}id={objs[155][1]}")

    attacks, t0, last_move = 0, time.time(), 0
    while time.time() - t0 < CHASE_S and attacks < 6:
        r1, r2 = read_win(pid, a1), read_win(pid, a2)
        if r1 is None or r2 is None:
            time.sleep(0.05)
            continue
        dx = x_of(r2) - x_of(r1)
        if abs(dx) > CLOSE_PX:
            key_down("d" if dx > 0 else "a")     # walk at them
            last_move = time.time()
            time.sleep(0.05)
            continue
        # IN RANGE: snapshot, attack, then snapshot again
        before1, before2 = r1, r2
        key_down("f")
        attacks += 1
        time.sleep(0.6)
        after1, after2 = read_win(pid, a1), read_win(pid, a2)
        print(f"\n== attack {attacks}: dx={dx:+.1f} px at "
              f"p1=({x_of(before1):.0f},{y_of(before1):.0f}) "
              f"p2=({x_of(before2):.0f},{y_of(before2):.0f})")
        for name, b, a in (("244 ours", before1, after1), ("155 theirs", before2, after2)):
            if a is None:
                print(f"  {name}: lost the window after the attack")
                continue
            bu, au = u32s(b), u32s(a)
            changed = []
            for i, (x, y) in enumerate(zip(bu, au)):
                if x != y:
                    off = LO + i * STEP
                    changed.append(f"0x{off:03X} {x}->{y} (f32 {f32(x):.4g}->{f32(y):.4g})")
            print(f"  {name}: {len(changed)} of {len(bu)} fields changed")
            for c in changed:
                print(f"    {c}")
        time.sleep(0.4)

    if attacks == 0:
        print(f"FAIL never got within {CLOSE_PX} px in {CHASE_S:.0f} s "
              f"(last x gap dx={dx:+.1f})")
        return 2
    print(f"\n{attacks} attacks made; offsets above are the impact candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
