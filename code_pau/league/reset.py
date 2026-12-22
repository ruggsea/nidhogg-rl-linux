"""Evidence-driven reset_round() FSM and 4-part post-reset verification (PLAN_SELFPLAY.md d625ba3, DECISIONS.md e5b0d2f)."""
from __future__ import annotations
import os, time, json
import numpy as np
from league import fsm, slots
SPAWN_LEFT_X, SPAWN_RIGHT_X, SPAWN_TOL = slots.SPAWN_LEFT_X, slots.SPAWN_RIGHT_X, slots.SPAWN_TOL
PAD_OFFSET_FRAC = 0.333
ALLOWED_MENU_KEYS = frozenset({"Escape", "Up", "Down", "Return"})
class ResetError(RuntimeError): pass
class ResetViolation(ResetError): pass
class ResetFailStop(ResetError): pass
def _require_types(expected_type_of):
    if expected_type_of is None or set(expected_type_of) != {1, 2}: raise ValueError("key-proven expected_type_of {1: t1, 2: t2} is required")
    return expected_type_of
def _dark_span(row_mask, lo_h, hi_h):
    rows = np.nonzero(row_mask > 0.55)[0]
    groups = [g for g in np.split(rows, np.nonzero(np.diff(rows) > 12)[0] + 1) if len(g) >= 15]
    if not groups: return None
    g = max(groups, key=len)
    top, bot = int(g.min()), int(g.max())
    return (top, bot) if lo_h <= bot - top <= hi_h else None
def _norm_dim(frame):
    m = int(frame.max()) if frame is not None else 0
    return np.clip(frame.astype(np.float32) * (255.0 / m), 0, 255).astype(np.uint8) if 0 < m < 90 else frame
def _confirm_yes(frame): return (int((frame[120:135, 165:220].min(axis=2) > 35).sum()) >= 10 and int((frame[120:145, 165:220].min(axis=2) > 35).sum()) >= 40 and int((frame[55:85, 115:205].min(axis=2) > 35).sum()) < 20)
def menu_box(frame):
    if frame is None: return None
    lum = frame.mean(axis=2)
    sp = _dark_span((lum < 30).mean(axis=1), 30, 90); out = None
    if sp is not None:
        top, bot = sp; cand = np.nonzero(((lum[top:bot + 1] > 55) & (lum[top:bot + 1] < 215)).mean(axis=1) > 0.55)[0]
        bar = max(np.split(cand, np.nonzero(np.diff(cand) > 2)[0] + 1), key=len) if len(cand) else []
        out = (top, bot, int(top + bar.mean())) if 3 <= len(bar) <= 20 else None
        if out is None and max(float((lum[top:bot + 1, 10:65] < 30).mean()), float((lum[top:bot + 1, 255:310] < 30).mean())) < 0.35: out = (top, bot, None)
        if out is not None and _menu_geo(out): return out
    m_all = int(frame.max())
    for fn, thr in ((frame, 14),) + (((_norm_dim(frame), 28),) if 0 < m_all < 90 else ()):
        sp = _dark_span((fn[:, 102:218].max(axis=2) <= thr).mean(axis=1), 30, 110)
        if sp is not None:
            y0, y1 = sp[0], sp[1] + 1
            if max(float((fn[y0:y1, 10:70].max(axis=2) <= thr).mean()), float((fn[y0:y1, 250:310].max(axis=2) <= thr).mean())) < 0.35:
                ym = pause_highlight_y(frame)
                if ym is not None or _confirm_yes(fn): out2 = (sp[0], sp[1], int(round(ym)) if ym is not None else None); return out2 if _menu_geo(out2) else out
    return out
def pause_highlight_y(frame):
    if frame is None: return None
    m_all = int(frame.max()); s1, s2 = frame[85:142, 85:112].astype(float), frame[85:142, 228:236].astype(float)
    if 0 < m_all < 90:
        bg = min(float(np.percentile(s1.mean(axis=2), 25)), float(np.percentile(s2.mean(axis=2), 25)))
        lo, hi, tol = bg + max(0.9, 0.03 * m_all), 180.0, 4.0
    else: lo, hi, tol = 9.0, 180.0, 6.0
    m = lambda s: ((s.max(axis=2) - s.min(axis=2) <= tol) & (s.mean(axis=2) >= lo) & (s.mean(axis=2) <= hi)).mean(axis=1) > 0.75
    ys = np.where(m(s1) & m(s2))[0]; groups = [g for g in np.split(ys, np.nonzero(np.diff(ys) > 2)[0] + 1) if len(g) >= 4]
    bars = [g for g in groups if len(g) <= 12]; sel = bars if (0 < m_all < 90 or bars) else groups
    return float(85 + max(sel, key=len).mean()) if sel else None
def _menu_geo(b): return bool(b and b[0] <= 60 and b[1] >= 115 and b[1] - b[0] >= 55)
def forfeit_confirm_open(frame):
    b = menu_box(frame) if frame is not None else None
    return bool(_menu_geo(b) and b[2] is None and pause_highlight_y(frame) is None and _confirm_yes(_norm_dim(frame)))
def pause_menu_open(frame):
    b = menu_box(frame) if frame is not None else None
    return bool(_menu_geo(b) and (pause_highlight_y(frame) is not None or forfeit_confirm_open(frame)))
def reset_fail_debug(env, frame, reasons, t0):
    pid = getattr(env, "pid", "x"); p = f"/tmp/reset_fail_{pid}_{int(time.time() * 1000)}.png"
    try: from PIL import Image; Image.fromarray(np.asarray(frame).astype(np.uint8)).save(p)
    except Exception: p = None
    info = {"pid": pid, "reasons": list(reasons), "elapsed_s": round(env.now() - t0, 3), "png": p, "room": env.read_room() if hasattr(env, "read_room") else None, "last_log_room": env.last_log_room() if hasattr(env, "last_log_room") else None, "menu_box": menu_box(frame), "ym": pause_highlight_y(frame), "pause": pause_menu_open(frame), "confirm": forfeit_confirm_open(frame), "title": title_attract_screen(frame), "recs_n": getattr(env, "_last_recs_n", None), "escape_used": getattr(env, "_escape_used", None)}
    print("RESET_FAIL", json.dumps(info), flush=True)
def title_attract_screen(frame):
    if frame is None or frame.shape[0] < 200 or frame.shape[1] < 320 or menu_box(frame) is not None or wall_x(frame) is not None: return False
    a = frame.astype(int); lum = a.mean(axis=2)
    return bool(lum[110:145].mean() < 25.0 and (a[:110].min(axis=2) > 150).sum() >= 1000)
def title_recovery_ready(frame, recs_n): return int(recs_n or 0) == 0 and title_attract_screen(frame)
def wall_x(frame):
    if frame is None or float((frame[:25].min(axis=2) > 235).mean()) > 0.30: return None
    r, g, b = frame[:, :, 0].astype(int), frame[:, :, 1].astype(int), frame[:, :, 2].astype(int); light = (r > 150) & (r < 235) & (np.abs(r - g) < 18) & (np.abs(g - b) < 18)
    cols = np.nonzero(light[int(frame.shape[0] * 0.05):int(frame.shape[0] * 0.55), :].mean(axis=0) > 0.6)[0]
    if len(cols) < 8: return None
    return float(max(np.split(cols, np.nonzero(np.diff(cols) > 4)[0] + 1), key=len).mean())
def fighter_screen_x(frame, colour, y_band=None):
    if frame is None: return None
    y0, y1 = y_band or (0, int(frame.shape[0] * 0.62))
    r, g, b = frame[y0:y1, :, 0].astype(int), frame[y0:y1, :, 1].astype(int), frame[y0:y1, :, 2].astype(int)
    m = ((r > 220) & (g > 220) & (b < 60)) if colour == "yellow" else ((r > 220) & (g > 120) & (g < 185) & (b > 30) & (b < 95))
    xs = np.nonzero(m)[1]
    return float(np.median(xs)) if len(xs) > 20 else None
def on_stage_select(frame): return (frame is not None and menu_box(frame) is None and wall_x(frame) is None and fighter_screen_x(frame, "yellow") is None and fighter_screen_x(frame, "orange") is None)
def verify_reset(reset_t0, log_events, room_idx, fighters_state, expected_type_of=None, log_monotone=True):
    reasons = []
    if not log_monotone: reasons.append("non_monotone_log")
    cc_events = [e for e in log_events if e.get("room") == "rCastleCenter" and e.get("wall_t", 0.0) >= reset_t0]
    if not cc_events: reasons.append("missing_post_reset_rCastleCenter_log")
    if room_idx != 29: reasons.append(f"room_not_29:{room_idx}")
    if set(fighters_state.keys()) != {1, 2} or not all(fighters_state[sl].get("alive") for sl in (1, 2)):
        return False, reasons + ["fighter_presence_not_1_1"], None
    r1, r2 = fighters_state[1].get("rec"), fighters_state[2].get("rec")
    if r1 is None or r2 is None: return False, reasons + ["missing_fighter_record"], None
    xs_sorted = sorted([float(r1["x"]), float(r2["x"])])
    if abs(xs_sorted[0] - SPAWN_LEFT_X) > SPAWN_TOL or abs(xs_sorted[1] - SPAWN_RIGHT_X) > SPAWN_TOL:
        reasons.append(f"spawn_x_out_of_band:{xs_sorted}")
    if r1["y"] < 186.0 or r2["y"] < 186.0: reasons.append(f"fighters_not_settled_y:{(r1['y'], r2['y'])}")
    if expected_type_of is not None and (r1["type"] == r2["type"] or {r1["type"], r2["type"]} != set(expected_type_of.values())): reasons.append("type_mismatch")
    if reasons: return False, reasons, None
    dir_of, end_room_of, end_room_slot = slots.bind_match_dirs({1: r1["x"], 2: r2["x"]})
    return True, [], {"spawn_x": {1: r1["x"], 2: r2["x"]}, "type_of": {1: r1["type"], 2: r2["type"]}, "recs": {sl: {"addr": r.get("addr", 0), "id": r["id"], "type": r["type"]} for sl, r in ((1, r1), (2, r2))}, "dir_of": dir_of, "end_room_of": end_room_of, "end_room_slot": end_room_slot, "rCastleCenter_log_t": cc_events[-1].get("t")}
def _inject_fault(fault, fighters):
    if fault == "missing_presence" and 2 in fighters: return {**fighters, 2: {**fighters[2], "alive": False}}
    if fault == "bad_spawn_x" and 1 in fighters and fighters[1].get("rec"): return {**fighters, 1: {**fighters[1], "rec": {**fighters[1]["rec"], "x": 500.0}}}
    if fault == "changed_type_ids" and 1 in fighters and fighters[1].get("rec"): return {**fighters, 1: {**fighters[1], "rec": {**fighters[1]["rec"], "type": 999}}}
    return fighters
class LiveResetEnv:
    def __init__(self, iid=0, frame_stream=None, col_of=None):
        self.iid, self.pid = iid, fsm.s.pid_of(iid); self.fs, self.col_of = frame_stream, col_of or {1: "yellow", 2: "orange"}
        self.tailer = fsm.LogTailer(iid); self._near_addr = None; self._last_room = None
        rows, _ = fsm.online_log(iid); self._last_log_room = rows[-1]["room"] if rows else None
    def now(self): return time.monotonic()
    def sleep(self, sec): time.sleep(sec)
    def last_log_room(self): return self._last_log_room
    def log_monotone(self): return self.tailer.monotone
    def read_room(self): self._last_room = fsm.which_room(self.iid, prev=self._last_room); return self._last_room
    def poll_log(self):
        out = [{**r, "wall_t": self.now()} for r in self.tailer.poll()]
        if out: self._last_log_room = out[-1]["room"]
        return out
    def read_frame(self):
        if self.fs is not None and self.fs.frame is not None: return self.fs.frame
        p = f"/tmp/nid_rst_{self.iid}.png"
        fr = fsm.s.frame(self.iid, p)
        try: os.unlink(p)
        except OSError: pass
        return fr
    def wait_frame(self):
        t_end = time.time() + 0.5; ts = getattr(self.fs, "frame_ts", 0.0) if self.fs is not None else 0.0
        while ts and self.fs is not None and time.time() < t_end and getattr(self.fs, "frame_ts", 0.0) <= ts: time.sleep(0.005)
    def press_key(self, keysym, hold_s=0.12):
        fsm.n._wait_idle(self.pid, 1.0); fsm.send_pinned(self.pid, f"kd {keysym}")
        fsm.n._wait_idle(self.pid, 1.0); self.sleep(hold_s)
        fsm.send_pinned(self.pid, f"ku {keysym}"); fsm.n._wait_idle(self.pid, 1.0); self.wait_frame()
    def press_pair(self, p1, p2):
        (k1, d1), (k2, d2) = p1, p2
        fsm.n._wait_idle(self.pid, 1.0); fsm.send_pinned(self.pid, f"kd {k1}\nkd {k2}")
        fsm.n._wait_idle(self.pid, 1.0); self.sleep(min(d1, d2))
        first, second = (k1, k2) if d1 <= d2 else (k2, k1)
        fsm.send_pinned(self.pid, f"ku {first}"); fsm.n._wait_idle(self.pid, 1.0)
        if abs(d1 - d2) > 0.01: self.sleep(abs(d1 - d2))
        fsm.send_pinned(self.pid, f"ku {second}"); fsm.n._wait_idle(self.pid, 1.0); self.wait_frame()
    def read_fighters(self, expected_type_of):
        t_map = _require_types(expected_type_of)
        from tools import identity as ident; recs = None
        def gather(recs):
            self._last_recs_n = len(recs)
            by_t = {t: max([r for r in recs if r["type"] == t], key=lambda r: r["id"]) for t in set(t_map.values()) if any(r["type"] == t for r in recs)}
            if len(by_t) < 2: return {}
            self._near_addr = by_t[next(iter(by_t))]["addr"]
            ft, fr = fsm.Fighters(self.pid), (self.fs.frame if self.fs is not None else None); cx = {c: fighter_screen_x(fr, c, (135, 175)) for c in ("yellow", "orange")} if fr is not None else {}
            rl, rr = sorted(by_t.values(), key=lambda x: x["x"])
            if None not in cx.values() and len(cx) == 2 and abs(cx["yellow"] - cx["orange"]) >= 20.0:
                left_col = "yellow" if cx["yellow"] < cx["orange"] else "orange"
                for sl in (1, 2): r = rl if self.col_of[sl] == left_col else rr; ft.pin(sl, r["addr"], r["id"], r["type"])
            else:
                for sl in (1, 2): r = by_t[t_map[sl]]; ft.pin(sl, r["addr"], r["id"], r["type"])
            return ft.read()
        if self._near_addr is not None:
            recs = [r for t in set(t_map.values()) for r in ident.find_type_near(self.pid, self._near_addr, t) if 50 <= r["y"] <= 250]
            if not all(any(r["type"] == t for r in recs) for t in set(t_map.values())): recs = None
        out = gather(recs) if recs is not None else None
        if out and set(out) == {1, 2} and all(out[sl].get("alive") and out[sl].get("rec") for sl in (1, 2)) and abs(min(out[1]["rec"]["x"], out[2]["rec"]["x"]) - SPAWN_LEFT_X) <= SPAWN_TOL and abs(max(out[1]["rec"]["x"], out[2]["rec"]["x"]) - SPAWN_RIGHT_X) <= SPAWN_TOL and out[1]["rec"]["y"] >= 186.0 and out[2]["rec"]["y"] >= 186.0: return out
        return gather([r for r in ident.census(self.pid) if 50 <= r["y"] <= 250])
class ResetSession:
    def __init__(self, env, expected_type_of, col_of=None):
        self.env, self.expected_type_of, self.consecutive_failures = env, _require_types(expected_type_of), 0
        self.col_of = dict(col_of or getattr(env, "col_of", None) or {1: "yellow", 2: "orange"})
    def reset_round(self, timeout_s=25.0, fault=None):
        idle_s, pause_s = (20, 24) if getattr(self, 'load_tolerant', False) else (4, 6)
        if idle_s == 20 and timeout_s == 25.0: timeout_s = 90.0
        self.env.poll_log(); t0 = self.env.now(); log_events, escape_used, log_seen, missing_since, recoveries, target_since = [], False, False, None, 0, None
        fail_since, last_fr, fail_reported = t0, None, False
        stuck_since, stuck_key, nopause_since, fade_since, black_since, black_unpauses = t0, None, None, None, None, 0
        def collect():
            nonlocal log_seen
            evs = self.env.poll_log()
            if evs: log_events.extend(evs); log_seen = log_seen or any(e.get("room") == "rCastleCenter" and e.get("wall_t", 0.0) >= t0 for e in evs)
        def wait_row(prev, paused=True):
            for _ in range(25):
                fr2 = self.env.read_frame(); y2 = pause_highlight_y(fr2) if paused else (menu_box(fr2) or (0, 0, None))[2]
                if prev is not None and y2 is not None and abs(y2 - prev) >= 3.0: return
                self.env.sleep(0.02)
        def send_checked(key, room_idx, frame, allow_enter_rooms=None, screen_ok=False, title_recovery=False, unpause_black=False):
            nonlocal escape_used, black_unpauses
            if fault == "wrong_menu_key": key = "Escape" if (escape_used or room_idx not in fsm.ARENA_ROOMS) else "Left"
            if key not in ALLOWED_MENU_KEYS: raise ResetViolation(f"disallowed menu key {key!r} at room {room_idx}")
            if key == "Escape":
                if unpause_black and (not escape_used or black_unpauses >= 1 or room_idx not in fsm.ARENA_ROOMS or pause_menu_open(frame) or frame is None or int(frame.max()) > 5): raise ResetViolation(f"refused unsafe black unpause Escape (used={escape_used}, n={black_unpauses}, room={room_idx})")
                if not unpause_black and (escape_used or room_idx not in fsm.ARENA_ROOMS or pause_menu_open(frame)): raise ResetViolation(f"refused unsafe/duplicate Escape (used={escape_used}, room={room_idx})")
                black_unpauses, escape_used = (black_unpauses + 1, False) if unpause_black else (black_unpauses, True)
            elif key == "Return":
                if allow_enter_rooms is None or room_idx not in allow_enter_rooms or not screen_ok: raise ResetViolation(f"refused Return on unverified screen (room={room_idx}, ok={screen_ok})")
                aim = (lambda y: y is not None and 109.0 <= y <= 118.0)(pause_highlight_y(frame)) or forfeit_confirm_open(frame)
                trec = title_recovery and room_idx == 29 and title_recovery_ready(frame, getattr(self.env, "_last_recs_n", 0))
                if room_idx in fsm.ARENA_ROOMS and not ((pause_menu_open(frame) and aim) or trec): raise ResetViolation("refused Return in arena pause without FORFEIT highlight")
                if room_idx in (2, 3) and not (lambda b: b is not None and b[2] is not None and b[2] <= b[0] + 24)(menu_box(frame)): raise ResetViolation("refused Return on non-VERSUS menu row")
                if room_idx in fsm.LOGGED_ROOMS and self.env.last_log_room() not in {fsm.ROOM_MAP[r] for r in allow_enter_rooms if r in fsm.ROOM_MAP}: raise ResetViolation(f"refused Return: log={self.env.last_log_room()}")
            self.env.press_key(key, 0.08)
        def park_on_ready(frame):
            if fault == "wrong_menu_key": send_checked("Return", 4, frame, allow_enter_rooms={17}, screen_ok=False)
            wx = wall_x(frame)
            if wx is None: return False
            pad_x = {"yellow": wx - PAD_OFFSET_FRAC * 320.0, "orange": wx + PAD_OFFSET_FRAC * 320.0}
            for _ in range(18):
                fr_now, moves = self.env.read_frame(), {}
                for sl in (1, 2):
                    col = self.col_of[sl]; fx = fighter_screen_x(fr_now, col)
                    if fx is None: return self.env.read_room() == 17
                    diff = pad_x[col] - fx
                    if abs(diff) > 2.5: moves[sl] = (slots.KEYS[sl]["right" if diff > 0 else "left"], min(0.92, max(0.03, abs(diff) / 82.0)))
                if not moves: break
                if len(moves) == 2 and hasattr(self.env, "press_pair"): self.env.press_pair(moves[1], moves[2])
                else: [self.env.press_key(ks, dur) for ks, dur in moves.values()]
                self.env.sleep(0.04)
            t_hold = self.env.now()
            while self.env.now() - t_hold < 2.2:
                collect()
                if self.env.read_room() == 17: return True
                self.env.sleep(0.10)
            return self.env.read_room() == 17
        last_reasons = ["timeout"]
        while self.env.now() - t0 < timeout_s:
            collect()
            rm, fr = self.env.read_room(), self.env.read_frame()
            last_fr = fr; self.env._escape_used = escape_used; box = menu_box(fr); paused = pause_menu_open(fr); now = self.env.now()
            key = (rm, self.env.last_log_room(), paused, box, pause_highlight_y(fr), (round(fighter_screen_x(fr, "yellow") or 0), round(fighter_screen_x(fr, "orange") or 0)) if rm == 4 else None)
            if key != stuck_key: stuck_key, stuck_since = key, now
            if not (rm == 29 and log_seen) and key == stuck_key and now - stuck_since > idle_s:
                self.env._escape_used = escape_used; last_reasons = [f"no_progress_{idle_s}s"]; reset_fail_debug(self.env, fr, last_reasons, t0); fail_reported = True; break
            if fault == "bad_black_unpause" and escape_used: send_checked("Escape", rm, fr, unpause_black=True)
            if escape_used and rm in fsm.ARENA_ROOMS and not paused and not (rm == 29 and log_seen):
                nopause_since = nopause_since if nopause_since is not None else now
                black_since = (black_since if black_since is not None else now) if (fault != "wrong_menu_key" and fr is not None and int(fr.max()) <= 5) else None
                if black_since is not None and black_unpauses < 1 and now - black_since >= 1.2: send_checked("Escape", rm, fr, unpause_black=True); nopause_since = black_since = fade_since = None; stuck_since = self.env.now(); self.env.sleep(0.25); continue
                if now - nopause_since > pause_s: self.env._escape_used = escape_used; last_reasons = [f"escape_used_but_not_paused_{pause_s}s"]; reset_fail_debug(self.env, fr, last_reasons, t0); fail_reported = True; break
            else: nopause_since = black_since = None
            if rm in fsm.ARENA_ROOMS and not (rm == 29 and log_seen):
                if not paused:
                    if not escape_used or fault == "wrong_menu_key":
                        if fault != "wrong_menu_key" and fr is not None and int(fr.max()) < 90:
                            fade_since = fade_since if fade_since is not None else now
                            if int(fr.max()) <= 5 or now - fade_since < 0.8: self.env.sleep(0.05); continue
                        else: fade_since = None
                        send_checked("Escape", rm, fr); self.env.sleep(0.25)
                    else: self.env.sleep(0.06)
                else:
                    escape_used = True; ym = pause_highlight_y(fr)
                    arena_ok = fault == "wrong_menu_key" or self.env.last_log_room() in {fsm.ROOM_MAP[r] for r in fsm.ARENA_ROOMS if r in fsm.ROOM_MAP}
                    target = forfeit_confirm_open(fr) or (ym is not None and 109.0 <= ym <= 118.0)
                    if target:
                        target_since = self.env.now() if target_since is None else target_since
                        if arena_ok and self.env.now() - target_since >= 0.12: send_checked("Return", rm, fr, allow_enter_rooms=fsm.ARENA_ROOMS, screen_ok=True); self.env.sleep(0.22); target_since = None
                        else: self.env.sleep(0.05)
                    elif ym is None: target_since = None; self.env.sleep(0.08)
                    else: prev = ym; send_checked("Down" if ym < 109.0 else "Up", rm, fr); wait_row(prev); target_since = None
            elif rm == 20:
                if fault == "wrong_menu_key" or (box is None and self.env.last_log_room() == "rMatchStats"): send_checked("Return", rm, fr, allow_enter_rooms={20}, screen_ok=(box is None)); self.env.sleep(0.25)
                else: self.env.sleep(0.05)
            elif rm in (2, 3):
                if box is not None and box[2] is not None:
                    if box[2] > box[0] + 24: prev = box[2]; send_checked("Up", rm, fr); wait_row(prev, paused=False)
                    else: send_checked("Return", rm, fr, allow_enter_rooms={2, 3}, screen_ok=True); self.env.sleep(0.28)
                else: self.env.sleep(0.08)
            elif rm == 4: park_on_ready(fr)
            elif rm == 17:
                if fault == "wrong_menu_key" or (on_stage_select(fr) and self.env.last_log_room() == "rLevelSelect"): send_checked("Return", rm, fr, allow_enter_rooms={17}, screen_ok=on_stage_select(fr)); self.env.sleep(0.45)
                else: self.env.sleep(0.05)
            elif rm == 29 and log_seen:
                fighters = _inject_fault(fault, self.env.read_fighters(self.expected_type_of))
                both = bool(fighters) and set(fighters) == {1, 2} and all(fighters[sl].get("alive") for sl in (1, 2))
                events_eval = [] if fault == "stale_log_line" else log_events
                ok, reasons, bindings = verify_reset(t0, events_eval, rm, fighters, self.expected_type_of, self.env.log_monotone())
                if ok: self.consecutive_failures = 0; return {"ok": True, "latency_s": round(self.env.now() - t0, 3), **bindings}
                if not both and title_recovery_ready(fr, getattr(self.env, "_last_recs_n", 0)):
                    missing_since = missing_since if missing_since is not None else self.env.now()
                    if self.env.now() - missing_since >= 2.0:
                        if recoveries >= 2: reset_fail_debug(self.env, fr, last_reasons, t0); fail_reported = True; raise ResetError(f"title recovery exhausted: {last_reasons}")
                        recoveries += 1; self.title_recoveries = recoveries
                        png = f"/tmp/nid_reset_title_{getattr(self.env, 'pid', 'x')}_{recoveries}.png"
                        try: from PIL import Image; Image.fromarray(fr.astype(np.uint8)).save(png)
                        except Exception: png = None
                        print(f"TITLE_RECOVER {recoveries} rm={rm} png={png}", flush=True)
                        send_checked("Return", rm, fr, allow_enter_rooms={29}, screen_ok=True, title_recovery=True)
                        missing_since = None; t0 = self.env.now(); fail_since = t0; log_events = []; log_seen = False; escape_used = False; self.env.sleep(0.35); continue
                else: missing_since = None
                if reasons != last_reasons: fail_since = self.env.now(); last_reasons = reasons
                limit = 4.0 if any(r.startswith("fighter_presence") or r == "missing_fighter_record" for r in reasons) else 1.5
                if self.env.now() - fail_since >= limit: reset_fail_debug(self.env, fr, reasons, t0); fail_reported = True; break
                self.env.sleep(0.15)
            else: self.env.sleep(0.10)
        if not fail_reported: reset_fail_debug(self.env, last_fr, last_reasons, t0)
        self.consecutive_failures += 1
        if self.consecutive_failures >= 2: raise ResetFailStop(f"2 consecutive unverified resets ({last_reasons})")
        raise ResetError(f"reset_round unverified: {last_reasons}")
