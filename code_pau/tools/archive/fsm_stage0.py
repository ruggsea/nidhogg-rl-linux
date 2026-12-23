#!/usr/bin/env python3
"""Stage 0 plumbing audit for the round-FSM harness: measure the three numbers before building on them.

    python3 tools/fsm_stage0.py [--display :88] [--frames 30]

1. the CURRENT grab path (`identity_press_pixels.grab`: one ffmpeg spawn + decode per frame),
2. a STREAMING ffmpeg pipeline (one process, raw frames), which is what an FSM loop would use,
3. how often the sprite detector finds both fighters in those frames.

Measured 2026-12-09T00:0xZ on pippi `:88` (640x480): spawn 198 ms (5.0 Hz), stream 33.3 ms (30 Hz), and the
detector found no yellow sprite in 15 spawn-grabs while the display was showing the title screen - which is
why the detection rate is measured beside the latency rather than assumed.

`ffmpeg` is not on PATH in the farm's environment; the wrapper at `~/nf-p/nidroot/wrap-bin/ffmpeg` (proot rootfs)
must be on PATH, which this script adds itself.
"""
import argparse
import os
import statistics
import subprocess
import sys
import time

WRAP = os.path.expanduser("~/nf-p/nidroot/wrap-bin")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def timed_spawn_grabs(n, display):
    from tools.identity_press_pixels import grab, fighter
    ts, found = [], 0
    for _ in range(n):
        t = time.time()
        px = grab(display)
        ts.append(time.time() - t)
        if px is not None:
            for kind in ("yellow", "orange"):
                found += 1 if fighter(px, kind) else 0
    return ts, found


def timed_stream(n, display, w=640, h=480):
    ffmpeg = os.path.join(WRAP, "ffmpeg")
    env = dict(os.environ, PATH=WRAP + ":" + os.environ.get("PATH", ""))
    p = subprocess.Popen([ffmpeg, "-loglevel", "error", "-f", "x11grab",
                          "-video_size", "%dx%d" % (w, h), "-i", display,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    size, times = w * h * 3, []
    try:
        for _ in range(n):
            t = time.time()
            buf = p.stdout.read(size)
            times.append(time.time() - t)
            if not buf or len(buf) < size:
                break
    finally:
        p.kill()
    return times[2:]     # drop the pipeline fill


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--display", default=":88")
    ap.add_argument("--frames", type=int, default=30)
    a = ap.parse_args()
    os.environ.setdefault("DISPLAY", a.display)
    ts, found = timed_spawn_grabs(min(15, a.frames), a.display)
    print("spawn grab: n=%d median %.1f ms p95 %.1f ms -> %.1f Hz ceiling; sprites found %d of %d checks"
          % (len(ts), 1000 * statistics.median(ts),
             1000 * sorted(ts)[max(0, int(0.95 * len(ts)) - 1)], 1.0 / statistics.median(ts),
             found, 2 * min(15, a.frames)))
    st = timed_stream(a.frames, a.display)
    if st:
        print("streaming : n=%d median %.1f ms p95 %.1f ms -> %.1f Hz"
              % (len(st), 1000 * statistics.median(st),
                 1000 * sorted(st)[max(0, int(0.95 * len(st)) - 1)], 1.0 / statistics.median(st)))
    else:
        print("streaming : no frames read")


if __name__ == "__main__":
    main()
