"""The pairing table: screen x beside memory x, same frame (STATE 2026-11-30T07:30Z).

Finds the two fighters in a grabbed frame by colour, as small connected components (the floor
and the HUD are large, so they are rejected by size), and prints each fighter's screen x beside
the memory x from the record file the trainer itself reads (/tmp/nid_state_<iid>.txt). The state
is read just before and just after the grab, so the pair is bounded in time.

Verdict logic: if the screen fighters ARE the pair we drive, the mapping
`screen_x = (mem_x - cam) * zoom` holds with ONE constant zoom across frames; two points give
that zoom each frame, so a constant zoom over frames = same pair. A zoom that jumps frame to
frame means the fighters on screen are not the fighters in those records.

  python3 tools/pair_frame_table.py [iid] [frames] [max_s]
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402

W, H = 640, 480
BAND = (255, 338)   # the fighters stand on the floor; this excludes the HUD text


def grab(disp):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "x11grab",
                        "-video_size", f"{W}x{H}", "-i", disp, "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "ppm", "-"], capture_output=True)
    raw = p.stdout
    if not raw.startswith(b"P6"):
        return None
    parts, i = [], 2
    while len(parts) < 3:
        j = raw.find(b"\n", i)
        if j < 0:
            return None
        parts.extend(raw[i:j].split())
        i = j + 1
    return raw[i:]


def components(px, pred):
    """Connected components (4-way, gap-tolerant) of matching pixels in the band."""
    seen = set()
    out = []
    for y in range(BAND[0], BAND[1]):
        row = y * W * 3
        for x in range(W):
            if (x, y) in seen:
                continue
            o = row + x * 3
            if not pred(px[o], px[o + 1], px[o + 2]):
                continue
            stack, pts = [(x, y)], []
            while stack:
                cx, cy = stack.pop()
                if (cx, cy) in seen or not (BAND[0] <= cy < BAND[1]) or not (0 <= cx < W):
                    continue
                o2 = (cy * W + cx) * 3
                if not pred(px[o2], px[o2 + 1], px[o2 + 2]):
                    continue
                seen.add((cx, cy))
                pts.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0)):
                    if (cx + dx, cy + dy) not in seen:
                        stack.append((cx + dx, cy + dy))
            xs = [a for a, _ in pts]
            ys = [b for _, b in pts]
            out.append({"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
                        "n": len(pts), "xc": sum(xs) / len(xs)})
    # a fighter is a small upright figure: reject the floor, the HUD and stray specks
    return [c for c in out
            if 10 <= (c["y1"] - c["y0"]) <= 45 and 2 <= (c["x1"] - c["x0"]) <= 40
            and 20 <= c["n"] <= 400]


def fighter(px, kind):
    if kind == "yellow":
        pred = lambda r, g, b: r > 200 and g > 190 and b < 110     # (240,240,0)
    else:
        pred = lambda r, g, b: r > 205 and 120 < g < 195 and 25 < b < 110   # (240,160,60)
    cs = components(px, pred)
    if not cs:
        return None
    cs.sort(key=lambda c: c["n"], reverse=True)
    return cs[0]


def state(iid):
    path = f"/tmp/nid_state_{iid}.txt"
    try:
        st = os.stat(path)
        v = open(path).read().split()
        if len(v) < 6:
            return None
        return {"p2_x": float(v[0]), "p2_y": float(v[1]), "p1_x": float(v[2]),
                "p1_y": float(v[3]), "age": time.time() - st.st_mtime}
    except Exception:
        return None


def main():
    iid = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    want = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    max_s = float(sys.argv[3]) if len(sys.argv) > 3 else 600.0
    disp, t0, rows = f":{88 + iid}", time.time(), []
    print(f"display {disp}: collecting {want} frames with both fighters and a fresh state")
    while len(rows) < want and time.time() - t0 < max_s:
        s0 = state(iid)
        px = grab(disp)
        s1 = state(iid)
        if not px or not s0 or not s1 or s1["age"] > 1.5:
            time.sleep(1.0)
            continue
        # READY screen: the fighters stand on pads and never move, and their screen x is the
        # pad, not the arena position. Only pair frames where the memory position is MOVING.
        moved = (abs(s1["p1_x"] - s0["p1_x"]) >= 4.0 or abs(s1["p2_x"] - s0["p2_x"]) >= 4.0)
        if not moved:
            time.sleep(0.7)
            continue
        live = (150.0 <= s1["p1_y"] <= 260.0 or 150.0 <= s1["p2_y"] <= 260.0)
        if not live:
            time.sleep(0.7)
            continue
        y = fighter(px, "yellow")
        o = fighter(px, "orange")
        if not y or not o:
            time.sleep(0.8)
            continue
        if rows:   # stay inside ONE episode: no reset of the memory x, and close in time
            prev = rows[-1]["s1"]
            if (abs(s1["p1_x"] - prev["p1_x"]) > 400.0
                    or abs(s1["p2_x"] - prev["p2_x"]) > 400.0
                    or time.time() - rows[-1]["ts"] > 6.0):
                rows = []
                print("  (episode changed -- restarting the frame set)")
        rows.append({"t": time.strftime("%H:%M:%S"), "ts": time.time(),
                     "y": y, "o": o, "s0": s0, "s1": s1})
        print(f"  frame {len(rows)} at {rows[-1]['t']}  yellow x={y['xc']:.0f} "
              f"(y {y['y0']}..{y['y1']}, n={y['n']})  orange x={o['xc']:.0f} "
              f"(y {o['y0']}..{o['y1']}, n={o['n']})  "
              f"state age {s1['age']:.2f}s p1x={s1['p1_x']:.0f} p2x={s1['p2_x']:.0f}", flush=True)
        time.sleep(0.45)
    if not rows:
        print("FAIL no frame with both fighters and fresh state")
        return 1
    print()
    print(f"{'t':9s} {'fighter':7s} {'screen_x':>8s} {'mem_x':>8s} {'delta':>8s}")
    zooms = []
    for r in rows:
        for nm, comp, key in (("yellow", r["y"], "p1_x"), ("orange", r["o"], "p2_x")):
            print(f"{r['t']:9s} {nm:7s} {comp['xc']:8.1f} {r['s1'][key]:8.1f} "
                  f"{comp['xc'] - r['s1'][key]:8.1f}")
        dscr = r["o"]["xc"] - r["y"]["xc"]
        dmem = r["s1"]["p2_x"] - r["s1"]["p1_x"]
        z = dscr / dmem if dmem else float("nan")
        zooms.append(z)
        print(f"{r['t']:9s} gap     {dscr:8.1f} {dmem:8.1f} {'':8s}  zoom {z:.4f}")
    good = [z for z in zooms if z == z and abs(z) > 1e-6]
    if len(good) >= 2:
        spread = max(good) - min(good)
        print(f"\nzoom over {len(good)} frames: {min(good):.4f}..{max(good):.4f} "
              f"spread {spread:.4f}")
        print("VERDICT: " + ("same pair (constant zoom)" if spread < 0.02 * max(1e-9, abs(good[0]))
                             else "NOT the same pair (zoom jumps between frames)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
