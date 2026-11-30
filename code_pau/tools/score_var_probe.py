"""Do the game's own named variables move on a kill? (audit 05:23Z)

Stage 1 resolves the value entries for the names `kills`, `deaths`, `winner`, `matchOver`,
`alive`, `suicides` in the LIVE process: the name slots are found by string, then the variable
table entries by the 8-byte pointer to those slots. Stage 2 samples a small window around each
entry at ~20 Hz while a scripted match runs, and prints every 4-byte word that changes, so the
word carrying the counter names itself by moving.

Phases: CONTROL (walk, never attack, 25 s), then KILL (chase and attack until our record shows a
respawn, up to 90 s). A word that moves in KILL and not in CONTROL is the counter.

  python3 tools/score_var_probe.py [--reuse]
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

NAMES = [b"kills", b"deaths", b"winner", b"matchOver", b"alive", b"suicides"]
W_LO, W_HI = 32, 40          # window around the name pointer
CONTROL_S, KILL_S = 25.0, 90.0
CLOSE_PX = 55.0


def regions(pid):
    return [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]


def read_all(pid, regs):
    reqs = [(a, b - a, f"/tmp/svp_{i}.bin") for i, (a, b) in enumerate(regs)]
    return list(zip(regs, n.memory_many(pid, reqs)))


def resolve_entries(pid):
    """{name: [(entry_addr, base_addr), ...]} for every pointer to a name slot."""
    slots = {nm: [] for nm in NAMES}
    for (a, b), raw in read_all(pid, regions(pid)):
        if not raw:
            continue
        for nm in NAMES:
            pos = 0
            while len(slots[nm]) < 4:
                j = raw.find(nm + b"\0", pos)
                if j < 0:
                    break
                # a name slot: the name then NUL padding inside 12 bytes
                if j % 12 == 0 or True:
                    slots[nm].append(a + j)
                pos = j + 1
    pats = {nm: [struct.pack("<Q", s) for s in v] for nm, v in slots.items()}
    entries = {nm: [] for nm in NAMES}
    for (a, b), raw in read_all(pid, regions(pid)):
        if not raw:
            continue
        for nm, ps in pats.items():
            for p in ps:
                pos = 0
                while len(entries[nm]) < 6:
                    j = raw.find(p, pos)
                    if j < 0:
                        break
                    entries[nm].append((a + j, a + j - W_LO))
                    pos = j + 1
    return entries, slots


def sample(pid, entries):
    """One sample: {name: [window bytes]}."""
    out = {}
    for nm, es in entries.items():
        for k, (ref, base) in enumerate(es):
            raw = n.memory(pid, base, W_LO + W_HI, f"/tmp/svp_s_{nm.decode()}_{k}.bin")
            out[(nm, k)] = raw
    return out


def words(raw):
    return struct.unpack("<%dI" % (len(raw) // 4), raw[: len(raw) // 4 * 4])


def main():
    reuse = "--reuse" in sys.argv
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=not reuse, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how})")
        return 1
    print(f"pid={pid} how={how}")
    entries, slots = resolve_entries(pid)
    for nm in NAMES:
        print(f"  {nm.decode():11s} slots={len(slots[nm])} entries={len(entries[nm])}"
              + "".join(f" @{e[0]:#x}" for e in entries[nm][:3]))
    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 155/244 pair; counters can still be watched but no attack is scripted")
    a1 = objs[244][0] if objs else None
    a2 = objs[155][0] if objs else None

    prev = sample(pid, entries)
    changed = {}   # (name,k,off) -> (phase, first_prev, first_new, count)
    phase = "CONTROL"
    t0 = time.time()
    last_move = 0.0
    deaths = 0
    last_ours = None
    while True:
        t = time.time() - t0
        if phase == "CONTROL" and t > CONTROL_S:
            phase = "KILL"
            print(f"\n== {t:6.1f}s phase KILL (attack until a respawn, {KILL_S:.0f}s cap)")
        if phase == "KILL" and (t > CONTROL_S + KILL_S or deaths >= 1):
            break
        # drive
        if a1 and a2:
            r1 = n.memory(pid, a1 + 0xEC, 4, "/tmp/svp_x1.bin")
            r2 = n.memory(pid, a2 + 0xEC, 4, "/tmp/svp_x2.bin")
            if r1 and r2:
                x1 = struct.unpack("<f", r1)[0]
                x2 = struct.unpack("<f", r2)[0]
                if int(t) % 5 == 0 and not globals().get("_logged") == int(t):
                    globals()["_logged"] = int(t)
                    print(f"  [{t:6.1f}s] x1={x1:.0f} x2={x2:.0f} phase={phase}", flush=True)
                if phase == "KILL":
                    n.key(0, "d" if x2 > x1 else "a", hold=0.09)
                    n.key(0, "f", hold=0.09)
                    time.sleep(0.18)
                # our own respawn marker (id + x jump on 244) -- a script trigger only
                idb = n.memory(pid, a1 + 0xB4, 4, "/tmp/svp_id.bin")
                if idb:
                    cur = (struct.unpack("<I", idb)[0], round(x1 / 50) * 50)
                    if last_ours and cur[0] != last_ours[0] and abs(cur[1] - last_ours[1]) >= 100:
                        deaths += 1
                        print(f"  [{t:6.1f}s] OUR RECORD RESPAWNED id {last_ours[0]}->{cur[0]} "
                              f"x~{last_ours[1]}->{cur[1]}")
                    last_ours = cur
        cur = sample(pid, entries)
        for key, raw in cur.items():
            old = prev.get(key)
            if not raw or not old or len(raw) != len(old):
                continue
            wo, wn = words(old), words(raw)
            for i, (x, y) in enumerate(zip(wo, wn)):
                if x != y:
                    ck = (key[0], key[1], -W_LO + i * 4)
                    if ck not in changed:
                        changed[ck] = [phase, round(t, 1), x, y, 1]
                        print(f"  [{t:6.1f}s {phase}] {key[0].decode()}[{key[1]}] "
                              f"off{ck[2]:+d} {x} -> {y}")
                    else:
                        changed[ck][4] += 1
                        changed[ck][3] = y
        prev = cur
        time.sleep(0.05)
    print(f"\n== summary: {len(changed)} word(s) moved; deaths_seen={deaths}")
    for (nm, k, off), (ph, tt, v0, v1, cnt) in sorted(changed.items(),
                                                     key=lambda kv: (kv[0][0], kv[0][2])):
        print(f"  {nm.decode():11s}[{k}] off{off:+d}  moved {cnt}x  first {v0}->{v1} "
              f"at {tt}s in {ph}  now={v1}")
    print("\ncontrol-silent words (moved only in KILL) are the counter candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
