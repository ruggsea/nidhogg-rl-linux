"""Does a key reach the game? Grab the window, send keys, grab again, count changed pixels.

The rig could not answer this: no window manager means no focus read-back, and ffmpeg x11grab hung
on :88. This reads the window with python-xlib (nidlinux.grab) and compares two frames, so "the key
did nothing" and "nothing observes the screen" stop looking the same.

    python3 tools/screen_diff.py                 # Escape, then d
    python3 tools/screen_diff.py Return
    python3 tools/screen_diff.py --keys d,Return --wait 2
"""
import argparse
import hashlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nidlinux as n  # noqa: E402


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()[:12]


def diff_pixels(a, b):
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return -1
    bbox = ImageChops.difference(ia, ib).getbbox()
    if bbox is None:
        return 0
    return sum(1 for px in ImageChops.difference(ia, ib).convert("L").getdata() if px > 8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keys", nargs="?", default="Escape,d", help="comma-separated keysym names")
    ap.add_argument("--iid", type=int, default=0)
    ap.add_argument("--wait", type=float, default=1.5, help="seconds after the keys")
    args = ap.parse_args()

    a = n.grab(args.iid, "/tmp/sd_before.png")
    if a is None:
        print("no screenshot: no window, or the read failed")
        return 1
    w = n.window(args.iid)
    for k in args.keys.split(","):
        n.key(args.iid, k.strip(), hold=0.15 if k.strip() == "Return" else 0.0)
        time.sleep(0.4)
    time.sleep(args.wait)
    b = n.grab(args.iid, "/tmp/sd_after.png")
    if b is None:
        print(f"before={md5(a)} window={w} | after: no screenshot")
        return 1
    d = diff_pixels(a, b)
    print(f"window={w} before={md5(a)} after={md5(b)} changed_pixels={d} keys={args.keys}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
