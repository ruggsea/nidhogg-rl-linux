"""Find the death field on the record family the policy actually drives (L68).

The 155/244 family has an instance id at +0xB4 but a position that is not the fighter's;
the driven family (resolved by `nidstate.find_players_by_input`) has the fighter's position
but no instance id in its 0x200 bytes. So: chase P2 down, kill it, and scan the driven P2
record for a field that changes ONCE at the kill and stays changed.

The kill instant is witnessed by the 155/244 orange instance id (the only id we have), and
cross-checked by a driven-P2 x jump. Measurement only: no detector, no reward, no game file.

  python3 tools/death_field_scan.py            # ~90 s, up to 3 attacks
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

REC = 0x200
CHASE_S = 100.0
CLOSE_PX = 55.0
RESPAWN_PX = 120.0


def f32(u):
    return struct.unpack("<f", struct.pack("<I", u & 0xFFFFFFFF))[0]


def u32s(raw):
    return list(struct.unpack("<%dI" % (REC // 4), raw[:REC]))


def rd(pid, addr):
    raw = n.memory(pid, addr, REC, "/tmp/dfs_%x.bin" % addr)
    return u32s(raw) if raw else None


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} {trace})")
        return 1
    fp = st.find_players_by_input(0, hold=0.45)
    if not fp or not fp.get("P1"):
        print(f"FAIL driven family P1 not resolved: {fp}")
        return 1
    d1 = fp["P1"]                                     # driven record we command
    # P2 does not answer the arrow keys (measured 2026-11-30 01:22Z), so resolve its record
    # by position against the state file instead: the 0x200 record nearest to br_p2x.
    b0 = dd.read_bridge_state()
    allx = st._all_record_xs(pid) or {}
    near = sorted(((abs(v[0] - b0["p2x"]), a) for a, v in allx.items()))[:3]
    if not near or near[0][0] > 8.0:
        print(f"FAIL no driven record within 8 px of the bridge p2x {b0['p2x']}: {near}")
        return 1
    d2 = near[0][1]
    print(f"driven P2 by position: {d2:#x} ({near[0][0]:.1f} px from br_p2x {b0['p2x']})")
    objs = dd.find_player_objects(pid)                # 155/244: the id witness
    if not objs:
        print("FAIL no 155/244 witness pair")
        return 1
    o155, o244 = objs[155][0], objs[244][0]
    if not dd.set_watch(pid, [o155 + 0xB4, o244 + 0xB4, o155 + 0xEC, o244 + 0xEC]):
        print("FAIL witness watch not accepted")
        return 1
    print(f"pid={pid} how={how} driven P1@{d1:#x} P2@{d2:#x} | witness 155@{o155:#x} 244@{o244:#x}")

    rows, t0, attacks, atk_log = [], time.time(), 0, []
    while time.time() - t0 < CHASE_S:
        t = time.time() - t0
        r1, r2 = rd(pid, d1), rd(pid, d2)
        w = dd.watch_file(pid)
        if r1 is None or r2 is None or not w or len(w[1]) < 4:
            time.sleep(0.05)
            continue
        p2x, p1x = f32(r2[0xEC // 4]), f32(r1[0xEC // 4])
        p2y, p1y = f32(r2[0xF0 // 4]), f32(r1[0xF0 // 4])
        rows.append({"t": round(t, 2), "p1": r1, "p2": r2,
                     "oid": w[1][0], "yid": w[1][1],
                     "o155x": f32(w[1][2]), "o244x": f32(w[1][3]),
                     "p1x": p1x, "p2x": p2x, "p1y": p1y, "p2y": p2y})
        dx = p2x - p1x
        if abs(dx) > CLOSE_PX:
            n.key(0, "d" if dx > 0 else "a", hold=0.12)
            time.sleep(0.03)
        else:
            # attack in a distance sweep, and every 4th time a jump-attack, so a kill that
            # needs a different close range or an airborne swing is not missed.
            attacks += 1
            atk_log.append((round(t, 1), round(dx, 1), round(p2y - p1y, 1)))
            print(f"  ATTACK t={t:6.2f} dx={dx:+7.1f} dy={p2y - p1y:+7.1f} "
                  f"p1=({p1x:.0f},{p1y:.0f}) p2=({p2x:.0f},{p2y:.0f})", flush=True)
            if attacks % 4 == 0:
                n.key(0, "g", hold=0.08)
                time.sleep(0.12)
            n.key(0, "f", hold=0.12)
            time.sleep(0.35)
    print(f"n={len(rows)} samples, {attacks} attack presses, over {CHASE_S:.0f}s")
    if len(rows) < 30:
        print("FAIL too few samples")
        return 1

    # --- witness: every orange-155 id change, with the driven P2 x around it
    kills = []
    for i in range(1, len(rows)):
        a, b = rows[i - 1], rows[i]
        if b["oid"] != a["oid"]:
            jump = abs(b["p2x"] - a["p2x"])
            kills.append((i, a["oid"], b["oid"], round(b["t"], 2), round(jump, 1)))
            print(f"WITNESS orange155 id {a['oid']} -> {b['oid']} @t={b['t']:.2f} "
                  f"driven_p2x {a['p2x']:.1f} -> {b['p2x']:.1f} (jump {jump:.1f} px)")
    buckets = {}
    for _t, _dx, _dy in atk_log:
        lo = int(abs(_dx)) // 20 * 20
        b = f"{lo}-{lo + 20}"
        d = buckets.setdefault(b, {"n": 0, "dy": []})
        d["n"] += 1
        d["dy"].append(_dy)
    print("attacks by |dx| bucket (n, dy range):")
    for b in sorted(buckets, key=lambda s: int(s.split("-")[0])):
        d = buckets[b]
        print(f"  {b:>6} px: n={d['n']:3d} dy {min(d['dy']):+.0f}..{max(d['dy']):+.0f}")
    if not kills:
        print("NO WITNESS EVENT: the 155 id never changed, so there is no kill instant to scan")
        print(f"driven p2x range {min(r['p2x'] for r in rows):.1f} .. "
              f"{max(r['p2x'] for r in rows):.1f}")
        return 2

    # --- per-offset change counts on the driven P2 record across the whole episode
    nf = REC // 4
    counts = [0] * nf
    for i in range(1, len(rows)):
        for k in range(nf):
            if rows[i]["p2"][k] != rows[i - 1]["p2"][k]:
                counts[k] += 1
    changed_fields = sum(1 for k in range(nf) if counts[k])
    print(f"driven P2: {changed_fields} of {nf} u32 fields changed at least once "
          f"in {len(rows) - 1} steps")

    for (i, frm, to, tt, jump) in kills:
        print(f"\n== kill instant #{kills.index((i, frm, to, tt, jump)) + 1} at t={tt} "
              f"(witness id {frm}->{to}, driven p2 x jump {jump:.1f} px)")
        if i == 0 or i >= len(rows) - 1:
            print("  edge of the series, nothing to compare")
            continue
        before, at, after = rows[i - 1]["p2"], rows[i]["p2"], rows[-1]["p2"]
        hits = []
        for k in range(nf):
            if at[k] != before[k]:
                hits.append((k, before[k], at[k], after[k], counts[k]))
        print(f"  {len(hits)} fields differ across the kill tick (of {nf}):")
        for k, b, a, af, cnt in hits:
            off = k * 4
            print(f"    0x{off:03X} {b} -> {a} (end {af})  changed {cnt}x in the episode"
                  f"   f32 {f32(b):.4g} -> {f32(a):.4g}")
        once = [h for h in hits if h[4] == 1]
        print(f"  changed exactly once in the whole episode: "
              f"{[hex(k * 4) for k, *_ in once]}")
        persisting = [h for h in hits if h[2] != h[3] and h[4] == 1]
        print(f"  changed once AND still different at the end: "
              f"{[hex(k * 4) for k, *_ in persisting]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
