#!/usr/bin/env python3
"""Anchor test for the census read path (supervisor 2026-12-03T23:2xZ, item 1).

The census reads 0 records while the spy answers. The repaired selftest proved the spy can read a record it
TRACKS, so this probe does the two things that separate the possibilities:

  1. SCAN, done here by hand over the game's own regions, with the criteria the 11-30 census log shows were
     working (`logs/object_census_20261130T124020Z.log`: type@spr at +0xB8, id at +0xB4, stride 0x200,
     real fighters at 0x190ce00/0x190da00/0x190e200 in region 016a0000-08200000 rw-p). If this finds sane
     records and the census finds none, the fault is in the census's scan (find_player_candidates:
     region source, stride or criteria), not in the spy.

  2. ANCHOR: track the record this probe found with `n.track`, read it back with `n.state`, and compare with
     a direct `n.memory` read of the same address. Sane anchored fields in-game = the spy's record reads work
     in this game build; garbage = the record base/offsets differ here.

Reads only. No keys, no game launch. Usage: python3 tools/anchor_probe.py [--iid 0] [--max-regions 6]
"""
from __future__ import annotations

import argparse
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nidlinux as n  # noqa: E402

ID_OFF, TYPE_OFF, SPR_OFF, X_OFF, Y_OFF, REC_STRIDE = 0xB4, 0xB8, 0xBC, 0xEC, 0xF0, 0x200
TYPES = (155, 244)


def scan(pid, max_regions=6, min_bytes=1 << 20):
    """[(addr, type, id, spr, x, y)] from a hand scan with the 11-30 criteria."""
    out = []
    try:
        from tools import death_detector as dd
        regs = dd.s._cached_heaps(pid) or [r for r in dd.s.regions(pid) if r[1] - r[0] >= min_bytes]
    except Exception as exc:
        print(f"anchor: no regions ({exc!r})")
        return out
    print(f"anchor: {len(regs)} regions >= 1 MiB")
    for a, b in sorted(regs, key=lambda r: -(r[1] - r[0]))[:max_regions]:
        raw = n.memory(pid, a, b - a, "/tmp/anchor_%x.bin" % a)
        if not raw:
            print(f"anchor: region {a:#x}-{b:#x} ({b-a} B): READ FAILED")
            continue
        step = REC_STRIDE
        hits = 0
        sane = []
        for off in range(0, (b - a) - (Y_OFF + 4), step):
            tw = struct.unpack_from("<I", raw, off + TYPE_OFF)[0]
            if tw not in TYPES:
                continue
            rid = struct.unpack_from("<I", raw, off + ID_OFF)[0]
            spr = struct.unpack_from("<I", raw, off + SPR_OFF)[0]
            x, y = struct.unpack_from("<f", raw, off + X_OFF)[0], struct.unpack_from("<f", raw, off + Y_OFF)[0]
            hits += 1
            if spr <= 0x10000 and 90000 <= rid <= 200000 and 0.0 <= x <= 1943.0 and 0.0 <= y <= 400.0:
                sane.append((a + off, tw, rid, spr, x, y))
        print(f"anchor: region {a:#x}-{b:#x} ({b-a} B): {hits} type-word hits, {len(sane)} sane")
        out.extend(sane)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iid", type=int, default=0)
    ap.add_argument("--max-regions", type=int, default=6)
    args = ap.parse_args()
    pid = n._game_pid(args.iid)
    print(f"anchor: game pid={pid} ping={n.ping(pid) if pid else None}")
    if not pid:
        return 2
    from tools.enter_live import census, spy_alive
    print(f"anchor: spy_alive={spy_alive(pid)}")
    t0 = time.time()
    recs = census(pid)
    print(f"anchor: census -> {len(recs)} records in {time.time()-t0:.2f}s "
          f"{[(r['id'], r['type'], round(r['x']), round(r['y'])) for r in recs]}")
    sane = scan(pid, args.max_regions)
    for addr, tw, rid, spr, x, y in sane[:6]:
        print(f"anchor: scan+ {addr:#x} type{tw} id={rid} spr={spr} x={x:.1f} y={y:.1f}")
    movers = [s for s in sane if s[2] >= 90000]
    if len(movers) >= 1:
        a1 = movers[0][0]
        a2 = movers[1][0] if len(movers) > 1 else 0
        n.track(pid, a1, a2, 0, 0)
        time.sleep(0.4)
        st = n.state(pid)
        got = None if st is None else (round(st.p1_x, 2), round(st.p1_y, 2), round(st.p2_x, 2), round(st.p2_y, 2))
        d1x = struct.unpack_from("<f", n.memory(pid, a1 + X_OFF, 4, "/tmp/anchor_x.bin"), 0)[0]
        d1y = struct.unpack_from("<f", n.memory(pid, a1 + Y_OFF, 4, "/tmp/anchor_y.bin"), 0)[0]
        print(f"anchor: tracked {a1:#x}+{a2:#x} -> state p1/p2 = {got}; direct read of {a1:#x} = "
              f"({d1x:.2f}, {d1y:.2f})")
        n.track(pid, 0, 0, 0, 0)
    else:
        print("anchor: no sane record to track")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
