#!/usr/bin/env python3
"""The park walk must give up at its deadline instead of spinning forever.

WHY: run results/runs/20261205-003640-p1616448 died with
    STALL stage=acquire: identity test (jump, then x-rate) ... stage budget 300s, used 300s - exiting 3
and the alarm's stack dump (`faaaf2e`) named the frame that was spinning:
    nidstate.py:911 in _walk_to_x  <-  nidstate.py:1261 in enter_match_v2  <-  entry_health.py:447
A stale "live" arena room (room 73, census holding only parked sprites at y=96/160) made the walk
unreachable, and nothing bounded it. Now: 20 s per walk, 90 s for enter_match_v2.

The loop is driven with a stub frame whose fighter centroid never moves, so its only exit is the
deadline. No game and no key press are involved (n.key is stubbed out).

cmd:       cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh && python3 tools/entry_deadline_test.py
falsifier: against the pre-patch file, `git show HEAD~1:code_pau/nidstate.py` loaded the same way,
           the same script does not return inside 3 s (the loop has no deadline; only max_steps ends it,
           ~50 iterations x 0.5 s key holds + frame reads)
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidstate as n  # noqa: E402

# nidstate loads nidlinux itself (as `nidstate.n`); the presses go through that instance's key().


def stub_frame(height=200, width=320, blob_x=100):
    """A frame with one orange blob at blob_x: the centroid never reaches a far-away target."""
    a = np.zeros((height, width, 3), dtype=np.uint8)
    a[120:140, blob_x - 6:blob_x + 6] = (255, 160, 40)      # BGRX: orange under _mask("orange")
    return a


def main():
    spins = {"frames": 0, "keys": 0}

    def fake_frame(i, name="f"):
        spins["frames"] += 1
        return stub_frame()

    real_frame, real_key = n.frame, n.n.key
    n.frame = fake_frame
    n.n.key = lambda *a, **k: spins.__setitem__("keys", spins["keys"] + 1)
    try:
        t0 = time.time()
        ok = n._walk_to_x(0, "orange", 500.0, deadline_s=1.0)
        dt = time.time() - t0
    finally:
        n.frame, n.n.key = real_frame, real_key

    print(f"  _walk_to_x(unreachable, deadline_s=1.0) -> {ok} in {dt:.2f}s, "
          f"{spins['frames']} frames, {spins['keys']} presses")
    good = (ok is False) and dt < 3.0 and spins["keys"] >= 1
    print("WALK DEADLINE:", "OK" if good else "FAIL")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
