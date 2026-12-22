#!/usr/bin/env python3
"""Step-4 proof: one real match end in play with keys that already work.

Handoff `ROUND_STATE_MACHINE.md` section 4 step 4. P2 holds `Left` (walks toward its
goal, sword out), P1 taps `w` once (variant 2) then holds `d` (yellow runs onto the
sword); the kill gives orange the lead, orange keeps walking left and crosses the
screen edge, and the room index steps 29,28,27,26,20. Castle rooms: 26 LeftEnd,
27 LeftB, 28 LeftA, 29 Center, 30 RightA, 31 RightB, 32 RightEnd, 20 rMatchStats.

Critic 2026-11-28T23:31Z: entry is an **entry-state** problem, not a fighter read.
On stage select, release movement keys and tap `Return` once, then require BOTH the
game's own room index in `ARENA_ROOMS` (26..33) AND a bound pair from `sm.bind`
(`fv` False is fine: the fighters are grounded). No hold is run on
`entry:false`/`bound:false`. One bounded relaunch retry, no third.

Control: P2 holds `Right` (away from its goal) so no advance can happen; room stays 29.

Raw series saved (every sample: t, room, p1x, p1y, p2x, p2y), not event counts.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/room_sequence_proof.py --mode variant2 --session
  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/room_sequence_proof.py --mode control
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

CODE = os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau")
sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                     # noqa: E402
import nidstate as ns                    # noqa: E402
from nidstate import room_index          # noqa: E402
from tools import entry_health as eh     # noqa: E402
from tools import smoke20 as sm          # noqa: E402
from tools.outcome_events import ARENA_ROOMS  # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))
MODES = {"advance": ("d", "Left", None), "variant2": ("d", "Left", "w"),
         "control": ("d", "Right", None)}


def keys_up(iid=IID):
    for k in ("d", "a", "Left", "Right", "w", "s", "f", "g"):
        try:
            n.keyup(iid, k)
        except Exception:
            pass


def poll_bound(iid, wait_s):
    """A bound pair in a live arena, or None. Room checked before sm.bind so we do
    not press Left/Right on rLevelSelect (they are select_next/select_prev there)."""
    t0 = time.time()
    while time.time() - t0 < wait_s:
        if room_index(iid) in ARENA_ROOMS:
            pid = sm.bind(iid)
            if pid:
                return pid
        time.sleep(1.0)
    return None


def enter_bound(iid=IID, relaunch=True, verbose=True):
    """relaunch -> settle_ready -> enter_match_v2 -> stage-select step -> bound pair.

    Returns (pid, how, trace). pid is None if no pair bound after the bounded retry.
    """
    trace = []
    for attempt in (0, 1):                       # one relaunch + one bounded retry
        if relaunch or attempt:
            eh.relaunch(iid)
        eh.settle_ready(iid)
        entered = bool(ns.enter_match_v2(iid, verbose=verbose))
        keys_up(iid)
        room0 = room_index(iid)
        pid, how = poll_bound(iid, 6), None          # already live?
        if pid:
            how = "already"
        for tap in ("Return#1", "Return#2"):
            if pid:
                break
            n.key(iid, "Return", hold=0.12)
            pid = poll_bound(iid, 10)
            if pid:
                how = tap
        if not pid:
            pid = poll_bound(iid, 10)
            if pid:
                how = "auto"
        trace.append({"attempt": attempt, "entered": entered, "room_before": room0,
                      "room_after": room_index(iid), "how": how, "bound": pid is not None})
        if pid:
            return pid, how, trace
        if verbose:
            print(f"  attempt {attempt}: no bound pair {trace[-1]}", flush=True)
    return None, None, trace


def sample(pid, t0):
    st = n.state(pid) if pid else None
    if st is None:
        return {"t": round(time.time() - t0, 2), "room": room_index(IID),
                "p1x": None, "p1y": None, "p2x": None, "p2y": None}
    room = st.score_orange if st.flags & n.FLAG_SCORE else room_index(IID)
    return {"t": round(time.time() - t0, 2), "room": room,
            "p1x": round(st.p1_x, 1), "p1y": round(st.p1_y, 1),
            "p2x": round(st.p2_x, 1), "p2y": round(st.p2_y, 1)}


def run_hold(pid, p1_key, p2_key, p1_tap, seconds, stamp, shots, shot_every):
    rec = {"p1_key": p1_key, "p2_key": p2_key, "p1_tap": p1_tap, "series": [],
           "stops": []}
    t0 = time.time()
    if p1_tap:
        n.key(IID, p1_tap, hold=0.12)
    n.keydown(IID, p1_key)
    n.keydown(IID, p2_key)
    print(f"{rec['p1_key']}+tap={p1_tap} p2={p2_key} holding <= {seconds:.0f}s", flush=True)
    last_shot = -1e9
    try:
        while time.time() - t0 < seconds:
            s = sample(pid, t0)
            rec["series"].append(s)
            if shots and time.time() - t0 - last_shot >= shot_every:
                last_shot = time.time() - t0
                try:
                    n.grab(IID, os.path.join(shots, f"{stamp}_t{int(last_shot):03d}.png"))
                except Exception:
                    pass
            if s["room"] is not None and (not rec["stops"] or rec["stops"][-1]["to"] != s["room"]):
                prev = rec["stops"][-1]["to"] if rec["stops"] else None
                rec["stops"].append({"t": s["t"], "from": prev, "to": s["room"],
                                     "p2x": s["p2x"], "p1x": s["p1x"]})
                print(f"  t={s['t']:6.1f} room {prev}->{s['room']} "
                      f"(p1x={s['p1x']} p2x={s['p2x']})", flush=True)
            if s["room"] == 20:
                break
            time.sleep(0.02)
    finally:
        keys_up(IID)
    rec["seconds"] = round(time.time() - t0, 1)
    rooms = [s["room"] for s in rec["series"] if s["room"] is not None]
    rec["distinct_rooms"] = sorted(set(rooms))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=tuple(MODES), required=True)
    ap.add_argument("--session", action="store_true",
                    help="run variant2 then the control on one relaunch")
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--no-relaunch", action="store_true")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--shot-every", type=float, default=20.0)
    args = ap.parse_args()

    RUN.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    phases = [("variant2", "Left", "w"), ("control", "Right", None)] \
        if args.session else [(args.mode, MODES[args.mode][1], MODES[args.mode][2])]

    pid, how, trace = enter_bound(relaunch=not args.no_relaunch)
    out = {"stamp": stamp, "entry_trace": trace, "phases": []}
    if not pid:
        out["blocker"] = "no bound pair after bounded relaunch retry"
        path = RUN / f"room_sequence_{args.mode}_{stamp}.json"
        path.write_text(json.dumps(out, indent=1))
        print("BLOCKER " + json.dumps(trace), "->", path, flush=True)
        raise SystemExit(2)

    for i, (mode, p2_key, p1_tap) in enumerate(phases):
        if i:
            pid, how, more = enter_bound(relaunch=False)
            out["entry_trace"].extend(more)
            if not pid:
                out["blocker"] = f"no bound pair for {mode}"
                break
        p1_key = "d"
        print(f"{mode}: bound pid={pid} how={how} room={room_index(IID)}", flush=True)
        rec = run_hold(pid, p1_key, p2_key, p1_tap, args.seconds, f"{mode}_{stamp}",
                       args.shots, args.shot_every)
        rec["mode"] = mode
        rec["bound_pid"] = pid
        rec["how"] = how
        out["phases"].append(rec)
        p = RUN / f"room_sequence_{mode}_{stamp}.json"
        p.write_text(json.dumps(rec, indent=1))
        print(f"{mode}: {rec['seconds']}s rooms={rec['distinct_rooms']} "
              f"steps={[(x['from'], x['to']) for x in rec['stops']]} -> {p}", flush=True)

    path = RUN / f"room_sequence_session_{stamp}.json"
    path.write_text(json.dumps(out, indent=1))
    print("SESSION ->", path, flush=True)


if __name__ == "__main__":
    main()