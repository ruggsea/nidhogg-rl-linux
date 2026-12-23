#!/usr/bin/env python3
"""One short gated episode run through `enter_match_v2` with the instance-id death outcome.

Critic 2026-11-29T07:43Z. The id-change event (`outcome_events.InstanceDeathTracker`,
counted through the 0 read, L55) is the death source. A **variant2 episode is a row only
when it passes the liveness gate**: both fighters drivable and P1's x-range over the phase
non-trivial, measured from the bridge `/tmp/nid_state_0.txt` (see
`docs/OUTCOME_MANIFEST.md`). An episode below the gate is **dropped, never recorded as 0**
(I3: an inert episode must not feed a reward).

Episode 1 runs the all-idle control B first, then variant2, on the same entry; episodes
2..N run variant2. Writes one JSONL row per episode, a `<...>.summary.json`, and a §8
`manifest_death_run_<stamp>.json` next to them.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/death_run.py --episodes 5 --seconds 45
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import socket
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
    live = rec["liveness"]
    return {"mode": rec["mode"], "seconds": rec["seconds"], "n_samples": rec["n_samples"],
            "orange_deaths": inst["deaths"]["P2"], "yellow_deaths": inst["deaths"]["P1"],
            "orange_stale": inst["stale"]["P2"], "yellow_stale": inst["stale"]["P1"],
            "orange_transitions": inst["transitions"]["P2"],
            "yellow_transitions": inst["transitions"]["P1"],
            "orange_zero_reads": inst["zero_reads"]["P2"],
            "yellow_zero_reads": inst["zero_reads"]["P1"],
            "collapse_onsets": len(rec["collapse_onsets"]),   # channel void (06:09Z), never counted
            "distinct_rooms": sorted({s["room"] for s in rec["series"]
                                      if s["room"] is not None}),
            "live": live["live"], "liveness": live, "instance": inst}


def summarise(rows):
    live_variant = [p for r in rows for p in r.get("phases", []) if p["mode"] == "variant2"
                    and p["live"]]
    dropped = [r["episode"] for r in rows for p in r.get("phases", [])
               if p["mode"] == "variant2" and not p["live"]]
    ctrl = [p for r in rows for p in r.get("phases", []) if p["mode"] == "idle"]
    return {
        "matches_entered": sum(1 for r in rows if r.get("entered")),
        "episodes": len(rows),
        "live_episodes": len(live_variant),
        "dropped_episodes": dropped,
        "orange_deaths_live": [p["orange_deaths"] for p in live_variant],
        "yellow_deaths_live": [p["yellow_deaths"] for p in live_variant],
        "orange_stale_live": [p["orange_stale"] for p in live_variant],
        "yellow_stale_live": [p["yellow_stale"] for p in live_variant],
        "orange_transitions_live": [p["orange_transitions"] for p in live_variant],
        "yellow_transitions_live": [p["yellow_transitions"] for p in live_variant],
        "orange_transitions_total": sum(p["orange_transitions"] for p in live_variant),
        "control_live": ctrl[0]["live"] if ctrl else None,
        "control_orange_deaths": ctrl[0]["orange_deaths"] if ctrl else None,
        "control_yellow_deaths": ctrl[0]["yellow_deaths"] if ctrl else None,
        "control_orange_transitions": ctrl[0]["orange_transitions"] if ctrl else None,
        "control_yellow_transitions": ctrl[0]["yellow_transitions"] if ctrl else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=5)
    ap.add_argument("--seconds", type=float, default=45.0)
    ap.add_argument("--idle-seconds", type=float, default=30.0)
    ap.add_argument("--commit", default=os.environ.get("NID_COMMIT", "unknown"))
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    RUN.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = RUN / f"death_run_{stamp}.jsonl"
    fh = out.open("w")
    cmd = ("python ~/nf-p/code_pau/tools/death_run.py "
           f"--episodes {args.episodes} --seconds {args.seconds:g} "
           f"--idle-seconds {args.idle_seconds:g}")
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
        v = "LIVE" if p["live"] else "DROPPED-INERT"
        print(f"ep {ep}/{args.episodes} entered={pid is not None} how={how} {v} "
              f"p1x_range={p['liveness']['p1x_range']} orange={p['orange_transitions']} "
              f"yellow={p['yellow_transitions']} collapse={p['collapse_onsets']} "
              f"rooms={p['distinct_rooms']}", flush=True)

    fh.close()
    summary = {"stamp": stamp, "episodes": args.episodes, "file": str(out),
               "commit": args.commit, "command": cmd, "seed": args.seed, **summarise(rows),
               "rows": [{"episode": r["episode"], "entered": r.get("entered"),
                         "how": r.get("how"), "blocker": r.get("blocker"),
                         "phases": [{"mode": p["mode"], "live": p["live"],
                                     "p1x_range": p["liveness"]["p1x_range"],
                                     "orange_transitions": p["orange_transitions"],
                                     "yellow_transitions": p["yellow_transitions"],
                                     "collapse_onsets": p["collapse_onsets"],
                                     "distinct_rooms": p["distinct_rooms"]}
                                    for p in r.get("phases", [])]}
                        for r in rows]}
    (RUN / f"death_run_{stamp}.summary.json").write_text(json.dumps(summary, indent=1))
    manifest = {
        "run_id": f"nid-death-{stamp}", "stamp": stamp, "protocol": "docs/PROTOCOL.md §8",
        "command": cmd, "commit": args.commit, "seed": args.seed,
        "host": socket.gethostname(), "python": platform.python_version(),
        "environment": "~/nf-p/venv, DISPLAY=:88, farm ~/nf-p/pau86",
        "outcome": {
            "source": "game player-instance id at +0xB4 (yellow 244 = P1, orange 155 = P2)",
            "event": "an instance-id change counted through the 0 read",
            "tracker": "tools/outcome_events.InstanceDeathTracker",
            "idle_control": "episode 1 idle phase (no keys); must be 0/0",
            "collapse_channel": "VOID, never counted (critic 2026-11-29T06:09Z)",
        },
        "liveness_gate": {
            "source": dd.BRIDGE_STATE,
            "fields": "p2_x p2_y p1_x p1_y p2_alive p1_alive",
            "rule": "both fighters drivable AND P1 x-range >= P1_X_RANGE_MIN over the phase",
            "p1_x_range_min": dd.P1_X_RANGE_MIN,
            "below_gate": "episode dropped, never recorded as 0 (I3)",
        },
        "config": {"episodes": args.episodes, "seconds": args.seconds,
                   "idle_seconds": args.idle_seconds},
        "files": {"jsonl": str(out), "summary": str(RUN / f"death_run_{stamp}.summary.json"),
                  "log": f"logs/death_run_{stamp}.log"},
    }
    (RUN / f"manifest_death_run_{stamp}.json").write_text(json.dumps(manifest, indent=1))
    print("SUMMARY " + json.dumps(summary), flush=True)
    print(f"report matches_entered={summary['matches_entered']}/{args.episodes} "
          f"live_episodes={summary['live_episodes']} "
          f"dropped={summary['dropped_episodes']} "
          f"orange_live={summary['orange_transitions_live']} "
          f"yellow_live={summary['yellow_transitions_live']} "
          f"control_live={summary['control_live']} "
          f"control_orange={summary['control_orange_transitions']}", flush=True)


if __name__ == "__main__":
    main()