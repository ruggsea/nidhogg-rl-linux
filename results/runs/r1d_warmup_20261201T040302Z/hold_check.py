"""R1d hold discriminator: does a held key move a fighter in the live room-29 match?

One-off measurement kept with its evidence (run dir, not a repo tool). No relaunch: attaches to
whatever instance 0 is showing. For each key: release everything, read both drawn centroids, hold
the key for `secs`, sample the centroids every 0.4 s, release, read again, print the series and the
room. Exits after all keys.

  python hold_check.py [--inst 0]
"""
import argparse
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                                  # noqa: E402
from tools import round_tally_probe as rtp            # noqa: E402
from tools.pair_frame_table import grab, fighter       # noqa: E402

ALL = ("Left", "Right", "a", "d", "f", "g", "w", "s")


def cent(kind):
    px = grab(":88")
    c = fighter(px, kind) if px else None
    return None if not c else round(c["xc"], 1)


def release_all(pid):
    for k in ALL:
        try:
            n.spy_keyup(pid, k)
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", type=int, default=0)
    ap.add_argument("--secs", type=float, default=5.0)
    a = ap.parse_args()
    pid = rtp.pid_of(a.inst)
    base = rtp.mr.exe_base(pid)
    print("pid", pid, "room", rtp.read_room(pid, base), flush=True)
    release_all(pid)
    time.sleep(1.0)
    for key in ("d", "a", "Right", "Left", "f"):
        y0, o0 = cent("yellow"), cent("orange")
        n.spy_keydown(pid, key)
        t0, series = time.time(), []
        while time.time() - t0 < a.secs:
            time.sleep(0.4)
            series.append((round(time.time() - t0, 1), cent("yellow"), cent("orange")))
        n.spy_keyup(pid, key)
        time.sleep(0.5)
        y1, o1 = cent("yellow"), cent("orange")
        print("HOLD %-6s %ss  yellow %s -> %s   orange %s -> %s   room %s"
              % (key, a.secs, y0, y1, o0, o1, rtp.read_room(pid, base)), flush=True)
        print("   series", series[:3], "...", series[-2:], flush=True)
    release_all(pid)


if __name__ == "__main__":
    main()
