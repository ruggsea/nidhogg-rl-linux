"""league/reset.py - evidence-driven reset_round() FSM and 4-part post-reset verification.

Built per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f + d625ba3):
  * Escape-once rule: Escape is allowed at most once from an unpaused arena (26..33); menu
    navigation uses Up/Down + evidence-checked Return only (never a 2nd Escape).
  * Pre-Return gate: Return is sent only when screen detectors AND online.log agree.
  * 4-part verification: post-reset rCastleCenter online.log timestamp, room==29 + 1/1 live
    presence, settled spawn_x in {936.7, 1063.0} +- 10 px, unchanged character type IDs.
  * Fail-stop: 2 consecutive unverified resets raise ResetFailStop.
"""
from __future__ import annotations

import os, time
import numpy as np
from league import fsm, slots

SPAWN_LEFT_X, SPAWN_RIGHT_X, SPAWN_TOL = slots.SPAWN_LEFT_X, slots.SPAWN_RIGHT_X, slots.SPAWN_TOL
PAD_OFFSET_FRAC = 0.333
ALLOWED_MENU_KEYS = frozenset({"Escape", "Up", "Down", "Return"})


class ResetError(RuntimeError): pass
class ResetViolation(ResetError): pass
class ResetFailStop(ResetError): pass


def _require_types(expected_type_of):
    if expected_type_of is None or set(expected_type_of) != {1, 2}:
        raise ValueError("key-proven expected_type_of {1: t1, 2: t2} is required")
    return expected_type_of

def menu_box(frame):
    """Return (top, bot, bar_y) for a dark menu box on a 320x200 RGB frame, or None."""
    if frame is None: return None
    lum = frame.mean(axis=2)
    rows = np.nonzero((lum < 30).mean(axis=1) > 0.55)[0]
    if len(rows) < 15: return None
    groups = [g for g in np.split(rows, np.nonzero(np.diff(rows) > 12)[0] + 1) if len(g) >= 15]
    if not groups: return None
    g = max(groups, key=len)
    top, bot = int(g.min()), int(g.max())
    if not (30 <= bot - top <= 90): return None
    cand = np.nonzero(((lum[top:bot + 1] > 55) & (lum[top:bot + 1] < 215)).mean(axis=1) > 0.55)[0]
    if not len(cand): return top, bot, None
    bar = max(np.split(cand, np.nonzero(np.diff(cand) > 2)[0] + 1), key=len)
    return (top, bot, int(top + bar.mean())) if (3 <= len(bar) <= 20) else (top, bot, None)

def pause_highlight_y(frame):
    """Return pause-menu highlight y (109..118 = FORFEIT) in rows 85..142, cols 85..120."""
    if frame is None: return None
    ys = np.where((frame[85:142, 85:120].max(axis=2) > 15).sum(axis=1) >= 25)[0]
    return float(85 + ys.mean()) if len(ys) else None

def wall_x(frame):
    """Return central READY-screen light-grey wall x, or None."""
    if frame is None: return None
    r, g, b = frame[:, :, 0].astype(int), frame[:, :, 1].astype(int), frame[:, :, 2].astype(int)
    light = (r > 150) & (r < 235) & (np.abs(r - g) < 18) & (np.abs(g - b) < 18)
    cols = np.nonzero(light[int(frame.shape[0] * 0.05):int(frame.shape[0] * 0.55), :].mean(axis=0) > 0.6)[0]
    if len(cols) < 8: return None
    return float(max(np.split(cols, np.nonzero(np.diff(cols) > 4)[0] + 1), key=len).mean())

def fighter_screen_x(frame, colour):
    """Return upper-body x centroid for 'yellow' or 'orange' fighter, or None."""
    if frame is None: return None
    h = int(frame.shape[0] * 0.62)
    r, g, b = frame[:h, :, 0].astype(int), frame[:h, :, 1].astype(int), frame[:h, :, 2].astype(int)
    m = ((r > 220) & (g > 220) & (b < 60)) if colour == "yellow" else (
        (r > 220) & (g > 120) & (g < 185) & (b > 30) & (b < 95))
    xs = np.nonzero(m)[1]
    return float(xs.mean()) if len(xs) > 20 else None


def on_stage_select(frame):
    return (frame is not None and menu_box(frame) is None and wall_x(frame) is None
            and fighter_screen_x(frame, "yellow") is None and fighter_screen_x(frame, "orange") is None)


def verify_reset(reset_t0, log_events, room_idx, fighters_state, expected_type_of=None, log_monotone=True):
    """Verify all 4 S1 post-reset conditions. Returns (ok, reasons, bindings)."""
    reasons = []
    if not log_monotone:
        reasons.append("non_monotone_log")
    cc_events = [e for e in log_events if e.get("room") == "rCastleCenter" and e.get("wall_t", 0.0) >= reset_t0]
    if not cc_events:
        reasons.append("missing_post_reset_rCastleCenter_log")
    if room_idx != 29:
        reasons.append(f"room_not_29:{room_idx}")
    if set(fighters_state.keys()) != {1, 2} or not all(fighters_state[sl].get("alive") for sl in (1, 2)):
        reasons.append("fighter_presence_not_1_1")
        return False, reasons, None
    r1, r2 = fighters_state[1].get("rec"), fighters_state[2].get("rec")
    if r1 is None or r2 is None:
        reasons.append("missing_fighter_record")
        return False, reasons, None
    xs_sorted = sorted([float(r1["x"]), float(r2["x"])])
    if abs(xs_sorted[0] - SPAWN_LEFT_X) > SPAWN_TOL or abs(xs_sorted[1] - SPAWN_RIGHT_X) > SPAWN_TOL:
        reasons.append(f"spawn_x_out_of_band:{xs_sorted}")
    if r1["y"] < 186.0 or r2["y"] < 186.0:
        reasons.append(f"fighters_not_settled_y:{(r1['y'], r2['y'])}")
    if expected_type_of is not None:
        for sl, rec in ((1, r1), (2, r2)):
            if rec["type"] != expected_type_of[sl]:
                reasons.append(f"type_mismatch_slot_{sl}")
    if reasons:
        return False, reasons, None
    dir_of, end_room_of, end_room_slot = slots.bind_match_dirs({1: r1["x"], 2: r2["x"]})
    return True, [], {
        "spawn_x": {1: r1["x"], 2: r2["x"]}, "type_of": {1: r1["type"], 2: r2["type"]},
        "recs": {sl: {"addr": r.get("addr", 0), "id": r["id"], "type": r["type"]} for sl, r in ((1, r1), (2, r2))},
        "dir_of": dir_of, "end_room_of": end_room_of, "end_room_slot": end_room_slot,
        "rCastleCenter_log_t": cc_events[-1].get("t"),
    }


def _inject_fault(fault, fighters):
    if fault == "missing_presence" and 2 in fighters:
        return {**fighters, 2: {**fighters[2], "alive": False}}
    if fault == "bad_spawn_x" and 1 in fighters and fighters[1].get("rec"):
        return {**fighters, 1: {**fighters[1], "rec": {**fighters[1]["rec"], "x": 500.0}}}
    if fault == "changed_type_ids" and 1 in fighters and fighters[1].get("rec"):
        return {**fighters, 1: {**fighters[1], "rec": {**fighters[1]["rec"], "type": 999}}}
    return fighters


class LiveResetEnv:
    """Default pippi backend bridging fsm, nidlinux, and an async FrameStream."""

    def __init__(self, iid=0, frame_stream=None, col_of=None):
        self.iid, self.pid = iid, fsm.s.pid_of(iid)
        self.fs, self.col_of = frame_stream, col_of or {1: "yellow", 2: "orange"}
        self.tailer = fsm.LogTailer(iid)
        self._last_room = None
        rows, _ = fsm.online_log(iid)
        self._last_log_room = rows[-1]["room"] if rows else None

    def now(self): return time.monotonic()
    def sleep(self, sec): time.sleep(sec)
    def last_log_room(self): return self._last_log_room
    def log_monotone(self): return self.tailer.monotone

    def read_room(self):
        self._last_room = fsm.room(self.iid, prev=self._last_room, filter_zero=True)
        return self._last_room

    def poll_log(self):
        wt = self.now()
        out = [{**r, "wall_t": wt} for r in self.tailer.poll()]
        if out:
            self._last_log_room = out[-1]["room"]
        return out

    def read_frame(self):
        if self.fs is not None and self.fs.frame is not None:
            return self.fs.frame
        p = f"/tmp/nid_rst_{self.iid}.png"
        fr = fsm.s.frame(self.iid, p)
        try: os.unlink(p)
        except OSError: pass
        return fr

    def press_key(self, keysym, hold_s=0.12):
        fsm.n._wait_idle(self.pid, 1.0); fsm.n._send(self.pid, f"kd {keysym}")
        fsm.n._wait_idle(self.pid, 1.0); self.sleep(hold_s)
        fsm.n._send(self.pid, f"ku {keysym}"); fsm.n._wait_idle(self.pid, 1.0)

    def read_fighters(self, expected_type_of):
        t_map = _require_types(expected_type_of)
        from tools import identity as ident
        recs = [r for r in ident.census(self.pid) if 50 <= r["y"] <= 250]
        by_t = {t: max([r for r in recs if r["type"] == t], key=lambda r: r["id"])
                for t in set(t_map.values()) if any(r["type"] == t for r in recs)}
        if len(by_t) < 2:
            return {}
        ft = fsm.Fighters(self.pid)
        for sl in (1, 2):
            if t_map[sl] not in by_t: return {}
            r = by_t[t_map[sl]]
            ft.pin(sl, r["addr"], r["id"], r["type"])
        return ft.read()


class ResetSession:
    """Evidence-driven reset_round() runner with Escape-once guard and 2-failure fail-stop."""

    def __init__(self, env, expected_type_of, col_of=None):
        self.env, self.expected_type_of, self.consecutive_failures = env, _require_types(expected_type_of), 0
        self.col_of = dict(col_of or getattr(env, "col_of", None) or {1: "yellow", 2: "orange"})

    def reset_round(self, timeout_s=25.0, fault=None):
        t0, log_events, escape_used, log_seen = self.env.now(), [], False, False

        def collect():
            nonlocal log_seen
            evs = self.env.poll_log()
            if evs:
                log_events.extend(evs)
                log_seen = log_seen or any(e.get("room") == "rCastleCenter" for e in evs)

        def send_checked(key, room_idx, frame, allow_enter_rooms=None, screen_ok=False):
            nonlocal escape_used
            if fault == "wrong_menu_key":
                key = "Escape" if (escape_used or room_idx not in fsm.ARENA_ROOMS) else "Left"
            if key not in ALLOWED_MENU_KEYS:
                raise ResetViolation(f"disallowed menu key {key!r} at room {room_idx}")
            if key == "Escape":
                if escape_used or room_idx not in fsm.ARENA_ROOMS or menu_box(frame) is not None:
                    raise ResetViolation(f"refused unsafe/duplicate Escape (used={escape_used}, room={room_idx})")
                escape_used = True
            elif key == "Return":
                if allow_enter_rooms is None or room_idx not in allow_enter_rooms or not screen_ok:
                    raise ResetViolation(f"refused Return on unverified screen (room={room_idx}, ok={screen_ok})")
                if room_idx in fsm.ARENA_ROOMS and not (lambda y: y is not None and 109.0 <= y <= 118.0)(pause_highlight_y(frame)):
                    raise ResetViolation("refused Return in arena pause without FORFEIT highlight")
                if room_idx in (2, 3) and not (lambda b: b is not None and b[2] is not None and b[2] <= b[0] + 24)(menu_box(frame)):
                    raise ResetViolation("refused Return on non-VERSUS menu row")
                if room_idx in fsm.LOGGED_ROOMS:
                    want = {fsm.ROOM_MAP[r] for r in allow_enter_rooms if r in fsm.ROOM_MAP}
                    if self.env.last_log_room() not in want:
                        raise ResetViolation(f"refused Return: log={self.env.last_log_room()} not in {want}")
            self.env.press_key(key, 0.12)

        def park_on_ready(frame):
            if fault == "wrong_menu_key":
                send_checked("Return", 4, frame, allow_enter_rooms={17}, screen_ok=False)
            wx = wall_x(frame)
            if wx is None: return False
            pad_x = {"yellow": wx - PAD_OFFSET_FRAC * 320.0, "orange": wx + PAD_OFFSET_FRAC * 320.0}
            for sl in (1, 2):
                col = self.col_of[sl]
                for _ in range(16):
                    fx = fighter_screen_x(self.env.read_frame(), col)
                    if fx is None: return False
                    diff = pad_x[col] - fx
                    if abs(diff) <= 8.0: break
                    ks = slots.KEYS[sl]["right" if diff > 0 else "left"]
                    self.env.press_key(ks, min(0.28, max(0.05, abs(diff) / 550.0))); self.env.sleep(0.08)
            t_hold = self.env.now()
            while self.env.now() - t_hold < 2.2:
                collect()
                if self.env.read_room() == 17: return True
                self.env.sleep(0.15)
            return self.env.read_room() == 17

        last_reasons = ["timeout"]
        while self.env.now() - t0 < timeout_s:
            collect()
            rm, fr = self.env.read_room(), self.env.read_frame()
            box = menu_box(fr)
            if rm in fsm.ARENA_ROOMS and not (rm == 29 and log_seen):
                if box is None:
                    send_checked("Escape", rm, fr); self.env.sleep(0.45)
                else:
                    escape_used = True
                    ym = pause_highlight_y(fr)
                    if ym is None:
                        self.env.sleep(0.15)
                    elif not (109.0 <= ym <= 118.0):
                        send_checked("Down" if ym < 109.0 else "Up", rm, fr); self.env.sleep(0.25)
                    elif fault == "wrong_menu_key" or self.env.last_log_room() in {fsm.ROOM_MAP[r] for r in fsm.ARENA_ROOMS if r in fsm.ROOM_MAP}:
                        send_checked("Return", rm, fr, allow_enter_rooms=fsm.ARENA_ROOMS, screen_ok=True); self.env.sleep(0.45)
                    else:
                        self.env.sleep(0.05)
            elif rm == 20:
                if fault == "wrong_menu_key" or (box is None and self.env.last_log_room() == "rMatchStats"):
                    send_checked("Return", rm, fr, allow_enter_rooms={20}, screen_ok=(box is None)); self.env.sleep(0.50)
                else:
                    self.env.sleep(0.05)
            elif rm in (2, 3):
                if box is not None and box[2] is not None:
                    if box[2] > box[0] + 24:
                        send_checked("Up", rm, fr); self.env.sleep(0.25)
                    else:
                        send_checked("Return", rm, fr, allow_enter_rooms={2, 3}, screen_ok=True); self.env.sleep(0.50)
                else: self.env.sleep(0.15)
            elif rm == 4:
                park_on_ready(fr)
            elif rm == 17:
                if fault == "wrong_menu_key" or (on_stage_select(fr) and self.env.last_log_room() == "rLevelSelect"):
                    send_checked("Return", rm, fr, allow_enter_rooms={17}, screen_ok=on_stage_select(fr)); self.env.sleep(0.80)
                else:
                    self.env.sleep(0.05)
            elif rm == 29 and log_seen:
                fighters = _inject_fault(fault, self.env.read_fighters(self.expected_type_of))
                events_eval = [] if fault == "stale_log_line" else log_events
                ok, reasons, bindings = verify_reset(t0, events_eval, rm, fighters, self.expected_type_of, self.env.log_monotone())
                if ok:
                    self.consecutive_failures = 0
                    return {"ok": True, "latency_s": round(self.env.now() - t0, 3), **bindings}
                last_reasons = reasons; self.env.sleep(0.15)
            else:
                self.env.sleep(0.10)

        self.consecutive_failures += 1
        if self.consecutive_failures >= 2:
            raise ResetFailStop(f"2 consecutive unverified resets ({last_reasons})")
        raise ResetError(f"reset_round unverified: {last_reasons}")
