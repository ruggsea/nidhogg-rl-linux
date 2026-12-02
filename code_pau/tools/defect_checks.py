#!/usr/bin/env python3
"""Short live checks for the two measured defects. **Not an attempt: writes no row.**

The freeze (supervisor 17:1xZ, clarified 18:xxZ) allows short checks of a fix but no counted attempt, so
this script calls the recipe functions directly and never touches `results/runs/r2_produced_win/runs.jsonl`.
It assumes a round is already live and drivable (`pw.round_live(0)`) and does not relaunch anything.

Two phases:

  keys   Which way of sending a walk key actually moves the fighter, in the same round, one method after
         another, resetting left between them. The claim under test is the one L124 says is *not*
         established: that a held key does not reach the game. Methods are the old hold (`spy_keydown`
         1.0 s), Pau's own path with one long press (`n.key` hold 1.0 s), Pau's own path as `goal_recipe`
         now sends it (`n.key` hold 0.12 s, three times), and the XTEST pair (`spy_key` 300 ms, three times).

  actor  The fix for the stale actor address, with the fault planted in the live game rather than in a
         unit test: `goal_recipe` is started on an address that is NOT the fighter, and it must notice the
         reading is dead/stuck, call `resolve_pair()` (Pau's own `find_players_by_input`) and carry on
         against the record that answers. Verdict RECOVERED only if the re-resolved run then moves.

  ~/nf-p/venv/bin/python3 tools/defect_checks.py            # both phases
  ~/nf-p/venv/bin/python3 tools/defect_checks.py --only keys
"""
from __future__ import annotations

import argparse
import json
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                        # noqa: E402
import nidstate as s                        # noqa: E402
from tools import p1_impact_probe as p1i    # noqa: E402
from tools import produced_win_probe as pw  # noqa: E402


def xy(pid, addr):
    f = p1i.fields(pid, addr)
    return None if f is None else (round(f["x"], 1), round(f["y"], 1))


def measure(pid, addr, send, label, sleep_s=1.0, settle_s=0.6):
    """dx of the tracked record under one way of sending the key."""
    a = xy(pid, addr)
    send()
    time.sleep(sleep_s + settle_s)
    b = xy(pid, addr)
    dx = None if not (a and b) else round(b[0] - a[0], 1)
    print(f"KEYPATH {label}: x {a} -> {b} dx={dx}", flush=True)
    return dx


def check_keys(pid, actor):
    """The four key-sending paths, same actor, same round, one after another."""
    def hold_spy():
        n.spy_keydown(pid, "d")
        time.sleep(1.0)
        n.spy_keyup(pid, "d")

    def hold_xdotool():
        n.key(0, "d", hold=1.0)

    def press012_three():
        for _ in range(3):
            n.key(0, "d", hold=0.12)
            time.sleep(0.2)

    def spy300_three():
        for _ in range(3):
            n.spy_key(pid, "d", ms=300)
            time.sleep(0.2)

    out = {}
    for label, send in (("hold_spy_keydown_1s", hold_spy),
                        ("hold_xdotool_1s", hold_xdotool),
                        ("n.key_hold0.12_x3", press012_three),
                        ("spy_key_300ms_x3", spy300_three)):
        n.key(0, "a", hold=0.6)                # reset left so the wall is not what we measure
        time.sleep(0.4)
        out[label] = measure(pid, actor, send, label)
    moving = [k for k, v in out.items() if v is not None and v >= 20.0]
    dead = [k for k, v in out.items() if v is None or v < 20.0]
    print(f"KEYPATH VERDICT moving={moving} dead={dead}", flush=True)
    return out


def check_actor(pid, seconds=25.0):
    """Plant the fault live: steer by an address that is not the fighter and require recovery."""
    pair = pw.resolve_pair()
    if not pair:
        print("ACTOR VERDICT NOT_RECOVERED: Pau's own find_players_by_input found no pair "
              "(so the re-resolution has nothing to fall back to)", flush=True)
        return None
    good = pair["P1"]
    stale = good + 0x400000                # the planted fault: plausible memory, not the fighter
    f = p1i.fields(pid, stale)
    print(f"ACTOR planted stale={stale:#x} reads={None if not f else (round(f['x'],1), round(f['y'],1))} "
          f"good={good:#x}", flush=True)
    res = pw.goal_recipe(pid, stale, seconds, {}, jump_after=2.0, verified=False)
    print(f"ACTOR CHECK {json.dumps(res)}", flush=True)
    moved = (res.get("x_start") is not None and res.get("x_max") is not None
             and res["x_max"] - res["x_start"] > 5.0)
    ok = res.get("re_resolved", 0) >= 1 and moved and not res.get("aborted")
    print(f"ACTOR VERDICT {'RECOVERED' if ok else 'NOT_RECOVERED'}: re_resolved="
          f"{res.get('re_resolved')} moved={moved} aborted={res.get('aborted')}", flush=True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["keys", "actor"], default=None)
    ap.add_argument("--seconds", type=float, default=25.0)
    a = ap.parse_args()
    gate = pw.round_live(0, verbose=False)
    if not gate["live"]:
        print(f"ROUND NOT LIVE ({gate['why']}): no check run, nothing opened", flush=True)
        return 5
    pid = s.pid_of(0)
    actor = (pw.resolve_pair(verbose=False) or {}).get("P1")
    if actor is None:
        print("no drivable actor: no check run", flush=True)
        return 4
    print(f"CHECK pid={pid} actor={actor:#x}", flush=True)
    if a.only in (None, "keys"):
        check_keys(pid, actor)
    if a.only in (None, "actor"):
        check_actor(pid, a.seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
