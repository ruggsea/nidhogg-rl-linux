#!/usr/bin/env python3
"""Live S1 50-reset gate runner & verifier on pippi (:88, inst/0) per DECISIONS.md (e5b0d2f).

Usage:
  python3 tools/s1_reset_measure.py run   --out ~/nf-p/pau86/results/s1_reset
  python3 tools/s1_reset_measure.py run   --out ~/nf-p/pau86/results/s1_reset --reuse [--fault ...]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import statistics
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

from league import fsm, reset, slots                    # noqa: E402
from tools import s0_measure as s0m                       # noqa: E402

STATES = ("match_stats", "castle_center", "off_center", "pause_menu", "lobby")
REQUIRED_FAULTS = ("wrong_menu_key", "stale_log_line", "missing_presence", "bad_spawn_x", "changed_type_ids")


def _release_all(pid):
    cmds = [f"ku {k}" for sl in (1, 2) for k in slots.KEYS[sl].values()]
    fsm.n._wait_idle(pid, 1.0); fsm.n._send(pid, "\n".join(cmds)); fsm.n._wait_idle(pid, 1.0)


def _forfeit_to_stats(env, fs):
    """Drive from an arena room (26..33) to rMatchStats (20) using verified pause detectors."""
    t0 = time.monotonic()
    escape_sent, confirm_t = False, None
    while time.monotonic() - t0 < 14.0:
        env.poll_log()
        rm, fr = env.read_room(), fs.frame
        if rm == 20 and env.last_log_room() == "rMatchStats":
            return True
        if rm in fsm.ARENA_ROOMS:
            if confirm_t is not None:
                if reset.forfeit_confirm_open(fr) and time.monotonic() - confirm_t > 1.5:
                    env.press_key("Return", 0.08); confirm_t = time.monotonic(); time.sleep(0.35)
                else:
                    time.sleep(0.06)
                continue
            if not reset.pause_menu_open(fr):
                if not escape_sent:
                    env.press_key("Escape", 0.08); escape_sent = True; time.sleep(0.28)
                else:
                    time.sleep(0.06)
            elif reset.forfeit_confirm_open(fr):
                env.press_key("Return", 0.08); confirm_t = time.monotonic(); time.sleep(0.35)
            else:
                ym = reset.pause_highlight_y(fr)
                if ym is None:
                    time.sleep(0.08)
                elif 109.0 <= ym <= 118.0:
                    env.press_key("Return", 0.08); time.sleep(0.28)
                else:
                    env.press_key("Down" if ym < 109.0 else "Up", 0.08); time.sleep(0.14)
        else:
            time.sleep(0.05)
    return False


def _stage_off_center(pid, env, fs, bindings):
    """Move left spawner across rCastleCenter (29) into rCastleRightA (30) or rCastleLeftA (28)."""
    left_sl = 1 if bindings["dir_of"][1] > 0 else 2
    right_sl = 3 - left_sl
    lk, rk = slots.KEYS[left_sl], slots.KEYS[right_sl]
    ft = fsm.Fighters(pid)
    from tools import identity as ident
    for sl in (1, 2):
        r = bindings["recs"][sl]
        ft.pin(sl, r["addr"], r["id"], r["type"])
    def send(cmd):
        fsm.n._wait_idle(pid, 1.0); fsm.n._send(pid, cmd); fsm.n._wait_idle(pid, 1.0)
    t_st = time.monotonic(); held_rk = None; last_j = last_a = t_st; last_x = None
    arrow_seq, last_arrow, alive_prev = [], None, None
    attacks = jumps = deaths = 0; samples = []; t_trace = t_st
    try:
        send(f"kd {lk['right']}")
        while time.monotonic() - t_st < 40.0:
            env.poll_log(); rm = env.read_room()
            if rm in (28, 30): return rm
            st = ft.read(); rl, rr = st[left_sl]["rec"], st[right_sl]["rec"]
            for sl, rr_cur in ((right_sl, rr), (left_sl, rl)):
                if rr_cur is None or not st[sl].get("alive"):
                    pin = ft.pinned[sl].get("addr") or 0
                    cands = ([r for r in ident.find_type_near(pid, pin, bindings["type_of"][sl])
                              if 50 <= r["y"] <= 250] if pin else [])
                    if not cands:
                        cands = [r for r in ident.census(pid)
                                 if 50 <= r["y"] <= 250 and r["type"] == bindings["type_of"][sl]]
                    if cands:
                        nr = max(cands, key=lambda x: x["id"]); ft.pin(sl, nr["addr"], nr["id"], nr["type"])
                        if sl == right_sl: rr = nr
                        else: rl = nr
            if rr and rr["id"] != ft.pinned[right_sl]["id"]:
                ft.pin(right_sl, rr["addr"], rr["id"], rr["type"])
            alive = (st[left_sl].get("alive"), st[right_sl].get("alive"))
            if alive_prev is not None and alive != alive_prev: deaths += 1
            alive_prev = alive
            arrow_col, arrow_dir = fs.arrow_and_dir()
            if arrow_col != last_arrow:
                arrow_seq.append([round(time.monotonic() - t_st, 2), arrow_col, arrow_dir]); last_arrow = arrow_col
            if time.monotonic() - t_trace >= 1.0:
                samples.append([round(time.monotonic() - t_st, 1), rm, rl and round(rl["x"], 1), rl and round(rl["y"], 1), rr and round(rr["x"], 1), rr and round(rr["y"], 1), alive, arrow_col, held_rk])
                t_trace = time.monotonic()
            if arrow_col == env.col_of[right_sl] and rr:
                print(f"STAGE_ARROW_RIGHT {round(time.monotonic() - t_st, 2)} rm={rm}", flush=True)
                send(f"ku {lk['right']}\n" + (f"ku {held_rk}\n" if held_rk else "") + f"kd {rk['left']}\nkd {lk['left']}")
                t_l = time.monotonic(); last_j2 = t_l
                while time.monotonic() - t_l < 25.0:
                    rm = env.read_room()
                    if rm in (28, 30): return rm
                    if time.monotonic() - last_j2 > 0.85:
                        send(f"kd {rk['jump']}\nkd {lk['jump']}"); time.sleep(0.08); send(f"ku {rk['jump']}\nku {lk['jump']}"); last_j2 = time.monotonic()
                    time.sleep(0.08)
                return env.read_room()
            want_rk = rk["right"] if (rl and rr and (rl["x"] - rr["x"]) > 160.0) else rk["up"]
            if held_rk != want_rk:
                send((f"ku {held_rk}\n" if held_rk else "") + f"kd {want_rk}"); held_rk = want_rk
            if rl and rr and st[left_sl].get("alive") and st[right_sl].get("alive") and abs(rr["x"] - rl["x"]) < 80.0 and abs(rr["y"] - rl["y"]) < 25.0 and time.monotonic() - last_a > 0.22:
                send(f"kd {lk['attack']}"); time.sleep(0.08); send(f"ku {lk['attack']}"); last_a = time.monotonic(); attacks += 1
            if rl and (time.monotonic() - last_j > 0.85 or (last_x is not None and abs(rl["x"] - last_x) < 2.0 and time.monotonic() - last_j > 0.5)):
                send(f"kd {lk['jump']}"); time.sleep(0.10); send(f"ku {lk['jump']}"); last_j = time.monotonic(); jumps += 1
            last_x = rl["x"] if rl else last_x
            time.sleep(0.10)
    finally:
        _release_all(pid)
    rm = env.read_room(); png = f"/tmp/stage_fail_{pid}_{int(time.time())}.png"
    try:
        from PIL import Image
        Image.fromarray(env.read_frame().astype("uint8")).save(png)
    except Exception: png = None
    diag = {"elapsed_s": round(time.monotonic() - t_st, 2), "room": rm, "last_log_room": env.last_log_room(), "png": png, "left_sl": left_sl, "right_sl": right_sl, "attacks": attacks, "jumps": jumps, "deaths": deaths, "arrow_seq": arrow_seq, "samples": samples[-30:]}
    print("STAGE_FAIL", json.dumps(diag), flush=True)
    return rm


def stage_starting_state(state, pid, env, fs, sess, bindings):
    """Deterministically stage Nidhogg into `state` from a verified rCastleCenter reset."""
    for _attempt in range(3):
        if env.read_room() != 29 or reset.pause_menu_open(fs.frame):
            bindings = sess.reset_round(timeout_s=30.0)
        if state == "castle_center":
            env.press_key(slots.KEYS[1]["right"], 0.22)
            time.sleep(0.10)
            env.poll_log()
            if env.read_room() == 29 and not reset.pause_menu_open(fs.frame):
                return bindings, {"start_room": 29, "start_box": False, "start_log_room": env.last_log_room()}
        elif state == "pause_menu":
            env.press_key("Escape", 0.12)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 2.0:
                env.poll_log()
                if reset.pause_menu_open(fs.frame):
                    return bindings, {"start_room": env.read_room(), "start_box": True, "start_log_room": env.last_log_room()}
                time.sleep(0.05)
        elif state == "match_stats":
            if _forfeit_to_stats(env, fs):
                return bindings, {"start_room": 20, "start_box": False, "start_log_room": env.last_log_room()}
        elif state == "lobby":
            if _forfeit_to_stats(env, fs):
                if env.read_room() == 20:
                    env.press_key("Return", 0.12)
                t0 = time.monotonic()
                while time.monotonic() - t0 < 10.0:
                    env.poll_log()
                    if env.read_room() == 4 and reset.wall_x(fs.frame) is not None and env.last_log_room() == "rOnlineLobby":
                        return bindings, {"start_room": 4, "start_box": False, "start_log_room": env.last_log_room()}
                    time.sleep(0.05)
        elif state == "off_center":
            rm = _stage_off_center(pid, env, fs, bindings)
            env.poll_log()
            if rm in (27, 28, 30, 31):
                return bindings, {"start_room": rm, "start_box": False, "start_log_room": env.last_log_room()}
            raise RuntimeError(f"failed to stage starting state {state!r} rm={rm}")
        bindings = sess.reset_round(timeout_s=30.0)
    raise RuntimeError(f"failed to stage starting state {state!r}")


def run_live_fault_checks(env, fs, expected_type_of, col_of):
    """Exercise all 5 planted faults + 2-consecutive-failure ResetFailStop on live ResetSession."""
    fault_results = {}
    sess = reset.ResetSession(env, expected_type_of=expected_type_of, col_of=col_of)
    # 1) wrong_menu_key (from current rCastleCenter)
    try:
        sess.reset_round(timeout_s=10.0, fault="wrong_menu_key")
        fault_results["wrong_menu_key"] = {"caught": False, "exc": None}
    except reset.ResetViolation as exc:
        fault_results["wrong_menu_key"] = {"caught": True, "exc": str(exc)}

    # Ensure clean lobby/arena between fault checks
    sess = reset.ResetSession(env, expected_type_of=expected_type_of, col_of=col_of)
    for flt in ("stale_log_line", "missing_presence", "changed_type_ids"):
        try:
            sess.reset_round(timeout_s=18.0, fault=flt)
            fault_results[flt] = {"caught": False, "exc": None}
        except reset.ResetError as exc:
            fault_results[flt] = {"caught": True, "exc": str(exc)}
        sess.consecutive_failures = 0

    # 2 consecutive unverified resets using bad_spawn_x -> ResetError then ResetFailStop
    fs_sess = reset.ResetSession(env, expected_type_of=expected_type_of, col_of=col_of)
    try:
        fs_sess.reset_round(timeout_s=18.0, fault="bad_spawn_x")
        fault_results["bad_spawn_x"] = {"caught": False, "exc": None}
    except reset.ResetFailStop as exc:
        fault_results["bad_spawn_x"] = {"caught": False, "exc": f"unexpected early fail-stop: {exc}"}
    except reset.ResetError as exc:
        fault_results["bad_spawn_x"] = {"caught": True, "exc": str(exc)}

    fail_stop_check = {"caught": False, "consecutive_failures": fs_sess.consecutive_failures, "exc": None}
    try:
        fs_sess.reset_round(timeout_s=18.0, fault="bad_spawn_x")
    except reset.ResetFailStop as exc:
        fail_stop_check = {"caught": True, "consecutive_failures": fs_sess.consecutive_failures, "exc": str(exc)}
    except reset.ResetError as exc:
        fail_stop_check = {"caught": False, "consecutive_failures": fs_sess.consecutive_failures, "exc": str(exc)}

    # Recover cleanly back to rCastleCenter after fault suite
    rec_sess = reset.ResetSession(env, expected_type_of=expected_type_of, col_of=col_of)
    rec_sess.reset_round(timeout_s=30.0)
    return fault_results, fail_stop_check


def verify_s1_reset(raw, fault=None):
    """Verify 50/50 S1 resets (10x5 states), latency bounds, 5/5 planted faults, and fail-stop."""
    data = copy.deepcopy(raw)
    trials = data.get("trials", [])
    faults = data.get("planted_fault_trials", {})
    fail_stop = data.get("fail_stop_check", {})

    if fault in REQUIRED_FAULTS:
        faults[fault] = {"caught": False, "exc": "planted_fault_uncaught"}
    elif fault == "latency_exceeded":
        for tr in trials:
            tr["latency_s"] = 25.0
    elif fault == "fail_stop_missing":
        fail_stop["caught"] = False

    by_state = {}
    bad_trials = []
    for st in STATES:
        sub = [t for t in trials if t.get("state") == st]
        ok_sub = [t for t in sub if t.get("ok")]
        lats = [float(t["latency_s"]) for t in ok_sub]
        by_state[st] = {
            "ok": len(ok_sub), "n": len(sub),
            "median_s": round(statistics.median(lats), 3) if lats else None,
            "p90_s": round(float(np.percentile(lats, 90)), 3) if lats else None,
            "max_s": round(max(lats), 3) if lats else None,
        }
        for t in ok_sub:
            xs = sorted(float(v) for v in (t.get("spawn_x") or {}).values())
            types_ok = set((t.get("type_of") or {}).values()) == {155, 244}
            spawn_ok = (len(xs) == 2 and abs(xs[0] - reset.SPAWN_LEFT_X) <= reset.SPAWN_TOL
                        and abs(xs[1] - reset.SPAWN_RIGHT_X) <= reset.SPAWN_TOL)
            if not (spawn_ok and types_ok and t.get("rCastleCenter_log_t") is not None):
                bad_trials.append(t.get("idx"))

    all_lats = [float(t["latency_s"]) for t in trials if t.get("ok")]
    med_s = round(statistics.median(all_lats), 3) if all_lats else 999.0
    p90_s = round(float(np.percentile(all_lats, 90)), 3) if all_lats else 999.0
    ok_total = sum(1 for t in trials if t.get("ok"))
    states_ok = all(by_state[st]["ok"] == 10 and by_state[st]["n"] == 10 for st in STATES)
    faults_ok = all(bool(faults.get(f, {}).get("caught")) for f in REQUIRED_FAULTS)
    fail_stop_ok = bool(fail_stop.get("caught"))
    manual_n = int(data.get("manual_interventions", 0))
    lat_ok = med_s <= 10.0 and p90_s <= 20.0
    passed = (len(trials) == 50 and ok_total == 50 and states_ok and not bad_trials
              and lat_ok and manual_n == 0 and faults_ok and fail_stop_ok)

    summary = {
        "total_verified": f"{ok_total}/{len(trials)}",
        "manual_interventions": manual_n,
        "by_state": by_state,
        "latency_s": {"median": med_s, "p90": p90_s, "max": round(max(all_lats, default=0.0), 3),
                      "median_limit_s": 10.0, "p90_limit_s": 20.0, "ok": lat_ok},
        "spawn_band_px": {"left": reset.SPAWN_LEFT_X, "right": reset.SPAWN_RIGHT_X, "tol": reset.SPAWN_TOL},
        "bad_trials": bad_trials,
        "planted_faults": {f: bool(faults.get(f, {}).get("caught")) for f in REQUIRED_FAULTS},
        "fail_stop_2_consecutive": fail_stop_ok,
        "fault_injected": fault,
        "PASS": passed if fault is None else False,
    }
    print("S1 RESET VERIFY:", json.dumps(summary, indent=2), flush=True)
    if fault is not None:
        if not passed:
            print(f"PLANTED FAULT CAUGHT: {fault}", flush=True)
            sys.exit(2)
        print(f"ERROR: planted fault {fault} NOT caught", flush=True)
        sys.exit(0)
    if not passed:
        sys.exit(1)
    return summary


def run_s1_reset(out_dir, reuse=False, fault=None, cycles=10):
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, "s1_reset_raw.json")
    sum_path = os.path.join(out_dir, "s1_reset_summary.json")
    if reuse:
        with open(raw_path) as fh:
            raw = json.load(fh)
        summary = verify_s1_reset(raw, fault=fault)
        with open(sum_path, "w") as fh:
            json.dump(summary, fh, indent=2)
        return summary

    pid = fsm.s.pid_of(0)
    fs = s0m.TimedFrameStream(0)
    t0 = time.monotonic()
    while fs.frame is None and time.monotonic() - t0 < 3.0:
        time.sleep(0.02)
    try:
        env = reset.LiveResetEnv(0, frame_stream=fs, col_of={1: "yellow", 2: "orange"})
        sess = reset.ResetSession(env, expected_type_of={1: 155, 2: 244}, col_of={1: "yellow", 2: "orange"})
        bindings = sess.reset_round(timeout_s=30.0)
        trials = []
        idx = 0
        for cyc in range(int(cycles)):
            for st in STATES:
                bindings, meta = stage_starting_state(st, pid, env, fs, sess, bindings)
                res = sess.reset_round(timeout_s=30.0)
                bindings = res
                row = {
                    "idx": idx, "cycle": cyc, "state": st, **meta,
                    "ok": bool(res["ok"]), "latency_s": float(res["latency_s"]),
                    "spawn_x": res["spawn_x"], "type_of": res["type_of"],
                    "dir_of": res["dir_of"], "rCastleCenter_log_t": res["rCastleCenter_log_t"],
                }
                trials.append(row)
                print(f"[{idx+1:2d}/{int(cycles)*len(STATES)}] cyc={cyc} state={st:13s} "
                      f"rm={meta['start_room']}->29 lat={res['latency_s']:5.2f}s "
                      f"spawn={res['spawn_x']} type={res['type_of']}", flush=True)
                idx += 1
        fault_trials, fail_stop = run_live_fault_checks(env, fs, {1: 155, 2: 244}, {1: "yellow", 2: "orange"})
        raw = {
            "pid": pid, "cycles": int(cycles), "states": list(STATES),
            "manual_interventions": 0, "trials": trials,
            "planted_fault_trials": fault_trials, "fail_stop_check": fail_stop,
        }
        with open(raw_path, "w") as fh:
            json.dump(raw, fh, indent=2)
        summary = verify_s1_reset(raw, fault=fault)
        with open(sum_path, "w") as fh:
            json.dump(summary, fh, indent=2)
        return summary
    finally:
        _release_all(pid)
        fs.close()


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", required=True)
    r.add_argument("--reuse", action="store_true")
    r.add_argument("--fault", default=None)
    r.add_argument("--cycles", type=int, default=10)
    a = ap.parse_args()
    run_s1_reset(a.out, reuse=a.reuse, fault=a.fault, cycles=a.cycles)


if __name__ == "__main__":
    main()
