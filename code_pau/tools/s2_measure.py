#!/usr/bin/env python3
"""S2 two-slot rollout runner & verifier on pippi (:88, inst/0) per DECISIONS.md (e5b0d2f/2026-12-11).

Drives league.roll.LeagueRunner / run_match for 50 unattended matches against the scripted baseline
anchor + fixed S2 anchor snapshot + frozen snapshot (25% anchor share), saves blind winner screen
labels before reading the match event record, checks both slots driven, 0 false live-match
classifications, and a forced-forfeit control.

Usage:
  ~/nf-p/venv/bin/python3 -u tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50
  ~/nf-p/venv/bin/python3 tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --reuse [--fault ...]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import os
import sys
import time
import traceback
from PIL import Image
import numpy as np

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)
WRAP = os.path.expanduser("~/nf-p/nidroot/wrap-bin")
if os.path.isdir(WRAP) and WRAP not in os.environ.get("PATH", ""):
    os.environ["PATH"] = WRAP + ":" + os.environ.get("PATH", "")
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

from league import agent, fsm, league, metrics, reset, roll, slots   # noqa: E402
from tools import s0_measure as s0m                                    # noqa: E402

REQUIRED_FAULTS = ("blind_mismatch", "slot_not_driven", "false_live", "control_counts_live", "missing_match", "timeout_as_win")
SCRIPTED_LEARNER_ID = "scripted_learner_v1"
SCRIPTED_LEARNER_STEP_START = 1  # fixed phase offset vs opponent-per-match step_idx=0; keeps scripts distinct


class ScriptedLearner:
    """Deterministic S2 plumbing learner (registered S2 harness amendment); no learning, no replay writes."""
    obs_dim = agent.OBS_DIM
    k = agent.DEFAULT_K

    def __init__(self):
        self.step = SCRIPTED_LEARNER_STEP_START

    def act(self, stacked_obs, eps=0.0, rng=None):
        obs = np.asarray(stacked_obs)[-self.obs_dim:]
        out = slots.scripted_action(obs, self.step)
        self.step += 1
        return int(out)

    def train_step(self, *args, **kwargs):
        return {"loss": 0.0}

    def save(self, path):
        return None

    def info(self):
        src = SCRIPTED_LEARNER_ID + "\n" + inspect.getsource(ScriptedLearner)
        return {"id": SCRIPTED_LEARNER_ID, "sha256": hashlib.sha256(src.encode()).hexdigest(),
                "step_start": SCRIPTED_LEARNER_STEP_START}


class S2Env(roll.LiveMatchEnv):
    """LiveMatchEnv subclass capturing blind screen labels, event records, and live checks."""

    def __init__(self, iid, out_dir, frame_stream=None, col_of=None):
        super().__init__(iid=iid, frame_stream=frame_stream, col_of=col_of)
        self.out_dir = out_dir
        self.match_idx = 0
        self.match_active = False
        self._end_idx = -1
        self.bindings = None
        self.cur_room, self.rooms, self.last_rm = 29, [29], 29
        self.blind, self.blind_path = None, None
        self.details, self.false_live_examples, self.paused_saved = [], [], set()
        self.checks = {"start_live_ok": 0, "start_live_n": 0, "end_live_ok": 0, "end_live_n": 0,
                       "steps_audited": 0, "false_live": 0, "paused_steps": 0, "menu_box_frames": 0,
                       "non_arena_steps": 0}

    def _capture_blind(self, trigger):
        """Capture winner screen label and flush blind JSON+PNG to disk BEFORE any event-record read."""
        idx = self.match_idx
        fr = self.fs.frame if self.fs is not None else None
        col, cy, co = "unknown", 0, 0
        if trigger == "rm20":
            time.sleep(0.8)
            for _ in range(12):
                fr = self.fs.frame if self.fs is not None else None
                col, cy, co = self.fs.winner_banner() if self.fs is not None else ("unknown", 0, 0)
                if col != "unknown" or fr is None:
                    break
                time.sleep(0.1)
        png = os.path.join(self.out_dir, f"blind_m{idx:02d}.png")
        if fr is not None:
            Image.fromarray(fr).save(png)
        slot = self._slot_by_col.get(col, "none") if col in ("yellow", "orange") else "none"
        rec = {"match_idx": idx, "trigger": trigger, "blind_colour": col, "blind_winner_slot": slot,
               "banner_px": [int(cy), int(co)], "frame_path": png if fr is not None else None,
               "written_at": time.time()}
        bp = os.path.join(self.out_dir, f"blind_m{idx:02d}.json")
        tmp = bp + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(rec, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, bp)
        self.blind, self.blind_path = rec, bp

    def _audit_live(self, rm, st):
        self.checks["steps_audited"] += 1
        fr = self.fs.frame if self.fs is not None else None
        paused = (fr is not None) and reset.pause_menu_open(fr)
        if fr is not None and reset.menu_box(fr) is not None and not paused:
            self.checks["menu_box_frames"] = self.checks.get("menu_box_frames", 0) + 1
        non_arena = rm is not None and rm not in fsm.ARENA_ROOMS
        if paused:
            self.checks["paused_steps"] += 1
        if non_arena:
            self.checks["non_arena_steps"] += 1
        live_plain = fsm.is_live(rm, st)
        live = fsm.is_live(rm, st, paused=paused)
        if live_plain and (paused or non_arena):
            self.checks["false_live"] += 1
            png = None
            if paused and fr is not None:
                png = os.path.join(self.out_dir, f"paused_m{self.match_idx:02d}_{self.checks['steps_audited']:05d}.png")
                try:
                    Image.fromarray(np.asarray(fr, dtype=np.uint8)).save(png)
                except Exception:
                    png = None
            if len(self.false_live_examples) < 20:
                ex = {"match_idx": self.match_idx, "rm": rm, "paused": paused,
                      "live_plain": bool(live_plain), "live": bool(live),
                      "fighters": {str(sl): bool((st.get(sl) or {}).get("alive")) for sl in (1, 2)}}
                if png:
                    ex["paused_png"] = os.path.basename(png)
                self.false_live_examples.append(ex)

    def read_room(self, prev=None):
        rm = super().read_room(prev=prev)
        self.last_rm = rm
        if self.match_active:
            if rm != self.cur_room and rm in fsm.ARENA_ROOMS:
                self.cur_room = rm
                self.rooms.append(rm)
            if rm == 20 and self.blind is None:
                self._capture_blind("rm20")
        return rm

    def read_fighters(self, bindings=None):
        is_start = bindings is not None and self.ft is None
        st = super().read_fighters(bindings)
        if is_start:
            self.match_active = True
            self.bindings = bindings
            self.cur_room, self.rooms, self.last_rm = 29, [29], 29
            self.blind, self.blind_path = None, None
            self.checks["start_live_n"] += 1
            if all(sl in st and st[sl].get("alive") for sl in (1, 2)) and fsm.is_live(29, st):
                self.checks["start_live_ok"] += 1
        elif self.match_active:
            self._audit_live(self.last_rm, st)
            if self.last_rm not in fsm.ARENA_ROOMS and self._end_idx != self.match_idx:
                self._end_idx = self.match_idx
                self.checks["end_live_n"] += 1
                if not fsm.is_live(self.last_rm, st):
                    self.checks["end_live_ok"] += 1
        return st

    def finish_match(self, streams):
        """Called after blind JSON is on disk; now read the event record (online.log + memory rooms)."""
        idx = self.match_idx
        if self.blind is None:
            self._capture_blind("timeout")
        rows = self.reset_env.poll_log()
        if self.last_rm == 20:
            t0 = time.monotonic()
            while time.monotonic() - t0 < 2.0 and (not rows or rows[-1]["room"] != "rMatchStats"):
                time.sleep(0.05)
                rows.extend(self.reset_env.poll_log())
        names = ["rCastleCenter"] + [r["room"] for r in rows]
        n2i = {v: k for k, v in fsm.ROOM_MAP.items()}
        log_seq = [n2i[n] for n in names if n in n2i]
        end_slot = {int(k): int(v) for k, v in self.bindings["end_room_slot"].items()}
        synthetic_20 = bool(self.last_rm == 20 and (not log_seq or log_seq[-1] != 20))
        if synthetic_20:
            log_seq.append(20)
        ev_w = fsm.has_ended(log_seq, end_slot)
        ev_slot = ev_w if ev_w in (1, 2) else "none"
        mem_seq = self.rooms + ([20] if self.last_rm == 20 else [])
        mem_w = fsm.has_ended(mem_seq, end_slot)
        mem_slot = mem_w if mem_w in (1, 2) else "none"
        blind_slot = self.blind["blind_winner_slot"]
        ev = {"match_idx": idx, "blind_file": os.path.basename(self.blind_path),
              "blind_winner_slot": blind_slot,
              "event_source": "online.log" if not synthetic_20 else "online.log+synthetic_20",
              "synthetic_20": synthetic_20, "log_rooms": names,
              "log_winner_slot": ev_slot, "mem_rooms": mem_seq, "mem_winner_slot": mem_slot,
              "last_rm": self.last_rm, "agreed": bool(blind_slot == ev_slot and mem_slot == ev_slot),
              "streams": {str(sl): len(streams[sl]) for sl in (1, 2)},
              "streams_non_empty": bool(streams[1] and streams[2]),
              "streams_identical": bool(streams[1] == streams[2]),
              "stream_sequences": {str(sl): [int(a) for a in streams[sl]] for sl in (1, 2)},
              "stream_digests": {str(sl): hashlib.sha256(bytes(int(a) for a in streams[sl])).hexdigest()
                                 for sl in (1, 2)},
              "end_room_slot": {str(k): v for k, v in end_slot.items()}}
        with open(os.path.join(self.out_dir, f"event_m{idx:02d}.json"), "w") as fh:
            json.dump(ev, fh, indent=2)
        self.details.append(ev)
        self.match_idx += 1
        self.match_active = False


class S2Dispatcher:
    """Wraps slots.SlotDispatcher to record per-slot action streams and finalize each match."""

    def __init__(self, env):
        self.env = env
        self.inner = slots.SlotDispatcher(env.pid, hold_ms=slots.HOLD_MS)
        self.streams = {1: [], 2: []}

    def apply(self, actions_by_slot, dir_of, now=None):
        for sl in (1, 2):
            if sl in actions_by_slot and actions_by_slot[sl] is not None:
                self.streams[sl].append(int(actions_by_slot[sl]))
        return self.inner.apply(actions_by_slot, dir_of, now=now)

    def release_all(self):
        out = self.inner.release_all()
        if self.env.match_active and (self.streams[1] or self.streams[2]):
            self.env.finish_match({1: list(self.streams[1]), 2: list(self.streams[2])})
            self.streams = {1: [], 2: []}
        return out


def run_forfeit_control(env, rs, out_dir):
    """Forced forfeit via pause/navigate/confirm from a live match must classify aborted, never live/win."""
    b = rs.reset_round(timeout_s=30.0)
    re = env.reset_env
    ft = fsm.Fighters(env.pid)
    for sl in (1, 2):
        r = b["recs"][sl]
        ft.pin(sl, r["addr"], r["id"], r["type"])
    ft.bind_bodies()
    f0 = ft.read()
    start_live = bool(fsm.is_live(29, f0))
    re.press_key("Escape", 0.08)
    t_p, fr, paused = time.monotonic(), None, False
    while time.monotonic() - t_p < 1.5:
        fr = re.read_frame()
        paused = reset.pause_menu_open(fr)
        if paused: break
        time.sleep(0.05)
    st_p = ft.read()
    rm_p = re.read_room()
    live_paused_plain = bool(fsm.is_live(rm_p, st_p, paused=False))
    live_paused = bool(fsm.is_live(rm_p, st_p, paused=paused))
    rooms, log_names = [29], ["rCastleCenter"]
    confirm_t, last_ret = None, 0.0
    t0 = time.monotonic()
    while time.monotonic() - t0 < 12.0:
        log_names.extend(r["room"] for r in re.poll_log())
        rm, fr = re.read_room(), re.read_frame()
        if rm != rooms[-1] and rm in fsm.ARENA_ROOMS:
            rooms.append(rm)
        if rm == 20 and re.last_log_room() == "rMatchStats":
            break
        now = time.monotonic()
        if confirm_t is not None:
            if reset.forfeit_confirm_open(fr) and now - confirm_t > 1.5 and now - last_ret > 0.6:
                re.press_key("Return", 0.08)
                confirm_t = last_ret = now
                time.sleep(0.35)
            else:
                time.sleep(0.06)
            continue
        if reset.forfeit_confirm_open(fr):
            if now - last_ret > 0.5:
                re.press_key("Return", 0.08)
                confirm_t = last_ret = now
                time.sleep(0.35)
            else:
                time.sleep(0.06)
        else:
            ym = reset.pause_highlight_y(fr)
            if reset.menu_box(fr) is None or ym is None:
                time.sleep(0.06)
            elif 109.0 <= ym <= 118.0:
                if now - last_ret > 0.5:
                    re.press_key("Return", 0.08)
                    last_ret = now
                    time.sleep(0.28)
                else:
                    time.sleep(0.06)
            else:
                re.press_key("Down" if ym < 109.0 else "Up", 0.08)
                time.sleep(0.14)
    rm_end = re.read_room()
    st_end = ft.read()
    live_end = bool(fsm.is_live(rm_end, st_end))
    if rm_end == 20 and (not log_names or log_names[-1] != "rMatchStats"):
        t1 = time.monotonic()
        while time.monotonic() - t1 < 2.0 and (not log_names or log_names[-1] != "rMatchStats"):
            time.sleep(0.05)
            log_names.extend(r["room"] for r in re.poll_log())
    n2i = {v: k for k, v in fsm.ROOM_MAP.items()}
    seq = [n2i[n] for n in log_names if n in n2i]
    end_slot = {int(k): int(v) for k, v in b["end_room_slot"].items()}
    if rm_end == 20 and (not seq or seq[-1] != 20):
        seq.append(20)
    w_log = fsm.has_ended(seq, end_slot)
    mem_seq = rooms + ([20] if rm_end == 20 else [])
    w_mem = fsm.has_ended(mem_seq, end_slot)
    ev_winner = w_log if w_log in (1, 2) else "none"
    mem_winner = w_mem if w_mem in (1, 2) else "none"
    outcome = "aborted" if (ev_winner == "none" and mem_winner == "none") else "decided"
    passed = bool(start_live and paused and not live_paused and rm_end == 20 and not live_end
                  and ev_winner == "none" and mem_winner == "none" and outcome == "aborted")
    rec = {"start_live": start_live, "paused": paused, "live_paused_plain": live_paused_plain,
           "live_paused": live_paused, "rm_pause": rm_p, "rm_end": rm_end, "live_end": live_end,
           "log_rooms": log_names, "mem_rooms": mem_seq, "event_winner": ev_winner,
           "mem_winner": mem_winner, "outcome": outcome, "passed": passed}
    with open(os.path.join(out_dir, "control_forfeit.json"), "w") as fh:
        json.dump(rec, fh, indent=2)
    return rec


def verify_s2(raw, fault=None, summary_path=None):
    """Verify 50/50 S2 two-slot gate, blind agreement, live-classification checks, and forfeit control."""
    data = copy.deepcopy(raw)
    matches = data.get("matches", [])
    details = data.get("details", [])
    checks = data.get("checks", {})
    control = data.get("control", {})
    pool_info = data.get("pool", {})

    if fault == "blind_mismatch":
        if details:
            d = details[0]
            d["blind_winner_slot"] = (3 - d["blind_winner_slot"]) if d.get("blind_winner_slot") in (1, 2) else 1
            d["agreed"] = False
    elif fault == "slot_not_driven":
        if details:
            details[0]["streams_non_empty"] = False
            details[0]["streams"] = {"1": 0, "2": 0}
    elif fault == "false_live":
        checks["false_live"] = 1
    elif fault == "control_counts_live":
        control["live_end"] = True
        control["outcome"] = "win"
        control["passed"] = False
    elif fault == "missing_match":
        matches = matches[:-1]
    elif fault == "timeout_as_win":
        hit = False
        for d in details:
            if d.get("log_winner_slot") == "none":
                d["log_winner_slot"], d["mem_winner_slot"], d["agreed"] = 1, 1, False
                hit = True
                break
        if not hit and details:
            details[-1]["log_winner_slot"] = "bogus"

    valid_outcomes = {"win", "loss", "timeout"}
    valid_n = sum(1 for r in matches if r.get("outcome") in valid_outcomes)
    aborted_n = len(matches) - valid_n
    slot_counts = {1: sum(1 for r in matches if r.get("learner_slot") == 1),
                   2: sum(1 for r in matches if r.get("learner_slot") == 2)}
    both_slots = bool(slot_counts[1] >= 5 and slot_counts[2] >= 5)

    agree_n, decided_n, timeout_n, stream_n = 0, 0, 0, 0
    bad_details = []
    for i, d in enumerate(details):
        ev = d.get("log_winner_slot")
        b = d.get("blind_winner_slot")
        m = d.get("mem_winner_slot")
        ok = bool(d.get("agreed") and b == ev and m == ev)
        if ok:
            agree_n += 1
        else:
            bad_details.append(d.get("match_idx", i))
        if ev in (1, 2):
            decided_n += 1
        elif ev == "none":
            timeout_n += 1
        else:
            bad_details.append(("winner", d.get("match_idx", i)))
        if d.get("streams_non_empty") and not d.get("streams_identical"):
            stream_n += 1
        if i < len(matches):
            row = matches[i]
            ls, oc = row.get("learner_slot"), row.get("outcome")
            row_ok = ((ev in (1, 2) and oc in ("win", "loss") and ((oc == "win") == (ev == ls)))
                      or (ev == "none" and oc in ("timeout", "aborted")))
            if not row_ok:
                bad_details.append(("row", i))

    n = len(matches)
    details_ok = (len(details) == n == 50)
    checks_ok = (checks.get("false_live", 0) == 0
                 and checks.get("start_live_n", 0) == n and checks.get("start_live_ok", 0) == n
                 and checks.get("end_live_n", 0) == decided_n and checks.get("end_live_ok", 0) == decided_n)
    control_ok = bool(control.get("passed") and control.get("start_live") and control.get("paused")
                      and not control.get("live_paused") and control.get("rm_end") == 20
                      and not control.get("live_end") and control.get("event_winner") == "none"
                      and control.get("mem_winner") == "none" and control.get("outcome") == "aborted")
    opp_counts = pool_info.get("opp_counts", {})
    pool_ok = bool(float(pool_info.get("anchor_share", 0.0)) == 0.25
                   and opp_counts.get("scripted_anchor", 0) >= 1
                   and opp_counts.get("s2_anchor", 0) >= 1
                   and sum(v for k, v in opp_counts.items() if k not in ("scripted_anchor", "s2_anchor")) >= 1
                   and len(pool_info.get("members", [])) >= 3)
    stream_lens = {sl: [int((d.get("streams") or {}).get(str(sl), 0)) for d in details] for sl in (1, 2)}
    action_streams = {
        "slot1_total_actions": sum(stream_lens[1]),
        "slot2_total_actions": sum(stream_lens[2]),
        "slot1_min_per_match": min(stream_lens[1]) if stream_lens[1] else 0,
        "slot2_min_per_match": min(stream_lens[2]) if stream_lens[2] else 0,
        "slot1_non_empty_matches": sum(1 for v in stream_lens[1] if v > 0),
        "slot2_non_empty_matches": sum(1 for v in stream_lens[2] if v > 0),
        "identical_stream_matches": sum(1 for d in details if d.get("streams_identical")),
        "ok": bool(len(details) > 0 and stream_n == len(details)),
    }
    anchor_matches = sum(1 for r in matches if r.get("is_anchor"))
    gates = {
        "matches_50_of_50": bool(n == 50 and valid_n == 50 and aborted_n == 0 and details_ok),
        "both_slots_dispatched": bool(both_slots),
        "action_streams_both_non_empty_and_distinct": bool(action_streams["ok"]),
        "anchors_25pct_pool": bool(pool_ok),
        "blind_event_agreement_50_of_50": bool(agree_n == len(details) and not bad_details and decided_n >= 1),
        "false_live_zero": bool(checks_ok),
        "forfeit_control_aborted": bool(control_ok),
    }
    passed = bool(all(gates.values()))
    steps = [int(r.get("steps", 0)) for r in matches]
    durs = [float(r.get("duration_s", 0.0)) for r in matches]
    hz = [s / d for s, d in zip(steps, durs) if d > 0.0]
    rebinds = [float(r.get("rebind_ms", 0.0)) for r in matches]
    loop_diag = {
        "steps_total": sum(steps),
        "steps_mean": round(sum(steps) / len(steps), 2) if steps else 0.0,
        "steps_min": min(steps) if steps else 0,
        "steps_max": max(steps) if steps else 0,
        "hz_mean": round(sum(hz) / len(hz), 3) if hz else 0.0,
        "read_drops_total": sum(int(r.get("read_drops", 0)) for r in matches),
        "rebind_ms_total": round(sum(rebinds), 3),
        "rebind_ms_max": round(max(rebinds), 3) if rebinds else 0.0,
    }

    summary = {
        "total_matches": n,
        "valid_outcomes": valid_n,
        "aborted_matches": aborted_n,
        "learner_slot_counts": {"1": slot_counts[1], "2": slot_counts[2], "both_slots_ok": both_slots},
        "both_slots_driven": f"{stream_n}/{len(details)}",
        "action_streams": action_streams,
        "anchor_matches": anchor_matches,
        "anchor_fraction": round(anchor_matches / n, 4) if n else 0.0,
        "blind_event_agreement": f"{agree_n}/{len(details)}",
        "decided_n": decided_n,
        "timeout_n": timeout_n,
        "bad_details": bad_details[:10],
        "live_checks": checks,
        "live_checks_ok": bool(checks_ok),
        "control_forfeit_ok": control_ok,
        "control": control,
        "pool": pool_info,
        "pool_ok": bool(pool_ok),
        "learner_adapter": data.get("learner_adapter"),
        "loop_diagnostics": loop_diag,
        "gates": gates,
        "fault_injected": fault,
        "PASS": passed if fault is None else False,
    }
    print("S2 VERIFY:", json.dumps(summary, indent=2), flush=True)
    if summary_path is not None and fault is None:
        with open(summary_path, "w") as fh:
            json.dump(summary, fh, indent=2)
    if fault is not None:
        if not passed:
            print(f"PLANTED FAULT CAUGHT: {fault}", flush=True)
            sys.exit(2)
        print(f"ERROR: planted fault {fault} NOT caught", flush=True)
        sys.exit(0)
    if not passed:
        sys.exit(1)
    return summary


def _write_failure_artifacts(raw_path, sum_path, exc, matches, details, checks,
                             false_live_examples=None, adapter=None, pool=None):
    """Persist a failure raw record + summary when run_s2 raises before verify_s2."""
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    err = {"type": type(exc).__name__, "message": str(exc), "traceback": tb}
    raw = {"partial": True, "error": err, "matches": matches, "details": details,
           "checks": checks, "false_live_examples": list(false_live_examples or [])[:20],
           "learner_adapter": adapter, "pool": pool}
    valid = sum(1 for r in matches if r.get("outcome") in ("win", "loss", "timeout"))
    summary = {"PASS": False, "partial": True, "error": err, "total_matches": len(matches),
               "valid_outcomes": valid, "aborted_matches": len(matches) - valid,
               "learner_adapter": adapter, "live_checks": checks,
               "false_live_examples": raw["false_live_examples"]}
    for path, obj in ((raw_path, raw), (sum_path, summary)):
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w") as fh:
            json.dump(obj, fh, indent=2)
        os.replace(tmp, path)
    return summary


def run_s2(out_dir, n_matches=50, reuse=False, fault=None, seed=0, learner_kind="scripted"):
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, "s2_raw.json")
    sum_path = os.path.join(out_dir, "s2_summary.json")
    if reuse:
        with open(raw_path) as fh:
            raw = json.load(fh)
        return verify_s2(raw, fault=fault, summary_path=sum_path if fault is None else None)
    if os.path.exists(raw_path) or os.path.exists(os.path.join(out_dir, "matches.jsonl")):
        raise SystemExit(f"out dir {out_dir} is not empty; pass a fresh --out or --reuse")

    pid = fsm.s.pid_of(0)
    fs = s0m.TimedFrameStream(0)
    t0 = time.monotonic()
    while fs.frame is None and time.monotonic() - t0 < 3.0:
        time.sleep(0.02)
    env = S2Env(0, out_dir, frame_stream=fs, col_of={1: "yellow", 2: "orange"})
    disp = S2Dispatcher(env)
    env.dispatcher = disp
    ckpt_dir = os.path.join(out_dir, "checkpoints")
    os.makedirs(ckpt_dir, exist_ok=True)
    anchor_path, frozen_path = os.path.join(ckpt_dir, "s2_anchor.npz"), os.path.join(ckpt_dir, "s2_frozen.npz")
    agent.DoubleDQN(seed=101).save(anchor_path)
    agent.DoubleDQN(seed=202).save(frozen_path)
    pool = league.LeaguePool(anchor_share=0.25, snapshot_every=250)
    pool.register_s2_anchor("s2_anchor", anchor_path, created_match=0)
    pool.add_member(league.Opponent(opp_id="s2_frozen", kind="snapshot", path=frozen_path, is_anchor=False, created_match=0))
    rs = reset.ResetSession(env.reset_env, expected_type_of={1: 155, 2: 244}, col_of={1: "yellow", 2: "orange"})
    learner = ScriptedLearner() if learner_kind == "scripted" else agent.DoubleDQN(seed=seed)
    adapter = learner.info() if hasattr(learner, "info") else {"id": "double_dqn", "sha256": None}
    runner = None
    try:
        runner = roll.LeagueRunner(env, rs, disp, out_dir, learner=learner, pool=pool,
                                   replay=agent.ReplayBuffer(), alarm_tracker=metrics.AlarmTracker(), seed=seed)
        run_summary = runner.run(n_matches)
        control = run_forfeit_control(env, rs, out_dir)
        matches = metrics.load_match_records(runner.matches_jsonl)
        opp_counts = {}
        for r in matches:
            opp_counts[r["opp_id"]] = opp_counts.get(r["opp_id"], 0) + 1
        raw = {
            "pid": pid, "n_matches": int(n_matches), "matches": matches,
            "details": env.details, "checks": env.checks,
            "false_live_examples": env.false_live_examples[:20], "control": control,
            "pool": {"anchor_share": pool.anchor_share,
                     "members": [m.opp_id for m in pool.active_members()], "opp_counts": opp_counts},
            "learner_kind": learner_kind, "learner_adapter": adapter,
            "run_summary": run_summary,
        }
        with open(raw_path, "w") as fh:
            json.dump(raw, fh, indent=2)
        return verify_s2(raw, fault=fault, summary_path=sum_path if fault is None else None)
    except Exception as exc:
        matches = metrics.load_match_records(runner.matches_jsonl) if runner is not None and os.path.exists(runner.matches_jsonl) else []
        opp_counts = {}
        for r in matches:
            opp_counts[r["opp_id"]] = opp_counts.get(r["opp_id"], 0) + 1
        pool_info = {"anchor_share": pool.anchor_share, "members": [m.opp_id for m in pool.active_members()],
                     "opp_counts": opp_counts}
        _write_failure_artifacts(raw_path, sum_path, exc, matches, list(env.details), env.checks,
                                 env.false_live_examples, adapter, pool_info)
        traceback.print_exc()
        raise SystemExit(1)
    finally:
        try:
            disp.release_all()
        except Exception:
            pass
        env.close()


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", required=True)
    r.add_argument("--matches", type=int, default=50)
    r.add_argument("--reuse", action="store_true")
    r.add_argument("--fault", default=None)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--learner", choices=("scripted", "dqn"), default="scripted")
    a = ap.parse_args()
    run_s2(a.out, n_matches=a.matches, reuse=a.reuse, fault=a.fault, seed=a.seed, learner_kind=a.learner)


if __name__ == "__main__":
    main()
