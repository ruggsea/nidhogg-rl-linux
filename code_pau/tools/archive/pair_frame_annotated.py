"""Annotated frames: drawn fighters with 244/155 read DIRECTLY at the grab (critic route (i) step d).

The earlier pairing table paired the screen centroids with `/tmp/nid_state_0.txt`, which lags up
to 1.5 s and carries the bridge's named records, not the 244/155 player records. This tool reads
`244+0xEC` and `155+0xEC` through `nidlinux` in the same instant as the grab (before and after),
draws every detected fighter box on the frame, and labels each with its screen x and its direct
memory x. 4-6 frames while holding `d`, then `a`.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/pair_frame_annotated.py [frames] [outdir]

Look at the PNGs: if the drawn yellow moves while 244 stays put, or the drawn fighters stay
uncrossed while the direct reads cross, the driven pair is not the drawn pair on direct reads.
"""
import json
import os
import struct
import sys
import time
from pathlib import Path

CODE = os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau")
sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                     # noqa: E402
import nidstate as s                     # noqa: E402
from tools import death_detector as dd   # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.pair_frame_table import W, H, grab, fighter   # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

ID_OFF, X_OFF = 0xB4, 0xEC
IID = 0


def f32(raw):
    return struct.unpack("<f", raw)[0] if raw and len(raw) >= 4 else None


def rd(pid, addr, tries=4):
    """(x, id) of one object record, read directly through nidlinux (retried: L56 flake)."""
    for _ in range(tries):
        xr = n.memory(pid, addr + X_OFF, 4, "/tmp/pfa_x.bin")
        ir = n.memory(pid, addr + ID_OFF, 4, "/tmp/pfa_id.bin")
        if xr and ir:
            return f32(xr), struct.unpack("<I", ir)[0]
        time.sleep(0.03)
    return None, None


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    outdir = Path(sys.argv[2] if len(sys.argv) > 2 else
                  os.path.expanduser("~/nf-p/pau86/results/pairing"))
    outdir.mkdir(parents=True, exist_ok=True)
    pid, how, trace = rsp.enter_bound(iid=IID, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair how={how} trace={trace}")
        return 1
    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 244/155 records")
        return 1
    a244, a155 = objs[244][0], objs[155][0]
    print(f"pid={pid} how={how} 244@{a244:#x} 155@{a155:#x} room={s.room_index(IID)}")
    font = ImageFont.load_default(size=18)
    rows = []

    def frame(tag):
        x244a, id244a = rd(pid, a244)
        x155a, id155a = rd(pid, a155)
        px = grab(f":{88 + IID}")
        x244b, id244b = rd(pid, a244)
        x155b, id155b = rd(pid, a155)
        if not px or x244b is None or x155b is None:
            print(f"  {tag}: read/grab failed -- skipped")
            return False
        y, o = fighter(px, "yellow"), fighter(px, "orange")
        if not y or not o:
            print(f"  {tag}: no drawn pair (yellow={bool(y)} orange={bool(o)}) -- skipped")
            return False
        im = Image.frombytes("RGB", (W, H), px).resize((W * 2, H * 2), Image.NEAREST)
        d = ImageDraw.Draw(im)
        for comp, col in ((y, (0, 255, 0)), (o, (0, 180, 255))):
            d.rectangle([comp["x0"] * 2, comp["y0"] * 2, comp["x1"] * 2, comp["y1"] * 2],
                        outline=col, width=2)
        yy = max(4, y["y0"] * 2 - 44)
        d.text((8, yy), f"YELLOW screen x={y['xc']:.0f}  mem244 x={x244b} id={id244b}",
               fill=(0, 255, 0), font=font)
        d.text((8, yy + 22), f"ORANGE screen x={o['xc']:.0f}  mem155 x={x155b} id={id155b}",
               fill=(0, 180, 255), font=font)
        d.text((8, max(4, o["y0"] * 2 - 22)), tag, fill=(255, 255, 255), font=font)
        path = outdir / f"pair_{len(rows) + 1:02d}_{tag.replace(' ', '_')}_{int(time.time())}.png"
        im.save(path)
        rows.append({"tag": tag, "png": str(path), "t": round(time.time(), 2),
                     "yellow_scr": round(y["xc"], 1), "orange_scr": round(o["xc"], 1),
                     "x244": x244b, "id244": id244b, "x155": x155b, "id155": id155b,
                     "x244_pre": x244a, "x155_pre": x155a,
                     "yellow_box": [y["x0"], y["y0"], y["x1"], y["y1"]],
                     "orange_box": [o["x0"], o["y0"], o["x1"], o["y1"]],
                     "room": s.room_index(IID)})
        print(f"  {len(rows)} {tag}: yellow scr {y['xc']:.0f} mem244 {x244b} (pre {x244a})"
              f" | orange scr {o['xc']:.0f} mem155 {x155b} (pre {x155a}) room={s.room_index(IID)}",
              flush=True)
        return True

    try:
        n.keydown(IID, "d")
        t0 = time.time()
        while len(rows) < max(3, want // 2) and time.time() - t0 < 3.2:
            frame(f"hold D t={time.time() - t0:.1f}s")
            time.sleep(0.45)
        n.keyup(IID, "d")
        time.sleep(0.3)
        n.keydown(IID, "a")
        t1 = time.time()
        while len(rows) < want and time.time() - t1 < 3.2:
            frame(f"hold A t={time.time() - t1:.1f}s")
            time.sleep(0.45)
    finally:
        for k in ("d", "a", "w", "s", "f", "g", "Left", "Right"):
            try:
                n.keyup(IID, k)
            except Exception:
                pass

    if len(rows) < 3:
        print(f"FAIL only {len(rows)} usable frames")
        return 1
    json.dump(rows, open(outdir / f"pair_frames_{time.strftime('%Y%m%dT%H%M%SZ')}.json", "w"), indent=1)
    print("\n frame  yel_scr  org_scr  dscr  mem244  mem155  dmem  d244  d155")
    for r in rows:
        print(f" {r['tag'][-5:]:>6} {r['yellow_scr']:8.1f} {r['orange_scr']:8.1f} "
              f"{r['orange_scr'] - r['yellow_scr']:6.1f} {r['x244']:7.1f} {r['x155']:7.1f} "
              f"{r['x155'] - r['x244']:6.1f}")
    scr = [r["yellow_scr"] for r in rows]
    mem = [r["x244"] for r in rows]
    print(f"drawn yellow travel {max(scr) - min(scr):.1f} px; 244 travel {max(mem) - min(mem):.1f} px")
    print("png dir:", outdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
