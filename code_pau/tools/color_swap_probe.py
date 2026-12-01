#!/usr/bin/env python3
"""One bounded step against the LIVE game: press these keys, then read one frame.

Built for the CHANGE COLOR question (DECISIONS 2026-12-01T10:55Z): every step is a named frame,
a room index and Pau's own tally read, so each press can be judged before the next one is made.
It NEVER launches the game and refuses to act when no live instance exists (briefs/README.md,
commit 06181c7: two runs were lost to a probe relaunching over the game it had just started).

  cd ~/nf-p/code_pau && ~/nf-p/venv/bin/python tools/color_swap_probe.py TAG [KEYSYM ...]
      [--settle 1.2] [--sample 0] [--out DIR]

  TAG         frame name, e.g. 03_after_change_color
  KEYSYM      pressed in order, `hold` 0.12 s, `--settle` s between them and before the read
  --hold S    key hold, default 0.12 s (a short press falls between frames)
  --sample N  sample the room index every 20 ms for N s after the last key, print the transitions
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
os.environ.setdefault("NIDFARM", "/home/ruggsea/nf-p/pau86")
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                              # noqa: E402
import nidstate as s                              # noqa: E402
import nidmem_room as mr                          # noqa: E402
from tools.round_tally_probe import read_pair, Rooms, transitions   # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))

# The CHANGE COLOR panel draws the P1 palette row as eight 13-px cells whose selected cell is
# outlined in white. Measured from two frames of 2026-12-01: the outline box starts at x=132 for
# the first cell (yellow) and x=145 for the second (lime=index 2), so boxes are 132+13k, 8 cells.
PICK_Y = (80, 96)          # the P1 palette row only: the P2 row starts at y=96 and carries its
                           # own outline, which is what made the first detector read one cell low
PICK_X0, PICK_STEP = 132, 13


def picked_cell(rgb):
    """Index 0..7 of the outlined cell on the P1 row, or None if no outline is measurable."""
    import numpy as np
    a = np.asarray(rgb)
    white = (a[:, :, 0] > 225) & (a[:, :, 1] > 225) & (a[:, :, 2] > 225)
    for y in range(PICK_Y[0], PICK_Y[1]):
        row = white[y]
        x = 130
        while x < 250:
            if row[x]:
                run = x
                while run < 250 and row[run]:
                    run += 1
                if 8 <= run - x <= 16:            # one cell's top border
                    k = int(round((x - PICK_X0) / PICK_STEP))
                    return k if 0 <= k <= 7 else None
                x = run
            x += 1
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--settle", type=float, default=1.2)
    ap.add_argument("--hold", type=float, default=0.12)
    ap.add_argument("--pick", type=int, default=None,
                    help="press toward this palette cell (0 yellow, 1 orange, ...) until it is the "
                         "outlined one; each press is measured, at most --tries of them")
    ap.add_argument("--tries", type=int, default=14)
    ap.add_argument("--spy", action="store_true",
                    help="send the press from inside the game process (n.spy_key), ms = --hold*1000")
    ap.add_argument("--sample", type=float, default=0.0)
    ap.add_argument("--out", default=os.environ.get(
        "NID_SWAP_OUT", "/home/ruggsea/nf-p/pau86/results/runs/color_swap"))
    a = ap.parse_args()

    pid = s.pid_of(IID)
    if not pid:
        print("NO LIVE INSTANCE for instance 0: refusing to launch anything (briefs/README.md)")
        return 3
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    base = mr.exe_base(pid)
    if a.pick is not None:
        seen = []
        for _ in range(a.tries):
            cell = picked_cell(n.frame(IID, str(out / "pick.png")))
            seen.append(cell)
            if cell == a.pick:
                break
            if cell is None:
                time.sleep(0.5)
                continue
            # shortest way round the eight cells
            d = (a.pick - cell) % 8
            key = "Right" if d <= 4 else "Left"
            if a.spy:
                n.spy_key(pid, key, ms=int(a.hold * 1000))
            else:
                n.key(IID, key, hold=a.hold)
            time.sleep(a.settle)
        print("pick cells seen:", seen)
        a.keys = list(a.keys)
    for key in a.keys:
        if a.spy:
            n.spy_key(pid, key, ms=int(a.hold * 1000))
        else:
            n.key(IID, key, hold=a.hold)
        time.sleep(a.settle)
    tr = None
    if a.sample > 0:
        sampler = Rooms(pid, base)
        sampler.start()
        time.sleep(a.sample)
        tr = transitions(sampler.stop())
    row = read_pair(IID, pid, base, out / f"{a.tag}.png", a.tag)
    row.update(presses=a.keys, settle=a.settle, hold=a.hold, spy=a.spy, transitions=tr, pid=pid)
    print(json.dumps({k: row.get(k) for k in
                      ("tag", "frame", "ready", "yellow", "orange", "bars", "room", "presses")}))
    if tr is not None:
        print("transitions", tr)
    with (out / "steps.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
