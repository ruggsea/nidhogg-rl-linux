"""Read-only: is the camera measurable from the screen alone, and does it say which sprite is whose fighter?

`d7e9593` showed the reader measures screen displacement and calls it the fighter's: a sprite delta is
`record delta - camera delta`, so when the stage scrolls further than the fighter walks, the sign of the
drawn delta flips (the 30 opposing rows). The fix that suggests is to compare against `kd - camera_delta`
instead of `0.494 * kd`, but a check whose camera comes out of the same two numbers (`camera = kd - drawn`)
is a definition and can never fail. So the camera must be an INDEPENDENT measurement, and there are only
two on offer here: a camera field in memory, or the second sprite.

This tool tests the second one, and it costs the game nothing: no key, no state write, the trainer keeps
playing. Per sample it records both centroids and every 155/244 record's x, id, sprite and facing (0xD8).
For consecutive samples, with the two fighters' records (largest |dx|), the two candidate pairings are:

  A: yellow == record 1, orange == record 2   ->  cam = dx1 - dy_yellow,  cam = dx2 - dy_orange
  B: yellow == record 2, orange == record 1   ->  cam = dx2 - dy_yellow,  cam = dx1 - dy_orange

The camera is one object: under the TRUE pairing both estimates agree (within the centroid noise), under
the false pairing they differ by one fighter's step. That is a falsifiable statement, it needs no new field
in the row, and it answers the 30 differently from a sign flip: those rows would be the ones where the
colour-to-fighter assignment was the other way round, which is a per-episode measurement, not a convention.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/camera_split.py [seconds] [step]
"""
import statistics
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import death_detector as dd            # noqa: E402
from tools.pair_frame_table import grab, fighter  # noqa: E402

REC, TYPE, ID, FACE, X, SPR = 0x200, 0xB8, 0xB4, 0xD8, 0xEC, 0xBC
TOL = 3.0            # px: centroid median noise measured on the walk cycle


def sane(x, y):
    return 0.0 <= x <= 4000.0 and 0.0 <= y <= 300.0


def actors(pid):
    out = {}
    for typ, recs in (dd.find_player_candidates(pid) or {}).items():
        for addr, _rid, _spr in recs:
            raw = n.memory(pid, addr, REC, "/tmp/camsplit_%x.bin" % (addr & 0xFFFF))
            if not raw or len(raw) < REC:
                continue
            u = struct.unpack("<128I", raw)
            x = struct.unpack("<f", raw[X:X + 4])[0]
            y = struct.unpack("<f", raw[X + 4:X + 8])[0]
            if not sane(x, y):
                continue
            out[f"{typ}@{addr:#x}"] = {"id": u[ID // 4], "spr": u[SPR // 4],
                                       "x": round(x, 1), "y": round(y, 1),
                                       "f": round(struct.unpack("<f", raw[FACE:FACE + 4])[0], 1)}
    return out


def one(kind):
    px = grab(":88")
    if not px:
        return None
    c = fighter(px, kind)
    return round(c["xc"], 1) if c else None


def snap(pid):
    return {"y": one("yellow"), "o": one("orange"), "a": actors(pid), "t": time.time()}


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 120.0
    step = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    pid = n._game_pid(0)
    if not pid:
        print("CAMERA SPLIT no game pid on :88")
        return 1
    print(f"CAMERA SPLIT pid={pid} seconds={secs} (read-only: no key, no state write)")
    prev, pairs, t0 = None, [], time.time()
    while time.time() - t0 < secs:
        s = snap(pid)
        if prev and s["y"] is not None and s["o"] is not None \
                and prev["y"] is not None and prev["o"] is not None:
            dy = round(s["y"] - prev["y"], 1)
            do = round(s["o"] - prev["o"], 1)
            moved = {k: round(v["x"] - prev["a"][k]["x"], 1)
                     for k, v in s["a"].items() if k in prev["a"]
                     and v["spr"] == prev["a"][k]["spr"]}
            big = sorted(((k, v) for k, v in moved.items() if abs(v) >= 3.0),
                         key=lambda kv: -abs(kv[1]))[:2]
            if len(big) == 2:
                (k1, d1), (k2, d2) = big
                a1, a2 = d1 - dy, d2 - do          # pairing A: yellow->k1, orange->k2
                b1, b2 = d2 - dy, d1 - do          # pairing B: swapped
                spreadA, spreadB = abs(a1 - a2), abs(b1 - b2)
                pick = "A" if spreadA <= spreadB else "B"
                cam = round((a1 + a2) / 2.0, 1) if pick == "A" else round((b1 + b2) / 2.0, 1)
                pairs.append({"spreadA": spreadA, "spreadB": spreadB, "pick": pick,
                              "cam": cam, "dy": dy, "do": do, "d1": d1, "d2": d2,
                              "k1": k1, "k2": k2, "f1": s["a"][k1]["f"], "f2": s["a"][k2]["f"]})
                print(f"t={round(s['t'] - t0, 1):6.1f} {k1:18s} dx={d1:+7.1f} f={s['a'][k1]['f']:+.0f} | "
                      f"{k2:18s} dx={d2:+7.1f} f={s['a'][k2]['f']:+.0f} | yellow={dy:+7.1f} orange={do:+7.1f} | "
                      f"spread A={spreadA:6.1f} B={spreadB:6.1f} -> pairing {pick}, cam={cam:+7.1f}")
        prev = s
        time.sleep(step)

    print("\nSUMMARY (the camera is one object: the true pairing has the smaller spread)")
    if not pairs:
        print("  no pair had two moving records and both centroids - nothing judged")
        return 0
    A = sum(1 for p in pairs if p["pick"] == "A")
    both = sum(1 for p in pairs if min(p["spreadA"], p["spreadB"]) <= TOL)
    print(f"  pairs={len(pairs)}  pairing A chosen {A}, B {len(pairs) - A}")
    print(f"  pairs where the chosen pairing agrees within {TOL:.0f} px: {both} of {len(pairs)}")
    print(f"  pairs where NEITHER pairing agrees: {sum(1 for p in pairs if min(p['spreadA'], p['spreadB']) > TOL)}")
    print("\nINVERTED-SIGN PAIRS (yellow dy and the chosen record's dx disagree in sign)")
    inv = [p for p in pairs if p["dy"] * (p["d1"] if p["pick"] == "A" else p["d2"]) < 0
           and abs(p["dy"]) > 1.0]
    for p in inv:
        kd = p["d1"] if p["pick"] == "A" else p["d2"]
        print(f"  {p['k1']:18s} dx={kd:+7.1f} yellow={p['dy']:+7.1f} camera={p['cam']:+7.1f} "
              f"(dx - camera = {round(kd - p['cam'], 1):+7.1f}) facings {p['f1']:+.0f}/{p['f2']:+.0f}")
    print(f"  inverted pairs: {len(inv)} of {len(pairs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
