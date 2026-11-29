#!/usr/bin/env python3
"""Player-instance death detector: object id (+0xB4) + sprite index (+0xBC) per tick.

Critic plan 2026-11-29T00:57Z steps 2-3. The spy is pointed at the **player objects**
(155 `OrangePlayer`, 244 `YellowPlayer`), not the hit mask (74). A death is an instance-id
change or a collapse-sprite onset the game itself produces; no room advance is needed.
Collapse sprites: 242-253 `sManCollapse*` (+ 266/267, 351/352, 381/382 fall variants).

  --mode idle      both fighters idle (control B): must show 0 collapse onsets, constant ids
  --mode variant2  P1 taps `w`, holds `d`; P2 holds `Left`
  --mode control   P2 holds `Right`
  --session        idle control B first, then variant2, on one entry

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/death_detector.py --mode idle --session
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

CODE = os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau")
sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                    # noqa: E402
import nidstate as s                    # noqa: E402
from tools.score_hunt import watch_file, set_watch   # noqa: E402
from tools import room_sequence_proof as rsp         # noqa: E402
from tools.outcome_events import InstanceDeathTracker  # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))
COLLAPSE = set(range(242, 254)) | {266, 267, 351, 352, 381, 382}
NAMES = {155: "orange", 244: "yellow"}


def find_player_objects(pid):
    """{155: (addr, id, sprite), 244: (...)}: the nearest co-located pair of player records."""
    heaps = s._cached_heaps(pid) or [r for r in s.regions(pid) if r[1] - r[0] >= 1 << 20]
    cands = {155: [], 244: []}
    for a, b in heaps:
        raw = n.memory(pid, a, b - a, "/tmp/dd_%x.bin" % a)
        if not raw:
            continue
        u = np.frombuffer(raw[: len(raw) // 4 * 4], "<u4")
        if len(u) < 0xB8 // 4 + 2:
            continue
        idx = np.arange(0, len(u) - 0xB8 // 4 - 1, 0x200 // 4)
        objs, ids, sprs = u[idx + 0xB8 // 4], u[idx + 0xB4 // 4], u[idx + 0xBC // 4]
        for j in np.nonzero((objs == 155) | (objs == 244))[0]:
            rid, spr = int(ids[j]), int(sprs[j])
            if rid == 0 or rid > 0x20000000 or spr > 0x10000:
                continue
            cands[int(objs[j])].append((a + int(idx[j]) * 4, rid, spr))
    if not cands[155] or not cands[244]:
        return None
    best = min(((abs(c1[0] - c2[0]), c1, c2) for c1 in cands[155] for c2 in cands[244]))
    return {155: best[1], 244: best[2]}


def run_phase(pid, objs, mode, seconds, stamp, shots):
    p1_key = p2_key = None
    if mode == "variant2":
        p1_key, p2_key = "d", "Left"
    elif mode == "control":
        p1_key, p2_key = "d", "Right"
    rec = {"mode": mode, "series": [], "collapse_onsets": [], "stops": []}
    tracker = InstanceDeathTracker()
    addrs = []
    for obj in (155, 244):
        a = objs[obj][0]
        addrs += [a + 0xB4, a + 0xBC]
    if not set_watch(pid, addrs):
        rec["error"] = "watch did not start"
        return rec
    t0 = time.time()
    if mode == "variant2":
        n.key(IID, "w", hold=0.12)
    if p1_key:
        n.keydown(IID, p1_key)
    if p2_key:
        n.keydown(IID, p2_key)
    print(f"{mode}: p1={p1_key} p2={p2_key} <= {seconds:.0f}s", flush=True)
    last_tick = None
    prev = None
    try:
        while time.time() - t0 < seconds:
            w = watch_file(pid)
            if not w:
                time.sleep(0.01)
                continue
            _seq, vals = w
            if len(vals) < 4:
                time.sleep(0.01)
                continue
            st = n.state(pid)
            tick = st.tick if st else -1
            if tick == last_tick:
                time.sleep(0.005)
                continue
            last_tick = tick
            oid, oan, yid, yan = vals[0], vals[1], vals[2], vals[3]
            room = s.room_index(IID)
            srec = {"t": round(time.time() - t0, 2), "tick": tick, "room": room,
                    "orange_id": oid, "orange_anim": oan, "yellow_id": yid, "yellow_anim": yan}
            rec["series"].append(srec)
            if not rec["stops"] or rec["stops"][-1]["to"] != room:
                rec["stops"].append({"t": srec["t"], "to": room})
            for ev in tracker.update(oid, yid, srec["t"]):
                print(f"  DEATH {ev['who']} {ev['from']}->{ev['to']} ({ev['change']}) @t={srec['t']}",
                      flush=True)
            if prev:
                for who, pan, can in (("orange", prev[1], oan), ("yellow", prev[3], yan)):
                    if pan not in COLLAPSE and can in COLLAPSE:
                        rec["collapse_onsets"].append({"t": srec["t"], "who": who, "anim": can})
                        print(f"  COLLAPSE {who} anim {pan}->{can} @t={srec['t']}", flush=True)
            prev = (oid, oan, yid, yan)
            time.sleep(0.008)
    finally:
        for k in ("d", "a", "w", "s", "f", "g", "Left", "Right", "Up", "Down"):
            try:
                n.keyup(IID, k)
            except Exception:
                pass
    rec["seconds"] = round(time.time() - t0, 1)
    rec["n_samples"] = len(rec["series"])
    rec["ids_seen"] = {"orange": sorted({x["orange_id"] for x in rec["series"]}),
                       "yellow": sorted({x["yellow_id"] for x in rec["series"]})}
    rec["anims_seen"] = {"orange": sorted({x["orange_anim"] for x in rec["series"]}),
                         "yellow": sorted({x["yellow_anim"] for x in rec["series"]})}
    rec["instance"] = tracker.summary()
    rec["id_changes"] = tracker.events          # counted through the 0 read (L55)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("idle", "variant2", "control"), required=True)
    ap.add_argument("--session", action="store_true", help="idle control B, then variant2")
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--idle-seconds", type=float, default=60.0)
    ap.add_argument("--relaunch", action="store_true")
    args = ap.parse_args()

    RUN.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if not args.relaunch and s.room_index(IID) in s.ARENA_ROOMS:
        pid, how, trace = n._game_pid(IID), "live", []
        print("using the live instance", pid, flush=True)
    else:
        pid, how, trace = rsp.enter_bound(relaunch=args.relaunch)
    out = {"stamp": stamp, "entry_trace": trace, "how": how, "phases": []}
    if not pid:
        out["blocker"] = "no bound pair"
        p = RUN / f"death_detector_{args.mode}_{stamp}.json"
        p.write_text(json.dumps(out, indent=1))
        print("BLOCKER", trace, "->", p, flush=True)
        raise SystemExit(2)
    objs = find_player_objects(pid)
    out["player_objects"] = {NAMES[k]: {"addr": hex(v[0]), "id": v[1], "sprite": v[2]}
                             for k, v in (objs or {}).items()}
    print("players", out["player_objects"], flush=True)
    if not objs:
        out["blocker"] = "player objects 155/244 not found"
        raise SystemExit(3)

    phases = [("idle", args.idle_seconds), ("variant2", args.seconds)] if args.session \
        else [(args.mode, args.seconds)]
    for mode, secs in phases:
        rec = run_phase(pid, objs, mode, secs, stamp, None)
        out["phases"].append(rec)
        print(f"{mode}: {rec['seconds']}s n={rec['n_samples']} "
              f"collapse={len(rec['collapse_onsets'])} id_changes={len(rec['id_changes'])} "
              f"ids={rec['ids_seen']}", flush=True)
    p = RUN / f"death_detector_{args.mode}_{stamp}.json"
    p.write_text(json.dumps(out, indent=1))
    print("WROTE", p, flush=True)


if __name__ == "__main__":
    main()