#!/usr/bin/env python3
"""Pre-S2 live probes on pippi (:88, inst/0): repin latency/facing + raised-ledge arrow crop.

Usage:
  ~/nf-p/venv/bin/python3 tools/s2_measure_probe.py repin  --out ~/nf-p/pau86/results/s2/probes
  ~/nf-p/venv/bin/python3 tools/s2_measure_probe.py ledges --out ~/nf-p/pau86/results/s2/probes
  ~/nf-p/venv/bin/python3 tools/s2_measure_probe.py all    --out ~/nf-p/pau86/results/s2/probes

Writes repin.json and ledge_rm{27,28,30,31}.json (raw samples + per-room summary).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import numpy as np

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)
WRAP = os.path.expanduser("~/nf-p/nidroot/wrap-bin")
if os.path.isdir(WRAP) and WRAP not in os.environ.get("PATH", ""):
    os.environ["PATH"] = WRAP + ":" + os.environ.get("PATH", "")
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

from league import fsm, reset, roll, slots   # noqa: E402
from tools import s0_measure as s0m, s1_measure as s1m   # noqa: E402

n = fsm.n
COL_OF = {1: "yellow", 2: "orange"}
TYPE_OF = {1: 155, 2: 244}
TARGET_ROOMS = (27, 28, 30, 31)


def top55_pixels(frame):
    """(yellow_px, orange_px) in rows 0..54, same thresholds as FrameStream.arrow_and_dir."""
    if frame is None:
        return 0, 0
    a = frame[:55].astype(int)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    ym = (r > 230) & (g > 230) & (b < 60)
    om = (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90)
    return int(ym.sum()), int(om.sum())


ARROW_BASELINE_PX = 745
ARROW_THRESHOLD_PX = 150
ARROW_NEW_PX = s0m.ARROW_MIN_PX
JUMP_PROOF_Y = 150.0


def update_owner(prev_ids, ids, owner, owner_src):
    """Update idchange-only arrow owner and provenance from sample-to-sample slot ids."""
    changed = []
    for sl in (1, 2):
        v, p = ids.get(sl), prev_ids.get(sl)
        if v is not None and p is not None and v != p:
            changed.append(sl)
    for sl in (1, 2):
        if ids.get(sl) is not None:
            prev_ids[sl] = ids[sl]
    if len(changed) == 1:
        return 3 - changed[0], "idchange"
    if len(changed) >= 2:
        return 0, "ambiguous"
    return owner, owner_src


def summarize_room(rm, samples):
    ys, min_by_slot, jump_n = [], {"1": None, "2": None}, {"1": 0, "2": 0}
    max_arrow = max_non = max_non_new = max_extra = ff = ff_new = owner_n = owner_mm = same_n = same_ge = 0
    old_det_n = new_det_n = 0
    src_n = {"idchange": 0, "ambiguous": 0, "unknown": 0}
    for s in samples:
        for slk, v in (s.get("y") or {}).items():
            if v is None:
                continue
            fv = float(v)
            ys.append(fv)
            cur = min_by_slot.get(slk)
            min_by_slot[slk] = fv if cur is None else min(cur, fv)
            if fv < JUMP_PROOF_Y:
                jump_n[slk] = jump_n.get(slk, 0) + 1
        yp, op = s["px"]["yellow"], s["px"]["orange"]
        old_col = ("yellow" if (yp >= ARROW_THRESHOLD_PX and yp >= op)
                   else "orange" if op >= ARROW_THRESHOLD_PX else None)
        if old_col == "yellow":
            arrow_px, non_px = yp, op
        elif old_col == "orange":
            arrow_px, non_px = op, yp
        else:
            arrow_px, non_px = 0, max(yp, op)
        if old_col:
            old_det_n += 1
        if non_px >= ARROW_THRESHOLD_PX:
            ff += 1
        max_arrow, max_non = max(max_arrow, arrow_px), max(max_non, non_px)
        extra = max(0, arrow_px - ARROW_BASELINE_PX)
        max_extra = max(max_extra, extra)
        if extra > 0:
            same_n += 1
        if extra >= ARROW_THRESHOLD_PX:
            same_ge += 1
        ac = s.get("arr_col")
        if ac == "yellow":
            n_non = op
        elif ac == "orange":
            n_non = yp
        else:
            n_non = max(yp, op)
        if ac in ("yellow", "orange"):
            new_det_n += 1
        max_non_new = max(max_non_new, n_non)
        if n_non >= ARROW_NEW_PX:
            ff_new += 1
        own = s.get("arrow_owner")
        src = s.get("arrow_owner_src", "unknown")
        src_n[src] = src_n.get(src, 0) + 1
        if src == "idchange" and own in (1, 2) and ac in ("yellow", "orange"):
            owner_n += 1
            if ac != COL_OF[own]:
                owner_mm += 1
    return {"room": int(rm), "reached": bool(samples), "samples_n": len(samples),
            "min_y": round(min(ys), 2) if ys else None,
            "min_y_by_slot": {k: (round(v, 2) if v is not None else None) for k, v in min_by_slot.items()},
            "jump_samples_by_slot": jump_n,
            "max_arrow_top55": max_arrow, "max_non_arrow_top55": max_non,
            "max_arrow_extra_top55": max_extra, "arrow_baseline_px": ARROW_BASELINE_PX,
            "same_colour_intrusion_n": same_n, "same_colour_intrusion_ge150_n": same_ge,
            "old_threshold_px": ARROW_THRESHOLD_PX, "new_threshold_px": ARROW_NEW_PX,
            "old_arrow_detected_n": old_det_n, "new_arrow_detected_n": new_det_n,
            "false_flips": ff, "false_flips_new_ge400": ff_new,
            "max_non_arrow_new_top55": max_non_new,
            "owner_known_n": owner_n, "owner_source_n": src_n,
            "owner_mismatch_n": owner_mm, "samples": samples}


def _wait_frame(fs, sec=3.0):
    t0 = time.time()
    while fs.frame is None and time.time() - t0 < sec:
        time.sleep(0.02)


def probe_repin(out_dir):
    fs = s0m.TimedFrameStream(0)
    _wait_frame(fs)
    env = roll.LiveMatchEnv(0, frame_stream=fs, col_of=COL_OF)
    rs = reset.ResetSession(env.reset_env, expected_type_of=TYPE_OF, col_of=COL_OF)
    pid = env.pid
    samples = []
    try:
        for attempt in range(2):
            bindings = rs.reset_round(timeout_s=30.0)
            env.ft = None
            f0 = env.read_fighters(bindings)
            ft = env.ft
            if not ft or not all(sl in f0 and f0[sl].get("rec") for sl in (1, 2)):
                continue
            if env.read_room(prev=29) != 29:
                continue
            staged = s1m.stage_flat(pid, bindings["type_of"], (960.0, 1070.0))
            if not staged:
                continue
            for sl in (1, 2):
                r = staged[sl]
                ft.pin(sl, r["addr"], r["id"], r["type"])
            ft.bind_bodies()
            att = 2 if fs.arrow() == COL_OF[1] else 1
            vic = 3 - att
            ids0 = {sl: staged[sl]["id"] for sl in (1, 2)}
            n.keydown(0, slots.KEYS[vic]["up"])
            wkey = slots.KEYS[att]["right"] if staged[vic]["x"] >= staged[att]["x"] else slots.KEYS[att]["left"]
            n.keydown(0, wkey)
            tk = time.time()
            while time.time() - tk < 4.0:
                rw = fsm.read_record(pid, staged[att]["addr"])
                rl = fsm.read_record(pid, staged[vic]["addr"])
                if rw and rl and abs(rw["x"] - rl["x"]) <= 46.0:
                    break
                time.sleep(0.015)
            n.keyup(0, wkey)
            n.key(0, slots.KEYS[att]["attack"], hold=0.14)
            tp, released, got = time.time(), False, None
            while time.time() - tp < 7.0:
                if not released and time.time() - tp > 0.35:
                    n.keyup(0, slots.KEYS[vic]["up"])
                    released = True
                st = ft.read()
                rv = (st.get(vic) or {}).get("rec")
                if rv is None or rv["id"] == ids0[vic]:
                    # A kill can invalidate the pinned controller record; census for the respawn.
                    if fs.arrow() == COL_OF[att] or rv is None:
                        cand = s1m.newest_by_type(pid).get(staged[vic]["type"])
                        if cand and cand["id"] != ids0[vic]:
                            rv = fsm.read_record(pid, cand["addr"])
                if rv is not None and rv["id"] != ids0[vic]:
                    prev_b = int(ft.pinned[vic].get("body_addr") or 0)
                    ft.pin(vic, rv["addr"], rv["id"], rv["type"], body_addr=prev_b)
                    pre_st = (ft.read().get(vic) or {}).get("rec") or rv
                    pre = {"facing": float(pre_st["facing"]), "facing_ok": bool(pre_st["facing_ok"]),
                           "body_addr": prev_b}
                    t_r = time.perf_counter()
                    post = env.repin(vic, pre_st)
                    dt_ms = (time.perf_counter() - t_r) * 1000.0
                    t_f = time.perf_counter()
                    fast = fsm.find_body_records(pid, {vic: {"id": rv["id"], "addr": rv["addr"]}})
                    dt_fast = (time.perf_counter() - t_f) * 1000.0
                    t_g = time.perf_counter()
                    full = fsm.find_body_records(pid, {vic: {"id": rv["id"]}})
                    dt_full = (time.perf_counter() - t_g) * 1000.0
                    got = {"attempt": attempt, "victim_slot": vic, "id_before": ids0[vic], "id_after": rv["id"],
                           "facing_pre": pre["facing"], "facing_ok_pre": pre["facing_ok"],
                           "facing_post": float(post["facing"]) if post else None,
                           "facing_ok_post": bool(post.get("facing_ok")) if post else False,
                           "body_addr_pre": pre["body_addr"],
                           "body_addr_post": int(ft.pinned[vic].get("body_addr") or 0),
                           "dt_repin_ms": round(dt_ms, 2), "dt_find_body_fast_ms": round(dt_fast, 2),
                           "dt_find_body_full_ms": round(dt_full, 2),
                           "found_fast": len(fast), "found_full": len(full)}
                    samples.append(got)
                    break
                time.sleep(0.01)
            if not released:
                n.keyup(0, slots.KEYS[vic]["up"])
            if got:
                break
    finally:
        for sl in (1, 2):
            for k in slots.KEYS[sl].values():
                try:
                    n.keyup(0, k)
                except Exception:
                    pass
        env.close()
    out = {"samples": samples, "n": len(samples),
           "all_facing_post_ok": bool(samples) and all(s["facing_ok_post"] for s in samples),
           "max_repin_ms": max((s["dt_repin_ms"] for s in samples), default=None),
           "max_find_body_fast_ms": max((s["dt_find_body_fast_ms"] for s in samples), default=None),
           "max_find_body_full_ms": max((s["dt_find_body_full_ms"] for s in samples), default=None)}
    with open(os.path.join(out_dir, "repin.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    return out


def due_jumps(now, last_win, last_lose, interval=0.85):
    """Independent per-side jump timers (no coupling to last_stab)."""
    return (now - last_win > interval), (now - last_lose > interval)


def _drive_side(fs, env, rs, side, budget_s=70.0):
    pid = env.pid
    bindings = rs.reset_round(timeout_s=30.0)
    left_sl = 1 if bindings["dir_of"][1] > 0 else 2
    win_sl = left_sl if side == "right" else 3 - left_sl
    lose_sl = 3 - win_sl
    dir_sign = int(bindings["dir_of"][win_sl])
    type_of = bindings["type_of"]
    wk, lk = slots.KEYS[win_sl], slots.KEYS[lose_sl]
    stop = (32, 20) if side == "right" else (26, 20)
    samples = {rm: [] for rm in TARGET_ROOMS}
    owner, owner_src, prev_ids, held, holds = 0, "unknown", {}, set(), {}

    def press_hold(k, dur):
        if k not in held:
            n.keydown(0, k)
            held.add(k)
        holds[k] = max(holds.get(k, 0.0), time.time() + dur)

    def set_cont(k, on):
        if on and k not in held:
            n.keydown(0, k)
            held.add(k)
            holds.pop(k, None)
        elif not on and k in held and k not in holds:
            n.keyup(0, k)
            held.discard(k)

    last_rm, last_sample = 29, 0.0
    pair = s1m.newest_by_type(pid)
    p_win = pair.get(type_of[win_sl])
    p_lose = pair.get(type_of[lose_sl])
    armed_rm, last_census = last_rm, time.time()
    last_jump = last_stab = 0.0
    last_wx, last_move = None, time.time()
    last_ljump, last_lx, last_lmove = 0.0, None, time.time()
    t0 = time.time()
    try:
        while time.time() - t0 < budget_s:
            now = time.time()
            for k in list(holds):
                if now >= holds[k]:
                    n.keyup(0, k)
                    held.discard(k)
                    holds.pop(k, None)
            rm = env.read_room(prev=last_rm)
            if rm in stop:
                break
            rw = fsm.read_record(pid, p_win["addr"]) if p_win else None
            rl = fsm.read_record(pid, p_lose["addr"]) if p_lose else None
            if rm != last_rm:
                last_rm, owner, owner_src, prev_ids, p_win, p_lose = rm, 0, "unknown", {}, None, None
            if (p_win is None or p_lose is None or rm != armed_rm
                    or (not rw or rw["id"] != p_win["id"] or not rl or rl["id"] != p_lose["id"]
                        or not (0 <= rw["x"] <= 1943))):
                if now - last_census > 0.25:
                    pair = s1m.newest_by_type(pid)
                    if len(pair) == 2:
                        p_win, p_lose = pair.get(type_of[win_sl]), pair.get(type_of[lose_sl])
                        rw = fsm.read_record(pid, p_win["addr"]) if p_win else None
                        rl = fsm.read_record(pid, p_lose["addr"]) if p_lose else None
                    armed_rm, last_census = rm, now
            ids = {win_sl: rw["id"] if rw else None, lose_sl: rl["id"] if rl else None}
            if rm in samples and now - last_sample >= 0.05:
                owner, owner_src = update_owner(prev_ids, ids, owner, owner_src)
                arr_col, arr_dir = fs.arrow_and_dir()
                ym, om = top55_pixels(fs.frame)
                samples[rm].append({
                    "t": round(now - t0, 3), "rm": rm, "arr_col": arr_col, "arr_dir": arr_dir,
                    "arrow_owner": owner, "arrow_owner_src": owner_src,
                    "ids": {str(win_sl): ids[win_sl], str(lose_sl): ids[lose_sl]},
                    "y": {str(win_sl): round(rw["y"], 2) if rw else None,
                          str(lose_sl): round(rl["y"], 2) if rl else None},
                    "facing": {str(win_sl): round(rw["facing"], 2) if rw else None,
                               str(lose_sl): round(rl["facing"], 2) if rl else None},
                    "px": {"yellow": ym, "orange": om}})
                last_sample = now
            yw = rw["y"] if (rw and 60 <= rw["y"] <= 200) else 192.0
            wx_scr, solid = fs.fighter_x_and_solid(COL_OF[win_sl], yw)
            arrow, arrow_dir = fs.arrow_and_dir()
            if arrow == COL_OF[win_sl] and arrow_dir is not None and arrow_dir != dir_sign:
                dir_sign = int(arrow_dir)
                for k in ("right", "left"):
                    set_cont(wk[k], False)
                    set_cont(lk[k], False)
            fwd = wk["right"] if dir_sign > 0 else wk["left"]
            back = wk["left"] if dir_sign > 0 else wk["right"]
            lk_fwd = lk["right"] if dir_sign > 0 else lk["left"]
            behind = (rw["x"] - rl["x"]) * dir_sign if (rw and rl) else 0.0
            if behind > 160.0:
                set_cont(lk["up"], False)
                set_cont(lk_fwd, True)
                if last_lx is None or abs(rl["x"] - last_lx) > 3.0:
                    last_lx, last_lmove = rl["x"], now
                elif now - last_lmove > 0.40 and now - last_ljump > 0.50:
                    press_hold(lk["jump"], 0.25)
                    last_ljump, last_lmove = now, now
            else:
                set_cont(lk_fwd, False)
                set_cont(lk["up"], True)
            move_dir = dir_sign
            if arrow != COL_OF[win_sl]:
                if rw and rl:
                    dx = (rl["x"] - rw["x"]) * dir_sign
                    if dx > 0:
                        move_dir = dir_sign
                        set_cont(back, False)
                        set_cont(fwd, True)
                    elif dx < 0:
                        move_dir = -dir_sign
                        set_cont(fwd, False)
                        set_cont(back, True)
                    else:
                        move_dir = 0
                        set_cont(fwd, False)
                        set_cont(back, False)
                    if abs(dx) < 56 and now - last_stab > 0.28:
                        press_hold(wk["attack"], 0.12)
                        last_stab = now
                else:
                    set_cont(back, False)
                    set_cont(fwd, True)
            else:
                set_cont(back, False)
                set_cont(fwd, True)
                if rw and rl:
                    dx = (rl["x"] - rw["x"]) * dir_sign
                    if -10 < dx < 58 and now - last_stab > 0.28:
                        press_hold(wk["attack"], 0.12)
                        last_stab = now
                    elif (abs(dx) > 90 and rm in samples and now - last_jump > 1.2):
                        press_hold(wk["jump"], 0.25)
                        last_jump = now
            if rm in samples:
                jw, jl = due_jumps(now, last_jump, last_ljump)
                if jw:
                    press_hold(wk["jump"], 0.25)
                    last_jump = now
                if jl:
                    press_hold(lk["jump"], 0.25)
                    last_ljump = now
            if move_dir != 0 and solid is not None:
                pit = False
                if wx_scr is not None:
                    c0 = min(319, int(wx_scr) + 8) if move_dir > 0 else max(0, int(wx_scr) - 46)
                    c1 = min(320, int(wx_scr) + 46) if move_dir > 0 else max(0, int(wx_scr) - 8)
                    pit = (c1 > c0) and bool((~solid[c0:c1]).any())
                stalled = False
                if rw:
                    if last_wx is None or abs(rw["x"] - last_wx) > 3.0:
                        last_wx, last_move = rw["x"], now
                    elif now - last_move > 0.35:
                        stalled = True
                if (pit or stalled) and now - last_jump > 0.35:
                    press_hold(wk["jump"], 0.28)
                    last_jump = now
                    last_move = now
            time.sleep(0.015)
    finally:
        for k in list(held):
            n.keyup(0, k)
    return [summarize_room(rm, samples[rm]) for rm in TARGET_ROOMS]


def probe_ledges(out_dir, budget_s=70.0):
    fs = s0m.TimedFrameStream(0)
    _wait_frame(fs)
    env = roll.LiveMatchEnv(0, frame_stream=fs, col_of=COL_OF)
    rs = reset.ResetSession(env.reset_env, expected_type_of=TYPE_OF, col_of=COL_OF)
    all_rows = {}
    try:
        for side in ("right", "left"):
            for row in _drive_side(fs, env, rs, side, budget_s):
                if row["samples_n"] > 0:
                    all_rows[row["room"]] = row
    finally:
        for sl in (1, 2):
            for k in slots.KEYS[sl].values():
                try:
                    n.keyup(0, k)
                except Exception:
                    pass
        env.close()
    summary = {}
    for rm in TARGET_ROOMS:
        row = all_rows.get(rm) or summarize_room(rm, [])
        with open(os.path.join(out_dir, f"ledge_rm{rm}.json"), "w") as fh:
            json.dump(row, fh, indent=2)
        summary[str(rm)] = {k: v for k, v in row.items() if k != "samples"}
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("repin", "ledges", "all"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=float, default=70.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.cmd in ("repin", "all"):
        r = probe_repin(a.out)
        print("REPIN:", json.dumps({k: v for k, v in r.items() if k != "samples"}), flush=True)
    if a.cmd in ("ledges", "all"):
        r = probe_ledges(a.out, budget_s=a.budget)
        print("LEDGES:", json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
