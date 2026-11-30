"""Which object does each x series watch? (critic 2026-11-30T03:5xZ, L63)

The state file `/tmp/nid_state_0.txt` and the id probe watch **different** memory: the bridge
writes named records (242/154) while `find_player_objects` resolves the 155/244 pair. Episodes
have shown a frozen `me=[1472..1484]` next to `p1x_range 1904.6`, so this tool prints both x
series from the same ticks and says which watched object each series follows.

One episode, no detector change: enter through `room_sequence_proof.enter_bound(relaunch=True)`,
watch `+0xB4` and `+0xEC` on 155 and 244, read the bridge each tick, press `d`/`a` in two
windows so a controlled object must move, then print ranges, per-sample agreement counts and
rows spread over the episode.
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

SECONDS = 45.0
PRESS_AT = (10.0, 22.0)      # windows where we hold 'd' then 'a': a controlled object moves


def f32(u):
    return struct.unpack("<f", struct.pack("<I", int(u) & 0xFFFFFFFF))[0]


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    by_input = len(sys.argv) > 1 and sys.argv[1] == "input"
    if by_input:
        # The state file's own resolver: a type-free heap scan, then "which record stops
        # when the key is released". These are the records the policy and bridge use.
        fp = st.find_players_by_input(0, hold=0.45)
        if not fp or not fp.get("P1") or not fp.get("P2"):
            print(f"FAIL find_players_by_input gave {fp}")
            return 1
        objs = {154: (fp["P2"], None, None), 242: (fp["P1"], None, None)}
        types = (154, 242)
    else:
        types = tuple(int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "155,244").split(","))
        objs = dd.find_player_objects(pid, types=types)
        if not objs:
            print(f"FAIL no {types} pair on pid {pid}")
            return 1
    a155, a244 = objs[types[0]][0], objs[types[1]][0]
    if not dd.set_watch(pid, [a155 + 0xB4, a244 + 0xB4, a155 + 0xEC, a244 + 0xEC]):
        print("FAIL watch not accepted")
        return 1
    print(f"pid={pid} how={how} types={types} {types[0]}@{a155:#x} {types[1]}@{a244:#x} "
          f"ids {types[0]}={objs[types[0]][1]} {types[1]}={objs[types[1]][1]}")
    print(f"bridge file fields: p2_x p2_y p1_x p1_y p2f p1f (/tmp/nid_state_0.txt)")
    print("cols: t br_p1x br_p2x w244x(id) w155x(id)  [w = watched +0xEC]")

    rows, t0 = [], time.time()
    while time.time() - t0 < SECONDS:
        t = time.time() - t0
        w = dd.watch_file(pid)
        br = dd.read_bridge_state()
        if not w or len(w[1]) < 4:
            time.sleep(0.05)
            continue
        v = w[1]
        rows.append((round(t, 2),
                     br["p1x"] if br else None, br["p2x"] if br else None,
                     f32(v[3]), v[1], f32(v[2]), v[0]))
        if PRESS_AT[0] <= t < PRESS_AT[0] + 1.5:
            n.key(0, "d", hold=0.12)
        elif PRESS_AT[1] <= t < PRESS_AT[1] + 1.5:
            n.key(0, "a", hold=0.12)
        else:
            time.sleep(0.04)

    if len(rows) < 20:
        print(f"FAIL only {len(rows)} samples")
        return 1
    print(f"n={len(rows)} samples over {SECONDS:.0f}s")
    for i, r in enumerate(rows):
        if i % max(1, len(rows) // 14) == 0:
            b1 = "None" if r[1] is None else f"{r[1]:8.1f}"
            b2 = "None" if r[2] is None else f"{r[2]:8.1f}"
            print(f"  t={r[0]:6.2f} br_p1x={b1} br_p2x={b2} "
                  f"w244x={r[3]:8.1f}(id {r[4]}) w155x={r[5]:8.1f}(id {r[6]})")

    def rng(k):
        xs = [r[k] for r in rows if r[k] is not None]
        return (min(xs), max(xs), max(xs) - min(xs)) if xs else (None, None, None)

    for name, k in (("bridge p1x", 1), ("bridge p2x", 2), ("watch 244 x", 3),
                    ("watch 155 x", 5)):
        lo, hi, sp = rng(k)
        print(f"range {name:12s} {lo} .. {hi}  span={None if sp is None else round(sp, 1)}")

    def agree(kb, kw):
        tot = hit = 0
        for r in rows:
            if r[kb] is None or r[kw] is None:
                continue
            tot += 1
            if abs(r[kb] - r[kw]) <= 1.0:
                hit += 1
        return hit, tot

    for label, kb, kw in (("br_p1x == watch244x", 1, 3), ("br_p1x == watch155x", 1, 5),
                          ("br_p2x == watch155x", 2, 5), ("br_p2x == watch244x", 2, 3)):
        hit, tot = agree(kb, kw)
        print(f"agree {label}: {hit}/{tot} samples within 1 px")
    return 0


if __name__ == "__main__":
    sys.exit(main())
