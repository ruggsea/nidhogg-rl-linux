"""One frame: each fighter's screenshot x beside its memory x (STATE 2026-11-30T07:30Z).

Reads the frame off the display with ffmpeg as raw PPM (no image library needed), finds the
yellow and the orange fighter by colour inside the arena band, and prints them next to the
memory x that the trainer drives (/tmp/nid_state_0.txt, written by nid_state_bridge from the
same 244/155 records). Six frames, so at least one has the fighters moving.

  python3 tools/pair_frame_check.py [iid]
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402

STATE = "/tmp/nid_state_%d.txt"
STATE_PID = "/tmp/nid_state_%d"
W, H = 640, 480


def grab(disp):
    """Raw RGB bytes of one frame."""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "x11grab",
                        "-video_size", f"{W}x{H}", "-i", disp, "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "ppm", "-"],
                       capture_output=True)
    raw = p.stdout
    if not raw.startswith(b"P6"):
        return None
    # P6\n<w> <h>\n255\n
    parts, i = [], 2
    while len(parts) < 3:
        j = raw.find(b"\n", i)
        if j < 0:
            return None
        parts.extend(raw[i:j].split())
        i = j + 1
    return raw[i:]


def clusters(px, pred, band):
    """x positions of the runs of matching pixels in the arena band, biggest runs first."""
    hits = []
    for y in range(band[0], band[1]):
        row = y * W * 3
        for x in range(W):
            o = row + x * 3
            r, g, b = px[o], px[o + 1], px[o + 2]
            if pred(r, g, b):
                hits.append(x)
    if not hits:
        return []
    hits.sort()
    runs, cur = [], [hits[0]]
    for x in hits[1:]:
        if x - cur[-1] <= 6:
            cur.append(x)
        else:
            runs.append(cur)
            cur = [x]
    runs.append(cur)
    runs.sort(key=len, reverse=True)
    return [(min(run), max(run), len(run)) for run in runs[:4]]


def mem_state(iid, pid=None):
    for path in ([STATE_PID % pid] if pid else []) + [STATE % iid]:
        try:
            st = os.stat(path)
            v = open(path).read().split()
            if len(v) < 6:
                continue
            return {"p1_x": float(v[2]), "p2_x": float(v[0]),
                    "p1_y": float(v[3]), "p2_y": float(v[1]),
                    "path": path, "age": time.time() - st.st_mtime}
        except Exception:
            continue
    return None


def main():
    iid = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    disp = f":{88 + iid}"
    yellow = lambda r, g, b: r > 190 and g > 170 and b < 110
    orange = lambda r, g, b: r > 190 and 95 < g < 175 and b < 90
    band = (200, 330)          # the arena floor region on the 640x480 grab
    print(f"display {disp}  band y={band[0]}..{band[1]}")
    print(f"{'frame':5s} {'fighter':7s} {'screen_x':>9s} {'mem_x':>8s} {'delta':>7s}   top colour runs")
    best = None
    for k in range(6):
        mem = mem_state(iid, int(sys.argv[2]) if len(sys.argv) > 2 else None)
        px = grab(disp)
        time.sleep(0.35)
        if not px:
            print(f"{k:5d} no frame")
            continue
        ys = clusters(px, yellow, band)
        os_ = clusters(px, orange, band)
        for name, cl, mkey in (("yellow", ys, "p1_x"), ("orange", os_, "p2_x")):
            if not cl:
                print(f"{k:5d} {name:7s} {'-':>9s} {mem[mkey] if mem else -1:8.1f} {'-':>7s}   none")
                continue
            lo, hi, cnt = cl[0]
            sx = (lo + hi) / 2.0
            print(f"{k:5d} {name:7s} {sx:9.1f} {mem[mkey] if mem else -1:8.1f} "
                  f"{(sx - mem[mkey]) if mem else 0:7.1f}   "
                  + " ".join(f"[{a}..{b}]n{c}" for a, b, c in cl))
        if mem:
            print(f"      mem {mem['path']} age {mem['age']:.2f}s "
                  f"p1=({mem['p1_x']:.1f},{mem['p1_y']:.1f}) p2=({mem['p2_x']:.1f},{mem['p2_y']:.1f})")
        if ys and os_ and mem:
            sy, so = (ys[0][0] + ys[0][1]) / 2.0, (os_[0][0] + os_[0][1]) / 2.0
            dmem = mem["p2_x"] - mem["p1_x"]
            dscr = so - sy
            print(f"      -> screen gap {dscr:+7.1f} px   memory gap {dmem:+8.1f} px   "
                  f"scale {dscr / dmem if dmem else float('nan'):.4f}")
            best = best or {"sy": sy, "so": so, "dmem": dmem}
    return 0


if __name__ == "__main__":
    sys.exit(main())
