"""Read-only: does drawing facing, or the camera, decide whether the yellow sprite's delta keeps the record's sign?

The 30 opposing rows in `results/runs/*/episodes.jsonl` cannot be answered from their own data: no frame
is kept per row (`train_win.py` never grabs one, `identity_press_pixels.py` overwrites three fixed /tmp
files per episode) and the row carries no position, so facing for a row that already happened is gone.
This probe answers the mechanism prospectively without touching the episode: nothing is pressed, no state
file is written. The trainer owns the game; this only reads memory and grabs the screen.

Per sample it records the median yellow and orange centroid and, for every 155/244 record, its id, sprite,
x, y and facing (float at 0xD8, ±1.0). Consecutive samples give deltas, so each one can be asked:

  - does the yellow centroid move WITH the record that moved (sign kept) or AGAINST it (sign inverted),
  - what was that record's facing, and
  - what did the camera do? The camera offset is recoverable as record_x - sprite_x when the yellow
    sprite is the one tracking a record, and a sprite delta = record delta - camera delta, so a camera
    that moves further than the fighter turns the drawn delta negative while the record's stays positive.

Mirroring on its own cannot invert a translation (a mirrored sprite has the same centroid, its bbox is the
same, and a delta of x is a translation), so the facing branch needs an asymmetric appendage drawn on the
facing side (blade, hair) whose pose changes between the two checkpoints; that shows up here as a yellow
delta of roughly constant size whose sign follows facing rather than the record.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/facing_probe.py [seconds] [step]
"""
import statistics
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import death_detector as dd            # noqa: E402
from tools.pair_frame_table import grab, fighter  # noqa: E402

REC, FACE, X = 0x200, 0xD8, 0xEC


def sane(x, y):
    return 0.0 <= x <= 4000.0 and 0.0 <= y <= 300.0


def actors(pid):
    """{type@addr: {id, spr, x, y, facing}} for every 155/244 record that reads back sanely."""
    out = {}
    for typ, recs in (dd.find_player_candidates(pid) or {}).items():
        for addr, _rid, _spr in recs:
            raw = n.memory(pid, addr, REC, "/tmp/facing_%x.bin" % (addr & 0xFFFF))
            if not raw or len(raw) < REC:
                continue
            u = struct.unpack("<128I", raw)
            x = struct.unpack("<f", raw[X:X + 4])[0]
            y = struct.unpack("<f", raw[X + 4:X + 8])[0]
            f = struct.unpack("<f", raw[FACE:FACE + 4])[0]
            if not sane(x, y):
                continue
            out[f"{typ}@{addr:#x}"] = {"id": u[0xB4 // 4], "spr": u[0xBC // 4],
                                       "x": round(x, 1), "y": round(y, 1), "f": round(f, 1)}
    return out


def sprite(kind, shots=1):
    vals = []
    for _ in range(shots):
        px = grab(":88")
        if px:
            c = fighter(px, kind)
            if c:
                vals.append((c["xc"], c["x0"], c["x1"]))
        time.sleep(0.10)
    if not vals:
        return None
    return {"xc": round(statistics.median(v[0] for v in vals), 1),
            "x0": round(statistics.median(v[1] for v in vals), 1),
            "x1": round(statistics.median(v[2] for v in vals), 1)}


def snap(pid):
    return {"y": sprite("yellow"), "a": actors(pid), "t": time.time()}


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    step = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    pid = n._game_pid(0)                                   # the running game, never a launch
    if not pid:
        print("FACING PROBE no game pid on :88")
        return 1
    print(f"FACING PROBE pid={pid} seconds={secs} step={step} (read-only: no key, no state write)")
    prev, rows, t0 = None, [], time.time()
    while time.time() - t0 < secs:
        s = snap(pid)
        if prev:
            y = (s["y"] or {}).get("xc")
            yp = (prev["y"] or {}).get("xc")
            dy = round(y - yp, 1) if (y is not None and yp is not None) else None
            moved = {k: round(rec["x"] - prev["a"][k]["x"], 1)
                     for k, rec in s["a"].items() if k in prev["a"]}
            big = {k: v for k, v in moved.items() if abs(v) >= 3.0}
            for k, v in sorted(big.items(), key=lambda kv: -abs(kv[1]))[:2]:
                f = s["a"][k]["f"]
                cam = round(s["a"][k]["x"] - y, 1) if y is not None else None
                camp = round(prev["a"][k]["x"] - yp, 1) if yp is not None else None
                dc = round(cam - camp, 1) if (cam is not None and camp is not None) else None
                # |dy| <= 1 is the camera-locked case train_win.py accepts (ident_consistent,
                # screen_noise=1.0): the sprite stands still while the camera follows. Labelling it
                # "against" counted 3 of 8 non-events in the first live run.
                verdict = ("no-yellow" if dy is None else
                           "locked" if abs(dy) <= 1.0 else
                           "with" if (dy > 0) == (v > 0) else "against")
                rows.append({"t": round(s["t"] - t0, 2), "rec": k, "facing": f, "dx": v,
                             "dy": dy, "d_camera": dc, "verdict": verdict})
                print(f"t={rows[-1]['t']:5.2f} {k:18s} facing={f:+.0f} dx={v:+7.1f} "
                      f"yellow_dy={dy if dy is not None else 'None':>7} "
                      f"d_camera={dc if dc is not None else 'None':>7} -> {verdict}")
        prev = s
        time.sleep(step)
    print("\nBY FACING (samples with |record dx| >= 3 and a yellow centroid both sides)")
    for f in (-1.0, 1.0):
        sub = [r for r in rows if r["facing"] == f and r["verdict"] in ("with", "against")]
        if not sub:
            continue
        w = sum(1 for r in sub if r["verdict"] == "with")
        print(f"  facing {f:+.0f}: {len(sub):3d} samples, with {w:3d}, against {len(sub) - w:3d}")
    inv = [r for r in rows if r["verdict"] == "against"]
    print(f"\nINVERTED SAMPLES {len(inv)}")
    for r in inv:
        print(f"  t={r['t']:5.2f} {r['rec']:18s} facing={r['facing']:+.0f} record dx={r['dx']:+.1f} "
              f"yellow dy={r['dy']:+.1f} camera moved {r['d_camera']:+.1f} "
              f"(camera {abs(r['d_camera']) > abs(r['dx']) and 'further than the fighter' or 'no further'})")
    print(f"\nsamples={len(rows)} inverted={len(inv)} "
          f"inverted_share={round(100.0 * len(inv) / len(rows), 1) if rows else None}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
