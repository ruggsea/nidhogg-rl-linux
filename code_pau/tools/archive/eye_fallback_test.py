#!/usr/bin/env python3
"""Acceptance for the direct-xlib eye fallback: the frame must come out with no window id and no xdotool.

Run on pippi with the game live:

    source ~/nf-p/pau86/env.sh
    cd ~/nf-p/code_pau && ~/nf-p/venv/bin/python3 tools/eye_fallback_test.py

WHY: the whole sight path hung off `window()` -> `xdotool search --name "[Nn]idhogg"`. When that
search returns nothing the eye went blind even though the pixels were readable (the critic measured a
640x480 root on :88 with the game window 0x1c00001 at (160,149), 320x200). `nidlinux._grab_direct` now
reads the display itself and caches the id it finds, so focus and keys are repaired too.

NOTE on the module instance: nidstate loads nidlinux a SECOND time through importlib (module "n"), so a
monkeypatch applied to `import nidlinux` does not reach the code nidstate runs. This test patches
`nidstate.n`, which is the instance that matters.

Exit 0 only when the planted fault bites AND the fallback carries the eye.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .../code_pau
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import nidstate as ns                                       # noqa: E402


def main():
    ok = True
    print("--- 1. planted fault: the fallback disabled, the window search stubbed out ---")
    real_direct, real_window = ns.n._grab_direct, ns.n.window
    stored = dict(ns.n._WINDOW_CACHE)
    try:
        ns.n._grab_direct = lambda i, path: None
        ns.n.window = lambda i: None
        ns.n._WINDOW_CACHE.clear()
        ns.n._FOCUS_AT.clear()
        blind = ns.frame(0, "eye_fault")
        print(f"  nidstate.frame(0) -> {None if blind is None else blind.shape}  (want None)")
        ok = blind is None and ok
    finally:
        ns.n._grab_direct, ns.n.window = real_direct, real_window
        ns.n._WINDOW_CACHE.clear()
        ns.n._WINDOW_CACHE.update(stored)

    print("--- 2. fallback on, window search still stubbed: the eye must carry it ---")
    ns.n.window = lambda i: None
    ns.n._WINDOW_CACHE.clear()
    ns.n._FOCUS_AT.clear()
    f = ns.frame(0, "eye_ok")
    h = None if f is None else f.shape[0]
    print(f"  nidstate.frame(0) -> {None if f is None else f.shape}  (want (200, 320, 3))")
    ok = (f is not None and f.shape == (200, 320, 3)) and ok
    if f is not None:
        wall = ns._wall_x(0, "eye_wall")
        # two counts of the tree's OWN mask: the whole frame, and the fighter band below the pad rows
        # (the critic's 150/149 is the band count; the whole-frame count is larger because the pads
        # are the same colour as the fighter).
        yel, org, band = 0, 0, [0, 0]
        for k, which in enumerate(("yellow", "orange")):
            m = ns._mask(f, which)
            whole = int(m.sum())
            m[int(f.shape[0] * 0.62):, :] = False
            low = int(m.sum())
            if k == 0:
                yel, band[0] = whole, low
            else:
                org, band[1] = whole, low
        geo = ns.n._grab_direct(0, "/tmp/eye_geo.png")
        print(f"  wall_x            -> {wall}  (want 159.5)")
        print(f"  yellow/orange px  -> {yel}/{org} whole frame, {band[0]}/{band[1]} below y=62% "
              f"  (want all > 20; the tree's own _mask)")
        print(f"  window            -> {geo}  (want 29360129 at (160,149) 320x200)")
        ok = wall == 159.5 and yel > 20 and org > 20 and ok
    ns.n.window = real_window
    ns.n._WINDOW_CACHE.clear()
    ns.n._FOCUS_AT.clear()
    ready = ns.enter_ready(0, tries=3)
    print(f"  enter_ready(0)    -> {ready}  (want True on the READY screen)")
    ok = ready and ok
    print("EYE FALLBACK ACCEPTANCE:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
