#!/usr/bin/env python3
"""R2: can this rig produce ONE stage advance out of arena 29, read as an event?

Implements `docs/PREREG-OPTION2-PRODUCED-WIN.md` and nothing else: the room index is the only
signal (`code_pau/tools/outcome_events.py:37` round_boundary semantics), sampled at 20 ms by
`round_tally_probe.Rooms`, so an advance is timestamped rather than guessed between frames.

  --mode idle  no keys at all (the control: zero advances must be seen)
  --mode play  the documented recipe, held for the whole window
  --mode chase P1 closes on P2 using the spy's p1_x/p2_x and swings in range
  --mode mirror the wrong-direction recipe (P2 keys only), for the direction control

Reports: sample count and rate, every transition with from->to and its timestamp, whether keys
were held at that moment, the pid before/after, and a final frame. Never launches the game; it
requires a live instance and says so.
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

import nidlinux as n                       # noqa: E402
import nidstate as s                       # noqa: E402
import nidmem_room as mr                   # noqa: E402
from tools.round_tally_probe import Rooms, transitions, read_room   # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
OUT = Path(os.environ.get("NID_R2_OUT", "/home/ruggsea/nf-p/pau86/results/runs/r2_produced_win"))
ARENA = range(26, 78)
YELLOW_PATH = {(29, 30), (30, 31), (31, 32), (32, 20)}
ORANGE_PATH = {(29, 28), (28, 27), (27, 26), (26, 20)}


def play_recipe(pid: int, seconds: float, held: dict) -> None:
    """P1 plays: walk toward the far side, attack on the way, jump over the fence on contact.
    The exact keys are the ones PROVEN.md gives for P1 (a/d, w/s, f attack, g jump)."""
    t0 = time.time()
    step = 0
    while time.time() - t0 < seconds:
        held["keys"] = "d"
        n.spy_keydown(pid, "d")
        time.sleep(1.0)
        held["keys"] = "f"
        n.spy_key(pid, "f", ms=80)
        time.sleep(0.25)
        step += 1
        if step % 3 == 0:                     # every third cycle: jump + a swing the other way
            held["keys"] = "g"
            n.spy_key(pid, "g", ms=80)
            time.sleep(0.3)
            held["keys"] = "a"
            n.spy_key(pid, "a", ms=400)
            time.sleep(0.2)
        n.spy_keyup(pid, "d")
        held["keys"] = ""
        time.sleep(0.2)


def chase_recipe(pid: int, seconds: float, held: dict) -> None:
    """P1 closes on P2 and swings: the only recipe that can give P1 the lead a kill gives.

    Positions come from the spy state file (`p1_x`, `p2_x`), never from pixels: the colour masks
    are what the recolour broke (L107) and are not needed here.
    """
    t0 = time.time()
    down = None
    while time.time() - t0 < seconds:
        st = n.state(pid)
        if st is None:
            time.sleep(0.1)
            continue
        dx = st.p2_x - st.p1_x
        want = "d" if dx > 0 else "a"
        if down != want:                       # hold the walk key only while it points the right way
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, want)
            down = want
        held["keys"] = want
        if abs(dx) < 40:                       # in sword range: swing, twice
            n.spy_keyup(pid, want)
            down = None
            held["keys"] = "f"
            n.spy_key(pid, "f", ms=90)
            time.sleep(0.35)
            n.spy_key(pid, "f", ms=90)
        time.sleep(0.15)
    if down:
        n.spy_keyup(pid, down)


def mirror_recipe(pid: int, seconds: float, held: dict) -> None:
    """P2 walks left (the orange direction) for the whole window: wrong-direction control."""
    held["keys"] = "Left"
    n.spy_keydown(pid, "Left")
    time.sleep(seconds)
    n.spy_keyup(pid, "Left")
    held["keys"] = ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["idle", "play", "chase", "mirror"], required=True)
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    pid = s.pid_of(IID)
    if not pid:
        print("NO LIVE INSTANCE: refusing to launch anything (briefs/README.md)")
        return 3
    OUT.mkdir(parents=True, exist_ok=True)
    tag = a.tag or f"{a.mode}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    base = mr.exe_base(pid)
    if not (read_room(pid, base) in ARENA):
        ok = s.enter_match_v2(IID, verbose=True)
        print("enter_match_v2", ok, "room", read_room(pid, base))
        time.sleep(2.0)
    pid = s.pid_of(IID)
    base = mr.exe_base(pid)
    room0 = read_room(pid, base)

    held = {"keys": ""}
    sampler = Rooms(pid, base)                # clause 1: running BEFORE the first key press
    sampler.start()
    t0 = time.time()
    if a.mode == "play":
        play_recipe(pid, a.seconds, held)
    elif a.mode == "chase":
        chase_recipe(pid, a.seconds, held)
    elif a.mode == "mirror":
        mirror_recipe(pid, a.seconds, held)
    else:
        time.sleep(a.seconds)
    tr = transitions(sampler.stop())
    wall = time.time() - t0
    n.grab(IID, str(OUT / f"{tag}_end.png"))
    row = {
        "tag": tag, "mode": a.mode, "pid": pid, "pid_end": s.pid_of(IID),
        "room_start": room0, "room_end": read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID))),
        "wall_s": round(wall, 1), "n_samples": len(sampler.samples),
        "rate_hz": round(len(sampler.samples) / wall, 1) if wall else None,
        "transitions": [{"t": round(t - t0, 3), "from": f, "to": to,
                         "kind": ("yellow_step" if (f, to) in YELLOW_PATH else
                                  "orange_step" if (f, to) in ORANGE_PATH else "other")}
                        for t, f, to in tr],
        "keys_held": held["keys"], "frame": str(OUT / f"{tag}_end.png"),
    }
    with (OUT / "runs.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
