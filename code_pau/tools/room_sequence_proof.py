#!/usr/bin/env python3
"""Step-4 proof: one real match end in play with keys that already work.

Handoff `ROUND_STATE_MACHINE.md` section 4 step 4. No P2 attack key is needed: P2 holds
`Left` (walks toward its goal, sword out), P1 holds `d` (yellow runs onto the sword); the
kill gives orange the lead, orange keeps walking left and crosses the screen edge, and the
room index steps 29,28,27,26,20. Castle rooms: 26 LeftEnd, 27 LeftB, 28 LeftA, 29 Center,
30 RightA, 31 RightB, 32 RightEnd, 20 rMatchStats.

The control holds P2 `Right` (away from its goal) so no advance can happen; the room index
must stay 29. The raw series is saved (every sample: t, room, p1x, p1y, p2x, p2y), not
event counts.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/room_sequence_proof.py --mode advance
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
from nidstate import room_index          # noqa: E402
from tools import entry_health as eh     # noqa: E402
from tools import smoke20 as sm          # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))


def sample(pid, t0):
    st = n.state(pid) if pid else None
    if st is None:
        return {"t": round(time.time() - t0, 2), "room": room_index(IID),
                "p1x": None, "p1y": None, "p2x": None, "p2y": None}
    room = st.score_orange if st.flags & n.FLAG_SCORE else room_index(IID)
    return {"t": round(time.time() - t0, 2), "room": room,
            "p1x": round(st.p1_x, 1), "p1y": round(st.p1_y, 1),
            "p2x": round(st.p2_x, 1), "p2y": round(st.p2_y, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("advance", "control"), required=True)
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--p1-key", default="d")
    ap.add_argument("--p2-key", default=None, help="default: Left (advance) / Right (control)")
    ap.add_argument("--p1-tap", default=None, help="variant 2: tap this key once before holding d")
    ap.add_argument("--shots", default=None, help="dir for periodic screenshots (ground truth)")
    ap.add_argument("--shot-every", type=float, default=20.0)
    ap.add_argument("--relaunch", action="store_true",
                    help="fresh process first (the game can be left in a stuck no-fighter state)")
    args = ap.parse_args()
    p2_key = args.p2_key or ("Left" if args.mode == "advance" else "Right")

    RUN.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = RUN / f"room_sequence_{args.mode}_{stamp}.json"

    if args.relaunch:
        eh.relaunch(IID)
    entry = bool(eh.ensure_entry(IID))
    pid = None
    if entry:
        for _ in range(4):                      # records are recycled; retry with a nudge
            pid = sm.bind(IID)
            if pid:
                break
            n.key(IID, "a", hold=0.8)
            n.key(IID, "d", hold=0.8)
    rec = {"mode": args.mode, "stamp": stamp, "p1_key": args.p1_key, "p2_key": p2_key,
           "entry": entry, "bound": pid is not None, "series": [], "stops": [],
           "missing": []}
    if not entry:
        rec["missing"].append("ensure_entry returned False")
    if not pid:
        # Positions are only diagnostic; the room index is the proof. Record that
        # they are missing rather than failing, so the room series is still saved.
        rec["missing"].append("fighters not bound: no p1x/p2x in this series")
        print("WARN " + json.dumps(rec["missing"]), flush=True)

    t0 = time.time()
    if args.p1_tap:
        n.key(IID, args.p1_tap, hold=0.12)
    n.keydown(IID, args.p1_key)
    n.keydown(IID, p2_key)
    print(f"{args.mode}: holding P1={args.p1_key} P2={p2_key} for <= {args.seconds:.0f}s",
          flush=True)
    last_shot = -1e9
    try:
        while time.time() - t0 < args.seconds:
            s = sample(pid, t0)
            rec["series"].append(s)
            if args.shots and time.time() - t0 - last_shot >= args.shot_every:
                last_shot = time.time() - t0
                p = os.path.join(args.shots, f"{args.mode}_{stamp}_t{int(last_shot):03d}.png")
                try:
                    n.grab(IID, p)
                except Exception:
                    pass
            if s["room"] is not None and (not rec["stops"] or rec["stops"][-1]["to"] != s["room"]):
                prev = rec["stops"][-1]["to"] if rec["stops"] else None
                if prev != s["room"]:
                    rec["stops"].append({"t": s["t"], "from": prev, "to": s["room"],
                                         "p2x": s["p2x"], "p1x": s["p1x"]})
                    print(f"  t={s['t']:6.1f} room {prev}->{s['room']} "
                          f"(p1x={s['p1x']} p2x={s['p2x']})", flush=True)
            if s["room"] == 20:                     # rMatchStats: the match ended
                break
            time.sleep(0.02)
    finally:
        n.keyup(IID, args.p1_key)
        n.keyup(IID, p2_key)
    rec["seconds"] = round(time.time() - t0, 1)
    rooms = [s["room"] for s in rec["series"] if s["room"] is not None]
    rec["distinct_rooms"] = sorted(set(rooms))
    rec["first_seen"] = {str(r): next(s["t"] for s in rec["series"] if s["room"] == r)
                         for r in set(rooms)}
    out.write_text(json.dumps(rec, indent=1))
    print(f"{args.mode}: {rec['seconds']}s rooms={rec['distinct_rooms']} "
          f"steps={[(x['from'], x['to']) for x in rec['stops']]} -> {out}", flush=True)


if __name__ == "__main__":
    main()