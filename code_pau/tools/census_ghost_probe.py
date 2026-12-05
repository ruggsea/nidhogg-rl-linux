#!/usr/bin/env python3
"""Which 155/244 record is the live fighter and which are frozen ghosts? READ-ONLY, no key presses.

WHY (2026-12-05T07:2xZ). Run 20261205-051642 has 5 rows, all invalid, and four of them measured a
record whose x does not change (g0i0r0's own samples read x=1262.0 for all 2150 samples) while the
census in the same seconds held a SECOND record of our type that moved, and `acquire: ROUND LIVE`
named the moving one as us. Either the window is reading a ghost (an id the game has replaced, whose
last x the spy keeps publishing) or two real records of one type exist. This reads the object table
directly four times, 2.5 s apart, and prints every record with its id, address, sprite and x/y, the
per-look x delta, and NEW when a key `type@addr` appears - so an address reused by a fresh id is
visible as an id change at a constant address.

Reads memory only: it cannot press a key, launch anything or disturb a running window.

cmd: ~/nf-p/pau86/env.sh is required first.
  source ~/nf-p/pau86/env.sh && ~/nf-p/venv/bin/python3 ~/nf-p/code_pau/tools/census_ghost_probe.py
"""
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")

import nidlinux as n                                     # noqa: E402
from tools.identity_press_pixels import records          # noqa: E402


def main(looks=4, gap=2.5, iid=0):
    pid = n._game_pid(iid)
    if not pid:
        print("no game pid for instance", iid)
        return 1
    print(f"pid {pid}, {looks} looks {gap}s apart, read-only")
    snaps = []
    moved = {}
    for k in range(looks):
        r = records(pid)
        snaps.append(r)
        print(f"--- look {k}  {len(r)} records")
        for key in sorted(r, key=lambda kk: (kk.split("@")[0], r[kk]["id"])):
            v = r[key]
            prev = snaps[k - 1].get(key) if k else None
            dx = f" dx={v['x'] - prev['x']:+.1f}" if prev else ""
            tag = ""
            if prev and prev.get("id") != v.get("id"):
                tag = f"  ID CHANGED from {prev['id']}"
            elif k and key not in snaps[k - 1]:
                tag = "  NEW ADDRESS KEY"
            moved.setdefault(v["id"], []).append(v["x"])
            print(f"    {key:22s} id={v['id']:7d} spr={v['spr']:5d} "
                  f"x={v['x']:7.1f} y={v['y']:6.1f}{dx}{tag}")
        time.sleep(gap)
    print("--- x range over the looks, per id (0.0 = never moved) ---")
    for rid, xs in sorted(moved.items()):
        print(f"    id={rid:7d} n={len(xs):2d} range={max(xs) - min(xs):7.1f}  "
              f"first={xs[0]:7.1f} last={xs[-1]:7.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
