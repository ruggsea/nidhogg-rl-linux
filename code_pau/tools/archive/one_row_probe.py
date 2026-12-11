"""One episode row from the live game: the identity rule, measured, then samples and a row.

WHY THIS EXISTS (supervisor 2026-12-03T12:2xZ, fourth identical failure of the campaign's entry):
the restarts at 08:23, 08:41, 10:39 and 11:55 all end at the same place -
`ensure_entry: stuck verdict unknown (first look (0, (0.0, 0.0))); not on READY; relaunch and retry` -
so the campaign never reaches a live round and writes no row. The machinery in this file is the part
that does work and has been measured: `enter_live.census`, the press test, and Pau's pushed state file.

THE RULE (a rule about the data, not about names). In a live arena the census holds two fighter records
with different type words (155 and 244), ids in 90000..200000, x in 0..1943. Our fighter is the record
that answers OUR key press:

    two census samples ~0.7 s apart, with `d` held 0.3 s between them;
    ours   = the record whose x moved >= 6 px AND >= 10 px/s between the two samples;
    theirs = the other record;
    if neither moves on `d`, the same test with the arrow keys (`Right`), remembering that this launch's
    slot is the arrows.

Two samples, one press. A parked sprite that drifts a few px/s (measured: `(102750, 155, 1337, 160)`
drifting 1335 -> 1340 -> 1345, ~5 px/s) fails the 10 px/s bar, and a fighter that steps 15-29 px in the
same window passes it. Rate over time, not height: measured 2026-12-03T04:1xZ is exactly the case where
height would have chosen wrong.

usage:  python3 tools/one_row_probe.py [--seconds 30] [--out results/probe_rows.jsonl] [--iid 0]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidlinux as n                                    # noqa: E402
from tools import fast_state as fs                      # noqa: E402
import train_win as TW                                  # noqa: E402
from tools.enter_live import census                     # noqa: E402

MOVE_MIN_PX = 6.0
MOVE_MIN_RATE = 10.0


def x_of(recs, rid):
    for r in recs:
        if r["id"] == rid:
            return r["x"]
    return None


def rule(pid, key, hold_ms=300, gap_s=0.7):
    """The press test. Returns (me, them, evidence) or (None, None, evidence)."""
    a = census(pid)
    n.spy_key(pid, key, ms=hold_ms)
    time.sleep(gap_s)
    b = census(pid)
    t0 = time.time()
    moved = []
    for r in b:
        x0 = x_of(a, r["id"])
        if x0 is None:
            continue
        dx = r["x"] - x0
        rate = abs(dx) / gap_s
        if abs(dx) >= MOVE_MIN_PX and rate >= MOVE_MIN_RATE:
            moved.append((abs(dx), r))
    ev = {"key": key, "press_ms": hold_ms, "gap_s": gap_s,
          "before": [(r["id"], r["type"], round(r["x"], 1), round(r["y"], 1)) for r in a],
          "after": [(r["id"], r["type"], round(r["x"], 1), round(r["y"], 1)) for r in b],
          "movers": [(r["id"], r["type"], round(x_of(b, r["id"]) - x_of(a, r["id"]), 1))
                     for _d, r in moved],
          "rule": f"x moved >= {MOVE_MIN_PX} px and >= {MOVE_MIN_RATE} px/s over {gap_s} s"}
    if not moved:
        return None, None, ev
    moved.sort(key=lambda t: -t[0])
    me = moved[0][1]
    others = [r for r in b if r["id"] != me["id"] and r["type"] != me["type"]]
    if not others:
        return None, None, {**ev, "why": "mover has no cross-type partner"}
    them = min(others, key=lambda r: abs(r["x"] - me["x"]))
    return me, them, ev


from tools.fast_state import ident_by_jump   # noqa: E402  (the rule lives with the push file)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--out", default="results/probe_rows.jsonl")
    ap.add_argument("--iid", type=int, default=0)
    ap.add_argument("--tag", default="probe0")
    ap.add_argument("--no-jump", action="store_true", help="skip the jump rule (x-rate only)")
    ap.add_argument("--menu-walk", type=int, default=0,
                    help="first press Return up to N times, printing the room and the census count "
                         "after each press: this is how a live match is reached from a fresh launch, "
                         "and it says which screen the game is on when nothing can be driven")
    a = ap.parse_args()

    pid = n._game_pid(a.iid)
    if not pid:
        print("no game pid on this instance: nothing to probe (the campaign owns the slot)")
        return 2
    try:
        ok = n.ping(pid)
    except Exception as e:
        ok = f"ping failed: {e}"
    print(f"game pid {pid}, spy {ok}")

    if a.menu_walk:
        print("MENU WALK: pressing Return and watching room + census "
              "(a fresh launch holds 0 records until a match exists)")
        for k in range(a.menu_walk):
            print(f"  step {k}: room={TW.read_room_now(a.iid)} records={len(census(pid))}", flush=True)
            if not TW.read_room_now(a.iid) in (None,) and len(census(pid)) >= 2:
                break
            n.spy_key(pid, "Return", ms=250)
            time.sleep(2.5)
        print(f"  after: room={TW.read_room_now(a.iid)} records={len(census(pid))}", flush=True)

    me = them = None
    if not a.no_jump:
        me, them, evj = ident_by_jump(a.iid, pid, log=print)
        print("JUMP RULE: " + json.dumps(evj))
        if me is None:
            print("  the jump rule found no record with a y move >= 10 px: falling back to the x rule")
    for key in ("d", "Right") if me is None else ():
        me, them, ev = rule(pid, key)
        print(json.dumps(ev, indent=None))
        if me is not None:
            break
        print(f"  {key}: no record passed the rate test")
    if me is None:
        print("IDENTITY NOT RESOLVED in this state: neither `d` nor `Right` moved a record by "
              f">= {MOVE_MIN_PX} px at >= {MOVE_MIN_RATE} px/s. No row is written.")
        return 1
    print(f"RULE NAMES US: id {me['id']} type {me['type']} at x={me['x']:.1f} y={me['y']:.1f}; "
          f"opponent id {them['id']} type {them['type']} at x={them['x']:.1f} y={them['y']:.1f} "
          f"(key {ev['key']})")

    if not fs.arm(a.iid, me["id"], them["id"]):
        print("the pushed state file did not start publishing: no samples, no row")
        return 1

    t0 = time.time()
    samples = []
    while time.time() - t0 < a.seconds:
        d = fs.read(a.iid)
        if d is not None:
            samples.append({"t": round(time.time() - t0, 3), "me_x": d["me_x"], "me_y": d["me_y"],
                            "them_x": d["them_x"], "them_y": d["them_y"], "room": d["room"]})
        time.sleep(0.002)
    dur = time.time() - t0
    if not samples:
        print("no samples: no row")
        return 1

    room = samples[-1]["room"]
    me_lo = min(s["me_x"] for s in samples)
    me_hi = max(s["me_x"] for s in samples)
    them_lo = min(s["them_x"] for s in samples)
    them_hi = max(s["them_x"] for s in samples)
    # THE REWARD, named: net advance of our fighter along x over the window, in px, with the sign kept
    # as measured (me_x growing = our fighter moving right). It is a shaping term, so it is not a round
    # outcome and the row says so; every number in it comes from the samples above.
    reward = round(samples[-1]["me_x"] - samples[0]["me_x"], 3)
    row = {"tag": a.tag, "kind": "probe-row", "no_match": False,
           "samples": len(samples), "seconds": round(dur, 2),
           "samples_per_s": round(len(samples) / dur, 1),
           "reward": reward, "reward_source": "probe:net_me_x_px_over_window",
           "fitness": reward, "fitness_source": "probe:net_me_x_px_over_window",
           "rounds_won": 0, "rounds_lost": 0,
           "me_span_range": [round(me_lo, 2), round(me_hi, 2)],
           "them_span_range": [round(them_lo, 2), round(them_hi, 2)],
           "opp_span": round(them_hi - them_lo, 2),
           "room": room,
           "identity": {"me_id": me["id"], "me_type": me["type"], "them_id": them["id"],
                        "them_type": them["type"], "key": ev["key"],
                        "evidence": ev["movers"], "rule": ev["rule"]},
           "validity": ("valid:identity-by-press" if len(samples) >= 20
                        else f"invalid:few-samples({len(samples)})"),
           "t_start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
           "game_pid": pid}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    print(json.dumps(row))
    print(f"row written -> {out} ({len(samples)} samples in {dur:.1f} s, "
          f"{len(samples) / dur:.1f} samples/s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
