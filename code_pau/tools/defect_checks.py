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

  ident  Is the address the identity functions return actually the fighter? Three calls to
         `resolve_pair()` (Pau's own `find_players_by_input`), the `rig_gate.plausible` census, and
         `round_live`'s own press test, printed side by side with each address's id/type/x/y and the
         floor band. Written because the first two runs of this file produced walk keys that moved the
         record 895 px LEFT and y values of 50-124 px, which no fighter on a floor does: if the
         identity is unstable, the stale-address fix has nothing stable to re-resolve to, and that is
         worth knowing before writing more code.

  ~/nf-p/venv/bin/python3 tools/defect_checks.py            # all phases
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


def settle(pid, addr, timeout=3.5, max_step=1.0):
    """Wait for the record to read a sane, MOTIONLESS x; return (x, y) or None.

    Added after the first run of this check (18:5xZ) reported `hold_spy_keydown_1s` as 1007 px of
    movement because its baseline read was `(1.0, -1.0)` - a freed record that `sane()` used to
    accept. A baseline that is still moving, or not a fighter, makes every dx in the table wrong, so
    this refuses to return one and the caller says so instead of inventing a number.
    """
    last = None
    t0 = time.time()
    while time.time() - t0 < timeout:
        f = p1i.fields(pid, addr)
        if f is not None:
            if last is not None and abs(f["x"] - last) <= max_step:
                return (round(f["x"], 1), round(f["y"], 1))
            last = f["x"]
        time.sleep(0.15)
    return None


def measure(pid, addr, send, label, sleep_s=1.0, settle_s=0.6):
    """dx of the tracked record under one way of sending the key, from a settled baseline."""
    a = xy(pid, addr)
    send()
    time.sleep(sleep_s + settle_s)
    b = settle(pid, addr)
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
        base = settle(pid, actor)              # and refuse a baseline that is still moving
        if base is None:
            print(f"KEYPATH {label}: NO SETTLED BASELINE - not measured", flush=True)
            out[label] = None
            continue
        print(f"KEYPATH {label}: baseline {base} {json.dumps(xy(pid, actor))}", flush=True)
        out[label] = measure(pid, actor, send, label)
    moving = [k for k, v in out.items() if v is not None and v >= 20.0]
    dead = [k for k, v in out.items() if v is None or v < 20.0]
    print(f"KEYPATH VERDICT moving={moving} dead={dead}", flush=True)
    return out


def check_actor(pid, seconds=25.0):
    """Plant the fault live: steer by an address that is not the fighter and require recovery."""
    from tools.rig_gate import plausible
    pair = pw.resolve_pair()
    if not pair:
        print("ACTOR VERDICT NOT_RECOVERED: no pair from the census press test", flush=True)
        return None
    census = {c["addr"] for c in plausible(pid)}
    good = pair["P1"]
    stale = good + 0x400000                # the planted fault: plausible memory, not the fighter
    f = p1i.fields(pid, stale)
    print(f"ACTOR planted stale={stale:#x} reads={None if not f else (round(f['x'],1), round(f['y'],1))} "
          f"good={good:#x} in_census={good in census}", flush=True)
    res = pw.goal_recipe(pid, stale, seconds, {}, jump_after=2.0, verified=False)
    print(f"ACTOR CHECK {json.dumps(res)}", flush=True)
    used = [int(a, 16) for a in res.get("actor_addresses", [])]
    landed = [a for a in used[1:] if a in census]
    # The recovered address must be a census record, not merely a read that moved: the first two
    # runs of this check said RECOVERED against a heap address whose floats wander, which is a false
    # positive of the check itself, not of the fix.
    moved = (res.get("x_start") is not None and res.get("x_max") is not None
             and res["x_max"] - res["x_start"] > 5.0)
    ok = res.get("re_resolved", 0) >= 1 and bool(landed) and moved and not res.get("aborted")
    print(f"ACTOR VERDICT {'RECOVERED' if ok else 'NOT_RECOVERED'}: re_resolved="
          f"{res.get('re_resolved')} landed_in_census={[hex(a) for a in landed]} moved={moved} "
          f"aborted={res.get('aborted')}", flush=True)
    return res


def check_ident(pid):
    """Is the address the identity functions return the same address, and is it a fighter?"""
    from tools.rig_gate import plausible

    def line(tag, addr):
        f = p1i.fields(pid, addr) if addr else None
        floor = "floor-band" if (f and 170.0 <= f["y"] <= 260.0) else "NOT-floor-band"
        print(f"IDENT {tag}: {addr if addr is None else hex(addr)} "
              f"{None if f is None else (f['id'], f['type'], round(f['x'], 1), round(f['y'], 1))} "
              f"{floor}", flush=True)
        return f

    census = {c["addr"] for c in plausible(pid)}
    print(f"IDENT census floor-band records: {[hex(a) for a in sorted(census)]}", flush=True)
    seen = []
    for k in range(3):
        pair = pw.resolve_pair(verbose=False)
        if pair:
            line(f"call{k} P1", pair["P1"])
            line(f"call{k} P2", pair["P2"])
            seen.append((pair["P1"], pair["P2"]))
            print(f"IDENT call{k} in census: P1={pair['P1'] in census} P2={pair['P2'] in census}",
                  flush=True)
        else:
            print(f"IDENT call{k}: no pair", flush=True)
    gate = pw.round_live(0, verbose=True)
    print(f"IDENT round_live live={gate['live']} why={gate['why']}", flush=True)
    p1s = [p for p, _ in seen]
    stable = len(p1s) >= 2 and len(set(p1s)) == 1
    print(f"IDENT VERDICT stable_p1={stable} p1s={[hex(p) for p in p1s]}", flush=True)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["keys", "actor", "ident"], default=None)
    ap.add_argument("--seconds", type=float, default=25.0)
    ap.add_argument("--enter", action="store_true",
                    help="if no round is live, enter one first through Pau's route (relaunch -> "
                         "settle_ready -> enter_match_v2), as the earlier short checks did")
    a = ap.parse_args()
    gate = pw.round_live(0, verbose=False)
    if not gate["live"] and a.enter:
        from tools import entry_health as eh
        print(f"no live round ({gate['why']}): entering through Pau's route", flush=True)
        eh.relaunch(0)
        eh.settle_ready(0)
        print("enter_match_v2:", s.enter_match_v2(0, verbose=True), flush=True)
        gate = pw.round_live(0, verbose=False)
    if not gate["live"]:
        print(f"ROUND NOT LIVE ({gate['why']}): no check run, nothing opened", flush=True)
        return 5
    pid = s.pid_of(0)
    if a.only == "ident":
        check_ident(pid)
        return 0
    actor = (pw.resolve_pair(verbose=False) or {}).get("P1")
    if actor is None:
        print("no drivable actor: no check run", flush=True)
        return 4
    print(f"CHECK pid={pid} actor={actor:#x}", flush=True)
    if a.only in (None, "keys"):
        check_keys(pid, actor)
    if a.only in (None, "actor"):
        check_actor(pid, a.seconds)
    if a.only is None:
        check_ident(pid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
