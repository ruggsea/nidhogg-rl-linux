#!/usr/bin/env python3
"""One short episode run through `enter_match_v2` with the instance-id death outcome.

Critic 2026-11-29T06:09Z: wire the id-change event (counted through the 0 read, L55)
into the outcome path as the death source, and run ~5 episodes with one idle control
phase on the same entry. Per episode report raw counts only: matches entered,
orange/yellow id transitions, collapse onsets (recorded, but the channel is void per
the 06:09Z ruling), and the room series. No win attribution.

Each episode: `room_sequence_proof.enter_bound` (relaunch -> settle_ready ->
enter_match_v2 -> bound pair) then `death_detector.run_phase`. Episode 1 runs the
all-idle control first, then variant2, on the same entry. Writes one JSONL row per
episode so the run survives a timeout.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/death_run.py --episodes 5 --seconds 45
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

from tools import death_detector as dd         # noqa: E402
from tools import room_sequence_proof as rsp   # noqa: E402

RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))


def bind_and_players(max_tries=3):
    """enter_bound + player scan, retried past the flaky spy memory read.

    `nidstate._all_record_xs` intermittently raises FileNotFoundError out of
    `nidlinux.memory_many` (the read loop races the spy's dump write; reproduced 1 in 3
    calls on a live game). It is not our logic and not fixed here (shared infra); the
    episode just relaunches.
    """
    trace = []
    how = None
    for attempt in range(1, max_tries + 1):
        try:
            pid, how, trace = rsp.enter_bound(relaunch=True)
        except FileNotFoundError as e:
            print(f"  entry flake {e} -- retry {attempt}/{max_tries}", flush=True)
            continue
        if not pid:
            return None, None, how, trace
        try:
            objs = dd.find_player_objects(pid)
        except FileNotFoundError as e:
            print(f"  object-scan flake {e} -- retry {attempt}/{max_tries}", flush=True)
            continue
        return pid, objs, how, trace
    return None, None, how, trace


def phase_record(rec):
    inst = rec["instance"]
    return {"mode": rec["mode"], "seconds": rec["seconds"], "n_samples": rec["n_samples"],
            "orange_transitions": inst["transitions"]["P2"],
            "yellow_transitions": inst["transitions"]["P1"],
            "orange_zero_reads": inst["zero_reads"]["P2"],
            "yellow_zero_reads": inst["zero_reads"]["P1"],
            "collapse_onsets": len(rec["collapse_onsets"]),
            "rooms": [s["room"] for s in rec["series"] if s["room"] is not None],
            "distinct_rooms": sorted({s["room"] for s in rec["series"]
                                      if s["room"] is not None}),
            "instance": inst}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=5)
    ap.add_argument("--seconds", type=float, default=45.0)
    ap.add_argument("--idle-seconds", type=float, default=30.0)
    args = ap.parse_args()

    RUN.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = RUN / f"death_run_{stamp}.jsonl"
    fh = out.open("w")
    print(f"death_run start {stamp} episodes={args.episodes} seconds={args.seconds} "
          f"-> {out}", flush=True)

    rows = []
    for ep in range(1, args.episodes + 1):
        pid, objs, how, trace = bind_and_players()
        row = {"episode": ep, "stamp": stamp, "entered": pid is not None,
               "how": how, "entry_trace": trace, "phases": []}
        if not pid:
            row["blocker"] = "no bound pair after bounded relaunch retry"
            rows.append(row)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            print(f"ep {ep}/{args.episodes} BLOCKER {trace}", flush=True)
            break
        if not objs:
            row["blocker"] = "player objects 155/244 not found"
            rows.append(row)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            print(f"ep {ep}/{args.episodes} BLOCKER {row['blocker']}", flush=True)
            break
        row["player_objects"] = {dd.NAMES[k]: {"addr": hex(v[0]), "id": v[1],
                                               "sprite": v[2]}
                                 for k, v in objs.items()}
        phases = ([("idle", args.idle_seconds)] if ep == 1 else []) + \
                 [("variant2", args.seconds)]
        for mode, secs in phases:
            rec = dd.run_phase(pid, objs, mode, secs, stamp, None)
            row["phases"].append(phase_record(rec))
        rows.append(row)
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        p = row["phases"][-1]
        print(f"ep {ep}/{args.episodes} entered={pid is not None} how={how} "
              f"orange={p['orange_transitions']} yellow={p['yellow_transitions']} "
              f"collapse={p['collapse_onsets']} rooms={p['distinct_rooms']}", flush=True)

    fh.close()
    summary = {"stamp": stamp, "episodes": args.episodes, "file": str(out),
               "entered": sum(1 for r in rows if r.get("entered")),
               "rows": [{"episode": r["episode"], "entered": r.get("entered"),
                         "how": r.get("how"),
                         "phases": [{"mode": p["mode"],
                                     "orange_transitions": p["orange_transitions"],
                                     "yellow_transitions": p["yellow_transitions"],
                                     "collapse_onsets": p["collapse_onsets"],
                                     "distinct_rooms": p["distinct_rooms"]}
                                    for p in r.get("phases", [])]}
                        for r in rows]}
    msg = rows[-1]["phases"][-1] if rows and rows[-1].get("phases") else {}
    print("SUMMARY " + json.dumps(summary), flush=True)
    print(f"variants entered={summary['entered']}/{args.episodes} "
          f"last_orange_transitions={msg.get('orange_transitions')} "
          f"last_yellow_transitions={msg.get('yellow_transitions')} "
          f"collapse_void={msg.get('collapse_onsets')}", flush=True)


if __name__ == "__main__":
    main()