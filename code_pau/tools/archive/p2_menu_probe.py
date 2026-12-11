#!/usr/bin/env python3
"""Does P2's key set open the pause menu? One run: READY, one press per P2 key, one frame each.

The question (docs/PREREG-ROUND-TALLY-R1e.md, "What would falsify it"): can orange forfeit at
all? P1 forfeits through `Escape, Down, Down, Return, Return`
(code_pau/game_rounds_forfeit.py:42-51). Only the arrows are proven for P2 (docs/PROVEN.md:27).

The measurement is not a claim: frames are saved and read by eye, nothing is graded here.

  READY  -> frame A                     (frame + room + Pau's tally read)
  Down   -> frame B   P2's proven key   (arrow)
  Return -> frame C   P2's likely confirm key
  Escape -> frame D   CONTROL: the documented P1 opener, so a null above is not a dead rig
  Escape -> frame E   (does the overlay close?)

Every step prints the room index and the tally rects on the same frame. Usage:
  cd ~/nf-p/code_pau && ~/nf-p/venv/bin/python tools/p2_menu_probe.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
os.environ.setdefault("NIDFARM", "/home/ruggsea/nf-p/pau86")
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                      # noqa: E402
import nidstate as s                      # noqa: E402
import nidmem_room as mr                  # noqa: E402
from tools.round_tally_probe import read_pair   # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
OUT = Path(os.environ.get("NID_P2MENU_OUT", "/home/ruggsea/nf-p/pau86/results/runs/p2menu"))
STEPS = [("A_ready", None), ("B_down", "Down"), ("C_return", "Return"),
         ("D_escape", "Escape"), ("E_escape", "Escape")]


def shot(tag: str) -> dict:
    pid = s.pid_of(IID)
    if not pid:
        return {"tag": tag, "frame": False, "room": None}
    r = read_pair(IID, pid, mr.exe_base(pid), OUT / f"{tag}.png", tag)
    r["tag"] = tag
    print(json.dumps({k: r.get(k) for k in ("tag", "frame", "ready", "yellow", "orange", "room", "shot")}))
    return r


def main() -> int:
    """No launching: this measures a screen, it does not set one up (a probe that relaunched here
    killed the game it had just started, twice). Launch separately, then run this."""
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    while not s.pid_of(IID) and time.time() - t0 < 90:
        time.sleep(2)
    if not s.pid_of(IID):
        print("NO GAME PID for instance 0: launch it first (env.sh + nidlinux.start_ids([0]))")
        return 3
    if not s.enter_ready(IID):
        print("NOT ON READY: refusing to press anything on an unknown screen")
        return 2
    rows = [shot(STEPS[0][0])]
    for tag, key in STEPS[1:]:
        if key:
            n.key(IID, key, hold=0.12)
            time.sleep(1.2)
        rows.append(shot(tag))
    (OUT / "steps.json").write_text(json.dumps(rows, indent=1))
    print(f"frames in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
