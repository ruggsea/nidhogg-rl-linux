#!/usr/bin/env python3
"""Player-instance death detector: object id (+0xB4) + sprite index (+0xBC) per tick.

Critic plan 2026-11-29T00:57Z steps 2-3. The spy is pointed at the **player objects**
(155 `OrangePlayer`, 244 `YellowPlayer`), not the hit mask (74). ROLES corrected 2026-11-30
(L76, six annotated frames): **155 = P1**, the fighter our keys move (drawn yellow);
**244 = P2**, the opponent (drawn orange) -- the object names say the reverse. A death is an
instance-id change or a collapse-sprite onset the game itself produces; no room advance is
needed.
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
from tools.score import watch_file, set_watch        # noqa: E402
from tools import room_sequence_proof as rsp         # noqa: E402
from tools.outcome_events import InstanceDeathTracker  # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))
COLLAPSE = set(range(242, 254)) | {266, 267, 351, 352, 381, 382}
NAMES = {155: "p1", 244: "p2"}   # object 155 = ours (L76), 244 = opponent

# Critic 2026-11-29T07:43Z liveness gate: a match is a row only when both fighters are
# drivable and P1's x-range over the phase is non-trivial. Positions come from the bridge
# `/tmp/nid_state_0.txt` (`p2_x p2_y p1_x p1_y p2_alive p1_alive`). P1_X_RANGE_MIN is a
# chosen floor (P1 holding `d` for a 45 s live phase covers hundreds of px; read noise and
# a static select screen stay near 0); calibrate on the first gated run, never lower it to
# make an episode pass.
P1_X_RANGE_MIN = 150.0
BRIDGE_STATE = os.environ.get("NID_BRIDGE_STATE", "/tmp/nid_state_0.txt")


def read_bridge_state():
    """(p1x, p2x, p1_alive, p2_alive) from the bridge file, or None if absent/stale-by-read."""
    try:
        v = Path(BRIDGE_STATE).read_text().split()
        if len(v) < 6:
            return None
        p2x, _p2y, p1x, _p1y, p2a, p1a = map(float, v[:6])
        return {"p1x": p1x, "p2x": p2x, "p1_alive": int(p1a), "p2_alive": int(p2a)}
    except Exception:
        return None


def liveness_gate(series):
    """Critic 2026-11-29T07:43Z: drivable pair + non-trivial P1 x-range over the phase."""
    p1 = [s["p1x_bridge"] for s in series if s.get("p1x_bridge") is not None]
    p2 = [s["p2x_bridge"] for s in series if s.get("p2x_bridge") is not None]
    n = max(1, len(series))
    drivable = len(p1) >= max(5, n // 2) and len(p2) >= max(5, n // 2)
    p1_range = (max(p1) - min(p1)) if p1 else None
    p2_range = (max(p2) - min(p2)) if p2 else None
    live = bool(drivable and p1_range is not None and p1_range >= P1_X_RANGE_MIN)
    return {"drivable": drivable, "p1x_n": len(p1), "p2x_n": len(p2),
            "p1x_range": round(p1_range, 1) if p1_range is not None else None,
            "p2x_range": round(p2_range, 1) if p2_range is not None else None,
            "p1x_range_min": P1_X_RANGE_MIN, "live": live}


def find_player_candidates(pid, types=(155, 244)):
    """{type: [(addr, id, sprite), ...]} -- every record of each type, unpaired.

    Needed when the pairing itself is the question: the probe has to bind 155 to the instance
    whose x answers our keys, and find_player_objects only ever returns the nearest pair, which
    is what put it on a record our keys do not move (L79: episodes 1-2 stuck at x155 = 658.0).
    """
    heaps = s._cached_heaps(pid) or [r for r in s.regions(pid) if r[1] - r[0] >= 1 << 20]
    cands = {t: [] for t in types}
    for a, b in heaps:
        raw = n.memory(pid, a, b - a, f"/tmp/dd_heap_{pid}.bin")
        if not raw:
            continue
        u = np.frombuffer(raw[: len(raw) // 4 * 4], "<u4")
        if len(u) < 0xB8 // 4 + 2:
            continue
        idx = np.arange(0, len(u) - 0xB8 // 4 - 1, 0x200 // 4)
        objs, ids, sprs = u[idx + 0xB8 // 4], u[idx + 0xB4 // 4], u[idx + 0xBC // 4]
        mask = np.zeros(len(objs), dtype=bool)
        for _t in types:
            mask |= (objs == _t)
        for j in np.nonzero(mask)[0]:
            rid, spr = int(ids[j]), int(sprs[j])
            if rid == 0 or rid > 0x20000000 or spr > 0x10000:
                continue
            cands[int(objs[j])].append((a + int(idx[j]) * 4, rid, spr))
    return cands


def find_player_objects(pid, types=(155, 244)):
    """{type: (addr, id, sprite)} for the nearest co-located pair of records of `types`.

    Default 155/244 = the drawn fighters (annotated frames, 2026-11-30): 155 is the one our
    keys move, 244 is the opponent. types=(154, 242) = the records the old state bridge used;
    they are NOT the fighters (L67, L75/L76).
    """
    cands = find_player_candidates(pid, types)
    if not all(cands[t] for t in types):
        return None
    best = min(((abs(c1[0] - c2[0]), c1, c2) for c1 in cands[types[0]] for c2 in cands[types[1]]))
    return {types[0]: best[1], types[1]: best[2]}


def find_player_pair_near(pid, near_addr, span=0x20000):
    """155/244 pair inside a window around `near_addr` -- one small read, ~10 ms.

    A respawn can take a NEW 0x200 slot: measured 2026-11-30 (idle control), object 155
    moved 0x190da00 -> 0x1902400 with a new instance id while the old slot read 0. A watch on
    fixed addresses therefore goes stale at exactly the moment a death happens, which is the
    event this probe exists to count. Re-resolving inside the window keeps the pair alive.
    Returns None when the pair is not (or no longer) in the window; the caller may then do a
    full `find_player_objects` scan.
    """
    lo = max(0, near_addr - span)
    raw = n.memory(pid, lo, 2 * span, "/tmp/dd_near.bin")
    if not raw:
        return None
    u = np.frombuffer(raw[: len(raw) // 4 * 4], "<u4")
    k = 0xB8 // 4 + 2
    if len(u) < k:
        return None
    idx = np.arange(0, len(u) - k, 0x200 // 4)
    objs, ids, sprs = u[idx + 0xB8 // 4], u[idx + 0xB4 // 4], u[idx + 0xBC // 4]
    xs = u[idx + 0xEC // 4].view("<f4")
    ys = u[idx + 0xF0 // 4].view("<f4")
    out = {155: [], 244: []}
    for j in np.nonzero((objs == 155) | (objs == 244))[0]:
        rid, spr = int(ids[j]), int(sprs[j])
        x, y = float(xs[j]), float(ys[j])
        if rid == 0 or rid > 0x20000000 or spr > 0x10000:
            continue
        if not (0.0 <= x <= 2200.0 and 60.0 <= y <= 340.0):   # fighter-shaped, in the arena
            continue
        out[int(objs[j])].append((lo + int(idx[j]) * 4, rid, spr))
    if not out[155] or not out[244]:
        return None
    best = min(((abs(a[0] - b[0]), a, b) for a in out[155] for b in out[244]))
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
            p1_id, p1_anim, p2_id, p2_anim = vals[0], vals[1], vals[2], vals[3]
            room = s.room_index(IID)
            br = read_bridge_state()
            srec = {"t": round(time.time() - t0, 2), "tick": tick, "room": room,
                    "p1_id": p1_id, "p1_anim": p1_anim, "p2_id": p2_id, "p2_anim": p2_anim,
                    "p1x_bridge": br["p1x"] if br else None,
                    "p2x_bridge": br["p2x"] if br else None}
            rec["series"].append(srec)
            if not rec["stops"] or rec["stops"][-1]["to"] != room:
                rec["stops"].append({"t": srec["t"], "to": room})
            # Critic 2026-11-30T02:25Z: a nonzero->nonzero id replace needs a respawn
            # jump to count. Positions here come from the bridge, which is the only x this
            # tool has; episodes where that is the wrong object fall to churn, not deaths.
            _pos = ({"P1": br["p1x"], "P2": br["p2x"]} if br else None)
            for ev in tracker.update(p1_id, p2_id, srec["t"], pos=_pos):
                print(f"  DEATH {ev['who']} {ev.get('from')}->{ev.get('to')} "
                      f"({ev.get('change', ev['kind'])}) @t={srec['t']}",
                      flush=True)
            if prev:
                for who, pan, can in (("p1", prev[1], p1_anim), ("p2", prev[3], p2_anim)):
                    if pan not in COLLAPSE and can in COLLAPSE:
                        rec["collapse_onsets"].append({"t": srec["t"], "who": who, "anim": can})
                        print(f"  COLLAPSE {who} anim {pan}->{can} @t={srec['t']}", flush=True)
            prev = (p1_id, p1_anim, p2_id, p2_anim)
            time.sleep(0.008)
    finally:
        for k in ("d", "a", "w", "s", "f", "g", "Left", "Right", "Up", "Down"):
            try:
                n.keyup(IID, k)
            except Exception:
                pass
    rec["seconds"] = round(time.time() - t0, 1)
    rec["n_samples"] = len(rec["series"])
    rec["ids_seen"] = {"p1_155": sorted({x["p1_id"] for x in rec["series"]}),
                       "p2_244": sorted({x["p2_id"] for x in rec["series"]})}
    rec["anims_seen"] = {"p1_155": sorted({x["p1_anim"] for x in rec["series"]}),
                         "p2_244": sorted({x["p2_anim"] for x in rec["series"]})}
    rec["instance"] = tracker.summary()
    rec["id_changes"] = tracker.events          # counted through the 0 read (L55)
    rec["liveness"] = liveness_gate(rec["series"])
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