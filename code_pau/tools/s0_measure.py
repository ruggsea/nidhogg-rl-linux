#!/usr/bin/env python3
"""S0 plumbing measurements on pippi (:88, inst/0) per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f).

Subcommands:
  python3 tools/s0_measure.py run --out ~/nf-p/pau86/results/s0 [--reuse] [--fault ...]
"""
from __future__ import annotations

import argparse, json, os, statistics, subprocess, sys, threading, time
import numpy as np

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)

from tools import s1_measure as s1m       # noqa: E402 (sets PATH, NIDFARM, NID_DISPLAY_BASE=88)
from league import fsm                    # noqa: E402
import nidlinux as n, nidstate as s       # noqa: E402

KEYS = s1m.KEYS
HOLD_SWEEP_MS = (20, 35, 50, 80, 120)
LAG_TIMEOUT_S = 0.40
LAG_TIMEOUT_MS = 400.0
MAX_GRAB_DT_P95_MS = 60.0
MAX_FRAME_AGE_P95_MS = 80.0
ATTACK_ROI_L1_MIN = 80000
ARROW_MIN_PX = 400  # live detector: S1 arrow ~745 px vs raised-ledge body <=165 px


def _unlink_quiet(*paths):
    for p in paths:
        try:
            os.unlink(p)
        except OSError:
            pass


def arrow_and_dir_frame(frame, min_px=ARROW_MIN_PX):
    """(colour, dir) from GO-arrow pixels in rows 0..54, with live shape/area threshold min_px."""
    if frame is None:
        return None, None
    a = frame[:55]
    r, g, b = a[:, :, 0].astype(int), a[:, :, 1].astype(int), a[:, :, 2].astype(int)
    ym = (r > 230) & (g > 230) & (b < 60)
    om = (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90)
    cy, co = int(ym.sum()), int(om.sum())
    if max(cy, co) < int(min_px):
        return None, None
    m, name = (ym, "yellow") if cy >= co else (om, "orange")
    xs = np.nonzero(m)[1]
    return name, (-1 if float(xs.mean()) < 160.0 else 1)


class TimedFrameStream(s1m.FrameStream):
    """Low-latency 60 Hz x11grab stream cropped to the 320x200 viewport with arrival timestamps."""
    def __init__(self, iid=0):
        self.frame_ts = 0.0
        self.grab_dts = []
        gx, gy, _, _ = n._geometry(iid) or (160, 149, 320, 200)
        self.gx, self.gy = gx, gy
        ffmpeg = os.path.join(s1m.WRAP, "ffmpeg")
        disp = f":{88 + int(iid)}"
        self.proc = subprocess.Popen(
            [ffmpeg, "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay",
             "-framerate", "60", "-f", "x11grab", "-video_size", "320x200",
             "-i", f"{disp}+{gx},{gy}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.frame = None
        self._halt = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def arrow_and_dir(self):
        return arrow_and_dir_frame(self.frame, ARROW_MIN_PX)

    def _loop(self):
        sz = 320 * 200 * 3
        prev_t = 0.0
        while not self._halt.is_set():
            buf = self.proc.stdout.read(sz)
            if not buf or len(buf) < sz:
                break
            t = time.time()
            self.frame = np.frombuffer(buf, dtype=np.uint8).reshape((200, 320, 3)).copy()
            self.frame_ts = t
            if prev_t > 0.0:
                self.grab_dts.append((t - prev_t) * 1000.0)
            prev_t = t


def spy_edge(pid, key, hold_s):
    n._wait_idle(pid, 2.0)
    t0 = time.time()
    n._send(pid, f"kd {key}")
    n._wait_idle(pid, 2.0)
    time.sleep(hold_s)
    n._send(pid, f"ku {key}")
    n._wait_idle(pid, 2.0)
    return t0, time.time()


def spy_blocking(pid, key, hold_s):
    n._wait_idle(pid, 2.0)
    t0 = time.time()
    n.spy_key(pid, key, int(round(hold_s * 1000)))
    n._wait_idle(pid, 2.0)
    return t0, time.time()


def xdo_key(pid, key, hold_s):
    t0 = time.time()
    n.key(0, key, hold=hold_s)
    return t0, time.time()


def pin_fighters(pid, type_of):
    pair = s1m.newest_by_type(pid)
    if len(pair) < 2:
        return None
    ft = fsm.Fighters(pid)
    for sl in (1, 2):
        r = pair[type_of[sl]]
        ft.pin(sl, r["addr"], r["id"], r["type"])
    return ft


def find_body_records(pid, ft):
    """Map slot -> type 74 body record address (id == fighter_id + 1) for live facing/spr."""
    want_ids = {ft.pinned[sl]["id"] + 1: sl for sl in (1, 2) if sl in ft.pinned}
    bodies = {}
    for a, b in s.regions(pid):
        tmp = f"/tmp/s0_b74_{pid}_{a:x}.bin"
        raw = n.memory(pid, a, b - a, tmp)
        _unlink_quiet(tmp)
        if not raw:
            continue
        u = np.frombuffer(raw[:len(raw) // 4 * 4], "<u4")
        idx = np.arange(0, len(u) - fsm.REC // 4, fsm.REC // 4)
        ids, typs = u[idx + 0xB4 // 4], u[idx + 0xB8 // 4]
        for j in np.nonzero(typs == 74)[0]:
            rid = int(ids[j])
            if rid in want_ids:
                bodies[want_ids[rid]] = a + int(idx[j]) * 4
    return bodies


def read_body_face_spr(pid, body_addr):
    if not body_addr:
        return None, None
    n._wait_idle(pid, 1.0)
    tmp = f"/tmp/s0_bf_{pid}.bin"
    raw = n.memory(pid, body_addr, fsm.REC, tmp)
    _unlink_quiet(tmp)
    dec = fsm.decode_record(raw, body_addr)
    return (dec["facing"], dec["spr"]) if dec else (None, None)


def spy_stage_flat(pid, ft, type_of, xs=(920.0, 1130.0), limit=5.0):
    """Fast flat-floor staging using pinned Fighters + spy kd/ku (avoids 2.4s census scans)."""
    st = ft.read() if ft else {}
    if len(st) < 2 or not all(v["alive"] for v in st.values()):
        s1m.stage_flat(pid, type_of, xs, limit=8.0)
        return pin_fighters(pid, type_of)
    left = 1 if st[1]["rec"]["x"] <= st[2]["rec"]["x"] else 2
    targ = {left: xs[0], 3 - left: xs[1]}
    held = {}
    t0 = time.time()
    while time.time() - t0 < limit:
        st = ft.read()
        if len(st) < 2 or not all(v["alive"] for v in st.values()):
            break
        cmds, done = [], True
        for sl in (1, 2):
            rec = st[sl]["rec"]
            dx = targ[sl] - rec["x"]
            want = None if (abs(dx) < 14.0 and rec["y"] >= 186.0) else (KEYS[sl]["right"] if dx > 0 else KEYS[sl]["left"])
            if held.get(sl) != want:
                if held.get(sl):
                    cmds.append(f"ku {held[sl]}")
                if want:
                    cmds.append(f"kd {want}")
                held[sl] = want
            if want:
                done = False
        if cmds:
            n._wait_idle(pid, 1.0)
            n._send(pid, "\n".join(cmds))
        if done:
            break
        time.sleep(0.02)
    rel = [f"ku {k}" for k in held.values() if k]
    if rel:
        n._wait_idle(pid, 1.0)
        n._send(pid, "\n".join(rel))
        n._wait_idle(pid, 1.0)
    time.sleep(0.25)
    return ft


def ensure_flat_center(pid, tw, type_of, ft):
    if tw.cur_room != 29:
        s1m.enter_from_lobby_or_any(pid, tw)
        ft = pin_fighters(pid, type_of)
    st = ft.read() if ft else {}
    need_stage = (len(st) < 2 or any(not v["alive"] for v in st.values())
                  or abs(st[1]["rec"]["x"] - st[2]["rec"]["x"]) < 80.0
                  or any(not (860.0 <= v["rec"]["x"] <= 1180.0 and v["rec"]["y"] >= 186.0) for v in st.values()))
    if need_stage:
        ft = spy_stage_flat(pid, ft, type_of, (920.0, 1130.0))
        st = ft.read() if ft else {}
    return ft, st


def run_hold_sweep(pid, tw, type_of, ft):
    results = []
    for method_name, fn in (("spy_edge", spy_edge), ("spy_key", spy_blocking), ("xdotool", xdo_key)):
        for ms in HOLD_SWEEP_MS:
            hits, send_ms = 0, []
            for idx in range(6):
                ft, st0 = ensure_flat_center(pid, tw, type_of, ft)
                sl = 1 if idx % 2 == 0 else 2
                is_jump = (idx % 3 == 2)
                x0, y0 = st0[sl]["rec"]["x"], st0[sl]["rec"]["y"]
                if is_jump:
                    key = KEYS[sl]["jump"]
                else:
                    key = KEYS[sl]["right"] if x0 < 1020.0 else KEYS[sl]["left"]
                t0, t1 = fn(pid, key, ms / 1000.0)
                send_ms.append((t1 - t0) * 1000.0)
                min_y, last_x = y0, x0
                w_end = time.time() + (0.35 if is_jump else 0.14)
                while time.time() < w_end:
                    st1 = ft.read()
                    if st1.get(sl, {}).get("alive"):
                        min_y = min(min_y, st1[sl]["rec"]["y"])
                        last_x = st1[sl]["rec"]["x"]
                    time.sleep(0.015)
                ok = (y0 - min_y >= 10.0) if is_jump else (abs(last_x - x0) >= 1.5)
                hits += int(ok)
            row = {
                "method": method_name, "hold_ms": ms, "hits": hits, "n": 6,
                "send_median_ms": round(statistics.median(send_ms), 2),
                "send_p95_ms": round(float(np.percentile(send_ms, 95)), 2),
            }
            results.append(row)
            print(f"[SWEEP] {method_name:8s} {ms:3d}ms: {hits}/6 send_med={row['send_median_ms']}ms", flush=True)
    # Lock shortest spy_edge hold >= 80ms with 6/6 (80ms = ~4.8 ticks at 60Hz, safe margin <100ms)
    passing = [r["hold_ms"] for r in results if r["method"] == "spy_edge" and r["hits"] == r["n"] and r["hold_ms"] >= 80]
    locked = min(passing) if passing else 80
    print(f"LOCKED HOLD_MS={locked}", flush=True)
    return results, locked, ft


def run_action_gate(pid, tw, type_of, col_of, fs, ft, hold_ms):
    """Collect 20 active + 20 suppressed trials each for walk, attack, jump (10 P1 + 10 P2, both dirs)."""
    trials = []
    bodies = find_body_records(pid, ft)
    body_ids = {sl: ft.pinned[sl]["id"] for sl in bodies if sl in ft.pinned}
    print(f"BODY74 BIND: { {sl: hex(a) for sl, a in bodies.items()} }", flush=True)
    for kind in ("walk", "attack", "jump"):
        for suppressed in (False, True):
            for idx in range(20):
                sl = 1 if idx < 10 else 2
                other = 3 - sl
                ft, st0 = ensure_flat_center(pid, tw, type_of, ft)
                cur_id = st0.get(sl, {}).get("rec", {}).get("id") if st0.get(sl, {}).get("rec") else None
                if not all(sl_ in bodies for sl_ in (1, 2)) or not st0.get(sl, {}).get("id_ok") or body_ids.get(sl) != cur_id:
                    bodies = find_body_records(pid, ft)
                    body_ids = {s_: ft.pinned[s_]["id"] for s_ in bodies if s_ in ft.pinned}
                x0, y0 = st0[sl]["rec"]["x"], st0[sl]["rec"]["y"]
                ox0, oy0 = st0[other]["rec"]["x"], st0[other]["rec"]["y"]
                sign = 1 if idx % 2 == 0 else -1
                if x0 < 880.0:
                    sign = 1
                elif x0 > 1160.0:
                    sign = -1
                face0, spr0 = read_body_face_spr(pid, bodies.get(sl))
                scr_x0, _ = fs.fighter_x_and_solid(col_of[sl], y0)
                f0 = fs.frame.copy() if fs.frame is not None else None
                if kind == "walk":
                    key = KEYS[sl]["right"] if sign > 0 else KEYS[sl]["left"]
                    win_s = 0.18
                elif kind == "jump":
                    key = KEYS[sl]["jump"]
                    win_s = 0.40
                else:
                    key = KEYS[sl]["attack"]
                    win_s = 0.28

                opp_active = suppressed and (idx % 2 == 1)
                if not suppressed:
                    spy_edge(pid, key, hold_ms / 1000.0)
                elif opp_active:
                    okey = KEYS[other]["jump"] if (idx % 4 == 3) else (KEYS[other]["right"] if ox0 < 1020.0 else KEYS[other]["left"])
                    spy_edge(pid, okey, hold_ms / 1000.0)
                else:
                    time.sleep(hold_ms / 1000.0)

                min_y, min_oy, last_x, last_ox = y0, oy0, x0, ox0
                max_roi_l1, sprs = 0, []
                t_end = time.time() + win_s
                while time.time() < t_end:
                    n._wait_idle(pid, 1.0)
                    st1 = ft.read()
                    if st1.get(sl, {}).get("alive"):
                        last_x = st1[sl]["rec"]["x"]
                        min_y = min(min_y, st1[sl]["rec"]["y"])
                    if st1.get(other, {}).get("alive"):
                        last_ox = st1[other]["rec"]["x"]
                        min_oy = min(min_oy, st1[other]["rec"]["y"])
                    if kind == "attack":
                        _, bspr = read_body_face_spr(pid, bodies.get(sl))
                        if bspr is not None:
                            sprs.append(bspr)
                    if f0 is not None and fs.frame is not None and scr_x0 is not None:
                        c0, c1 = max(0, int(scr_x0) - 24), min(320, int(scr_x0) + 24)
                        r0, r1 = max(0, int(y0) - 48), min(200, int(y0) - 2)
                        l1 = int(np.abs(fs.frame[r0:r1, c0:c1].astype(int) - f0[r0:r1, c0:c1].astype(int)).sum())
                        if l1 > max_roi_l1:
                            max_roi_l1 = l1
                    time.sleep(0.015)

                b74_ok = bool(bodies.get(sl) is not None and face0 in (-1.0, 1.0))
                trials.append({
                    "kind": kind, "suppressed": suppressed, "opp_active": opp_active,
                    "slot": sl, "other": other, "sign": sign,
                    "body74_bound": b74_ok,
                    "facing": int(face0) if face0 in (-1.0, 1.0) else None,
                    "spr_changed": bool(spr0 is not None and any(sp != spr0 for sp in sprs)),
                    "dx": round(last_x - x0, 2), "odx": round(last_ox - ox0, 2),
                    "dy": round(y0 - min_y, 2), "ody": round(oy0 - min_oy, 2),
                    "roi_l1": max_roi_l1,
                })
                if kind == "attack" and not suppressed:
                    time.sleep(0.25)
                elif (kind == "jump" and not suppressed) or (opp_active and (idx % 4 == 3)):
                    t_land = time.time()
                    while time.time() - t_land < 0.50:
                        st_w = ft.read()
                        if len(st_w) >= 2 and all(v.get("rec") and v["rec"]["y"] >= 191.5 for v in st_w.values()):
                            break
                        time.sleep(0.02)
                    time.sleep(0.22)
            sub = [t for t in trials if t["kind"] == kind and t["suppressed"] == suppressed]
            print(f"[ACTION] {kind:6s} supp={str(suppressed):5s}: n={len(sub)}", flush=True)
    return trials, ft


def run_hz_benchmark(pid, tw, type_of, fs, ft, hold_ms, unthrottled_s=10.0, paced_s=60.0):
    """Benchmark unthrottled and 15 Hz loops using atomic batched kd/ku (spy_edge)."""
    tailer = fsm.LogTailer(0)
    out = {}
    for label, target_hz, dur_s in (("unthrottled", None, unthrottled_s), ("paced_15hz", 15.0, paced_s)):
        ft, st_prev = ensure_flat_center(pid, tw, type_of, ft)
        home = {sl: (920.0 if st_prev[sl]["rec"]["x"] < 1020.0 else 1130.0) for sl in (1, 2)}
        dts, frame_ages, drops, held = [], [], 0, {1: None, 2: None}
        moved = {1: 0, 2: 0}
        ft_ms, cmd_ms = [], []
        fs.grab_dts.clear()
        t_start = time.time()
        step = 0
        while time.time() - t_start < dur_s:
            t0 = time.time()
            wres = s1m.read_watch_room(pid)
            _ = wres[0] if wres else tw.cur_room
            t_f0 = time.time()
            n._wait_idle(pid, 1.0)
            st = ft.read()
            ft_ms.append((time.time() - t_f0) * 1000.0)
            if len(st) < 2 or not all(v["ok"] for v in st.values()):
                drops += 1
            else:
                for sl in (1, 2):
                    if st_prev.get(sl, {}).get("rec") and abs(st[sl]["rec"]["x"] - st_prev[sl]["rec"]["x"]) >= 0.5:
                        moved[sl] += 1
                st_prev = st
            _ = fs.frame
            if fs.frame_ts > 0.0:
                frame_ages.append((time.time() - fs.frame_ts) * 1000.0)
            _ = tailer.poll()
            cmds = []
            for sl in (1, 2):
                x = st.get(sl, {}).get("rec", {}).get("x") if st.get(sl, {}).get("rec") else None
                want = None
                if x is not None:
                    h = home[sl]
                    want = KEYS[sl]["right"] if x < h - 25.0 else (KEYS[sl]["left"] if x > h + 25.0 else (KEYS[sl]["right"] if (step % 16 < 8) else KEYS[sl]["left"]))
                if held[sl] != want:
                    if held[sl]:
                        cmds.append(f"ku {held[sl]}")
                    if want:
                        cmds.append(f"kd {want}")
                    held[sl] = want
            if cmds:
                t_c0 = time.time()
                n._wait_idle(pid, 1.0)
                n._send(pid, "\n".join(cmds))
                n._wait_idle(pid, 1.0)
                cmd_ms.append((time.time() - t_c0) * 1000.0)
            dt_work = time.time() - t0
            if target_hz:
                rem = (1.0 / target_hz) - dt_work
                if rem > 0:
                    time.sleep(rem)
            dts.append((time.time() - t0) * 1000.0)
            step += 1
        rel = [f"ku {k}" for k in held.values() if k]
        if rel:
            n._wait_idle(pid, 1.0)
            n._send(pid, "\n".join(rel))
            n._wait_idle(pid, 1.0)
        elapsed = time.time() - t_start
        out[label] = {
            "actuation_mode": "spy_edge",
            "steps": len(dts), "elapsed_s": round(elapsed, 2),
            "true_hz": round(len(dts) / elapsed, 2),
            "step_ms_median": round(statistics.median(dts), 2),
            "step_ms_p95": round(float(np.percentile(dts, 95)), 2),
            "ft_read_ms_median": round(statistics.median(ft_ms), 2) if ft_ms else None,
            "cmd_ms_median": round(statistics.median(cmd_ms), 2) if cmd_ms else None,
            "grab_dt_ms_median": round(statistics.median(fs.grab_dts), 2) if fs.grab_dts else None,
            "grab_dt_ms_p95": round(float(np.percentile(fs.grab_dts, 95)), 2) if fs.grab_dts else None,
            "grab_dt_ms_max": round(max(fs.grab_dts), 2) if fs.grab_dts else None,
            "frame_age_ms_median": round(statistics.median(frame_ages), 2) if frame_ages else None,
            "frame_age_ms_p95": round(float(np.percentile(frame_ages, 95)), 2) if frame_ages else None,
            "p1_moved_steps": moved[1], "p2_moved_steps": moved[2],
            "read_drops": drops,
        }
        print(f"[HZ {label}] hz={out[label]['true_hz']} step_med={out[label]['step_ms_median']}ms grab_p95={out[label]['grab_dt_ms_p95']}ms age_p95={out[label]['frame_age_ms_p95']}ms drops={drops}", flush=True)
    return out, ft


def run_press_lags(pid, tw, type_of, col_of, fs, ft, hold_ms, count=100):
    rows = []
    time.sleep(0.25)
    ft, st_init = ensure_flat_center(pid, tw, type_of, ft)
    home = {sl: (920.0 if st_init[sl]["rec"]["x"] < 1020.0 else 1130.0) for sl in (1, 2)}
    for idx in range(count):
        ft, st0 = ensure_flat_center(pid, tw, type_of, ft)
        sl = 1 if idx % 2 == 0 else 2
        prev_ts = fs.frame_ts
        twait = time.time()
        while fs.frame_ts == prev_ts and time.time() - twait < 0.15:
            time.sleep(0.002)
        n._wait_idle(pid, 1.0)
        st0 = ft.read()
        if not st0.get(sl, {}).get("rec"):
            ft, st0 = ensure_flat_center(pid, tw, type_of, ft)
        x0, y0 = st0[sl]["rec"]["x"], st0[sl]["rec"]["y"]
        sign = 1 if x0 < home[sl] else -1
        key = KEYS[sl]["right"] if sign > 0 else KEYS[sl]["left"]
        last_ft = fs.frame_ts
        scr_x0, _ = fs.fighter_x_and_solid(col_of[sl], y0)

        n._wait_idle(pid, 1.0)
        t_send = time.time()
        n._send(pid, f"kd {key}")
        n._wait_idle(pid, 1.0)
        released = False
        t_mem, t_scr = None, None
        while time.time() - t_send < LAG_TIMEOUT_S:
            now = time.time()
            if not released and now - t_send >= hold_ms / 1000.0:
                n._wait_idle(pid, 1.0)
                n._send(pid, f"ku {key}")
                n._wait_idle(pid, 1.0)
                released = True
            if t_mem is None:
                n._wait_idle(pid, 1.0)
                st = ft.read()
                if st.get(sl, {}).get("alive") and (st[sl]["rec"]["x"] - x0) * sign >= 0.9:
                    t_mem = time.time()
            if t_scr is None and fs.frame_ts > last_ft and fs.frame is not None:
                last_ft = fs.frame_ts
                sx, _ = fs.fighter_x_and_solid(col_of[sl], y0)
                if scr_x0 is not None and sx is not None and (sx - scr_x0) * sign >= 0.8:
                    t_scr = fs.frame_ts
            if t_mem is not None and t_scr is not None and released:
                break
            time.sleep(0.002)
        if not released:
            n._wait_idle(pid, 1.0)
            n._send(pid, f"ku {key}")
        n._wait_idle(pid, 1.0)
        time.sleep(0.14)
        rows.append({
            "idx": idx, "slot": sl, "sign": sign,
            "mem_lag_ms": round((t_mem - t_send) * 1000.0, 2) if t_mem else None,
            "screen_lag_ms": round((t_scr - t_send) * 1000.0, 2) if t_scr else None,
        })
    print(f"[LAGS] n={len(rows)} mem_hits={sum(1 for r in rows if r['mem_lag_ms'] is not None)} scr_hits={sum(1 for r in rows if r['screen_lag_ms'] is not None)}", flush=True)
    return rows, ft


def run_sword_probe(pid, tw, type_of, col_of, fs, ft):
    """Bounded (<5 min) read-only probe of sibling objects and fighter-ROI white blade pixels across w/s/f."""
    ft, st = ensure_flat_center(pid, tw, type_of, ft)
    p1x, p1y = st[1]["rec"]["x"], st[1]["rec"]["y"]
    sibs = []
    for a, b in s.regions(pid):
        tmp = f"/tmp/s0_sib_{pid}_{a:x}.bin"
        raw = n.memory(pid, a, b - a, tmp)
        _unlink_quiet(tmp)
        if not raw:
            continue
        u = np.frombuffer(raw[:len(raw) // 4 * 4], "<u4")
        f = u.view("<f4")
        idx = np.arange(0, len(u) - fsm.REC // 4, fsm.REC // 4)
        ids, typs = u[idx + 0xB4 // 4], u[idx + 0xB8 // 4]
        xs, ys = f[idx + 0xEC // 4], f[idx + 0xF0 // 4]
        with np.errstate(invalid="ignore"):
            m = ((ids >= fsm.ID_MIN) & (ids <= fsm.ID_MAX) & np.isfinite(xs) & np.isfinite(ys)
                 & (np.abs(xs - p1x) <= 80.0) & (ys >= 100.0) & (ys <= 240.0) & (typs != 155) & (typs != 244))
        for j in np.nonzero(m)[0]:
            sibs.append({"addr": int(a + int(idx[j]) * 4), "type": int(typs[j]),
                         "id": int(ids[j]), "spr": int(u[idx[j] + 0xBC // 4]),
                         "face": float(f[idx[j] + 0xD8 // 4]), "x": float(xs[j]), "y": float(ys[j])})

    def sample_roi_sword():
        sx, _ = fs.fighter_x_and_solid(col_of[1], p1y)
        fr = fs.frame
        if sx is None or fr is None:
            return None
        c0, c1 = max(0, int(sx) - 24), min(320, int(sx) + 24)
        r0, r1 = max(0, int(p1y) - 50), min(200, int(p1y) - 10)
        sub = fr[r0:r1, c0:c1].astype(int)
        white = (sub[..., 0] > 210) & (sub[..., 1] > 210) & (sub[..., 2] > 210)
        ys = np.nonzero(white)[0]
        return {"white_px": int(white.sum()), "white_y_mean": round(float(ys.mean()) + r0, 1) if len(ys) else None}

    phases = {}
    for ph, key in (("neutral", None), ("high_w", KEYS[1]["up"]), ("low_s", KEYS[1]["down"]), ("attack_f", KEYS[1]["attack"])):
        if key:
            n._wait_idle(pid, 1.0); n._send(pid, f"kd {key}"); time.sleep(0.18)
        else:
            time.sleep(0.18)
        roi = sample_roi_sword()
        sib_reads = []
        if sibs:
            reqs = [(sb["addr"], fsm.REC, f"/tmp/s0_sb_{pid}_{i}.bin") for i, sb in enumerate(sibs[:12])]
            blobs = n.memory_many(pid, reqs)
            _unlink_quiet(*(r[2] for r in reqs))
            for sb, blob in zip(sibs[:12], blobs):
                dec = fsm.decode_record(blob, sb["addr"])
                if dec:
                    sib_reads.append({"type": dec["type"], "spr": dec["spr"], "face": dec["facing"], "x": round(dec["x"], 1), "y": round(dec["y"], 1)})
        if key:
            n._wait_idle(pid, 1.0); n._send(pid, f"ku {key}"); n._wait_idle(pid, 1.0); time.sleep(0.15)
        phases[ph] = {"roi": roi, "siblings": sib_reads}
    print(f"[SWORD PROBE] sibling_count={len(sibs)} types={sorted({sb['type'] for sb in sibs})}", flush=True)
    return {"sibling_count": len(sibs), "sibling_init": sibs[:12], "phases": phases}


def verify_s0(raw, fault=None):
    trials = raw["action_trials"]
    lags = raw["press_lags"]
    hz = raw["hz_bench"]
    sweep = raw["hold_sweep"]

    def eval_action(t, use_other=False, flip_sign=False):
        dx = t["odx"] if use_other else t["dx"]
        dy = t["ody"] if use_other else t["dy"]
        if t["kind"] == "walk":
            sign = -t["sign"] if flip_sign else t["sign"]
            return (dx * sign) >= 2.0
        if t["kind"] == "jump":
            return dy >= 15.0
        raw_face = t.get("facing")
        if raw_face not in (-1, 1):
            return False
        face = -raw_face if flip_sign else raw_face
        return ((dx * face) >= 1.5) and (t.get("roi_l1", 0) >= ATTACK_ROI_L1_MIN)

    act_res = {}
    all_actions_ok = True
    for kind in ("walk", "attack", "jump"):
        act = [t for t in trials if t["kind"] == kind and not t["suppressed"]]
        sup = [t for t in trials if t["kind"] == kind and t["suppressed"]]
        if fault == "suppressed_fake":
            sup = act
        a_hits = sum(1 for t in act if eval_action(t, use_other=(fault == "wrong_slot"), flip_sign=(fault == "wrong_sign")))
        s_hits = sum(1 for t in sup if eval_action(t))
        a_bal = (sum(1 for t in act if t["slot"] == 1) == 10 and sum(1 for t in act if t["slot"] == 2) == 10)
        s_bal = (sum(1 for t in sup if t["slot"] == 1) == 10 and sum(1 for t in sup if t["slot"] == 2) == 10)
        dir_bal = True
        if kind == "walk":
            for sl_ in (1, 2):
                pos_n = sum(1 for t in act if t["slot"] == sl_ and t["sign"] == 1)
                neg_n = sum(1 for t in act if t["slot"] == sl_ and t["sign"] == -1)
                if pos_n < 4 or neg_n < 4:
                    dir_bal = False
        act_res[kind] = {
            "active": f"{a_hits}/{len(act)}", "suppressed": f"{s_hits}/{len(sup)}",
            "slot_balance_ok": bool(a_bal and s_bal and dir_bal),
        }
        if kind == "attack":
            act_roi = [t["roi_l1"] for t in act]
            sup_roi = [t["roi_l1"] for t in sup]
            b74_act = sum(1 for t in act if t.get("body74_bound"))
            b74_sup = sum(1 for t in sup if t.get("body74_bound"))
            act_res[kind].update({
                "roi_l1_active_min_med": [min(act_roi, default=0), int(statistics.median(act_roi)) if act_roi else 0],
                "roi_l1_supp_med_max": [int(statistics.median(sup_roi)) if sup_roi else 0, max(sup_roi, default=0)],
                "spr_changed_active": f"{sum(1 for t in act if t.get('spr_changed'))}/{len(act)}",
                "spr_changed_supp": f"{sum(1 for t in sup if t.get('spr_changed'))}/{len(sup)}",
                "body74_bound": f"{b74_act}/{len(act)} active, {b74_sup}/{len(sup)} supp",
            })
            if b74_act < len(act):
                all_actions_ok = False
        if a_hits < 20 or len(act) != 20 or s_hits > 0 or len(sup) != 20 or not act_res[kind]["slot_balance_ok"]:
            all_actions_ok = False

    add_lag = 250.0 if fault == "lag_exceeded" else 0.0
    n_mem_hits = sum(1 for r in lags if r["mem_lag_ms"] is not None)
    n_scr_hits = sum(1 for r in lags if r["screen_lag_ms"] is not None)
    mem_vals = [((r["mem_lag_ms"] if r["mem_lag_ms"] is not None else LAG_TIMEOUT_MS) + add_lag) for r in lags]
    scr_vals = [((r["screen_lag_ms"] if r["screen_lag_ms"] is not None else LAG_TIMEOUT_MS) + add_lag) for r in lags]
    paired = [r["screen_lag_ms"] - r["mem_lag_ms"] for r in lags if r["mem_lag_ms"] is not None and r["screen_lag_ms"] is not None]
    mem_med = round(statistics.median(mem_vals), 2) if mem_vals else 9999.0
    mem_p95 = round(float(np.percentile(mem_vals, 95)), 2) if mem_vals else 9999.0
    scr_med = round(statistics.median(scr_vals), 2) if scr_vals else 9999.0
    scr_p95 = round(float(np.percentile(scr_vals, 95)), 2) if scr_vals else 9999.0
    lag_bal = (len(lags) == 100 and sum(1 for r in lags if r["slot"] == 1) == 50 and sum(1 for r in lags if r["slot"] == 2) == 50)
    lag_ok = (lag_bal and n_mem_hits == 100 and n_scr_hits == 100
              and mem_med <= 100.0 and mem_p95 <= 200.0 and scr_med <= 100.0 and scr_p95 <= 200.0)

    paced = dict(hz["paced_15hz"])
    if fault == "hz_stalled":
        paced["grab_dt_ms_p95"] = 250.0
        paced["frame_age_ms_p95"] = 250.0
    hz_ok = (paced["true_hz"] >= 14.0 and paced["read_drops"] == 0
             and paced.get("grab_dt_ms_p95") is not None and paced["grab_dt_ms_p95"] <= MAX_GRAB_DT_P95_MS
             and paced.get("frame_age_ms_p95") is not None and paced["frame_age_ms_p95"] <= MAX_FRAME_AGE_P95_MS
             and paced.get("p1_moved_steps", 0) > 0 and paced.get("p2_moved_steps", 0) > 0)

    pf = {
        "wrong_slot_walk": sum(1 for t in trials if t["kind"] == "walk" and not t["suppressed"] and eval_action(t, use_other=True)) == 0,
        "wrong_sign_walk": sum(1 for t in trials if t["kind"] == "walk" and not t["suppressed"] and eval_action(t, flip_sign=True)) == 0,
        "suppressed_fake": sum(1 for t in trials if t["kind"] == "walk" and not t["suppressed"] and eval_action(t)) == 20,
    }
    ok_all = all_actions_ok and lag_ok and hz_ok and all(pf.values())
    summary = {
        "locked_hold_ms": raw["locked_hold_ms"],
        "actions": act_res,
        "press_lags_ms": {
            "n_total": len(lags), "slot_balance_ok": lag_bal,
            "n_mem_hits": n_mem_hits, "mem_median": mem_med, "mem_p95": mem_p95,
            "n_scr_hits": n_scr_hits, "scr_median": scr_med, "scr_p95": scr_p95,
            "scr_minus_mem_n": len(paired),
            "scr_minus_mem_median": round(statistics.median(paired), 2) if paired else None,
            "scr_minus_mem_p95": round(float(np.percentile(paired, 95)), 2) if paired else None,
        },
        "hz_bench": {**hz, "paced_15hz": paced},
        "hz_ok": hz_ok, "lag_ok": lag_ok, "all_actions_ok": all_actions_ok,
        "hold_sweep": sweep,
        "sword_probe_summary": {
            "sibling_count": raw["sword_probe"]["sibling_count"],
            "phases": {k: {"roi": v["roi"], "n_sib": len(v["siblings"])} for k, v in raw["sword_probe"]["phases"].items()},
        },
        "planted_faults": pf,
        "fault_injected": fault,
        "PASS": ok_all if fault is None else False,
    }
    print("S0 VERIFY:", json.dumps(summary, indent=2), flush=True)
    if fault is not None:
        if not ok_all:
            print(f"PLANTED FAULT CAUGHT: {fault}", flush=True)
            sys.exit(2)
        print(f"ERROR: planted fault {fault} NOT caught", flush=True)
        sys.exit(0)
    if not summary["PASS"]:
        sys.exit(1)
    return summary


def run_s0(out_dir, reuse=False, fault=None):
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, "s0_raw.json")
    if reuse:
        with open(raw_path) as fh:
            raw = json.load(fh)
        summary = verify_s0(raw, fault=fault)
        with open(os.path.join(out_dir, "s0_summary.json"), "w") as fh:
            json.dump(summary, fh, indent=2)
        return
    pid = s.pid_of(0)
    tw = s1m.TransitionWatcher(pid, fsm.log_file(0))
    tw.start()
    fs = TimedFrameStream(0)
    time.sleep(0.5)
    try:
        s1m.enter_from_lobby_or_any(pid, tw)
        type_of, col_of = s1m.bind_roles_and_colours(pid, fs)
        ft = pin_fighters(pid, type_of)
        sweep, hold_ms, ft = run_hold_sweep(pid, tw, type_of, ft)
        trials, ft = run_action_gate(pid, tw, type_of, col_of, fs, ft, hold_ms)
        hz, ft = run_hz_benchmark(pid, tw, type_of, fs, ft, hold_ms)
        lags, ft = run_press_lags(pid, tw, type_of, col_of, fs, ft, hold_ms, count=100)
        sword = run_sword_probe(pid, tw, type_of, col_of, fs, ft)
        raw = {
            "role_type_map": type_of, "role_colour_map": col_of,
            "locked_hold_ms": hold_ms, "hold_sweep": sweep,
            "action_trials": trials, "hz_bench": hz, "press_lags": lags, "sword_probe": sword,
        }
        with open(raw_path, "w") as fh:
            json.dump(raw, fh, indent=2)
        summary = verify_s0(raw, fault=fault)
        with open(os.path.join(out_dir, "s0_summary.json"), "w") as fh:
            json.dump(summary, fh, indent=2)
    finally:
        for sl in (1, 2):
            for k in KEYS[sl].values():
                n.keyup(0, k)
        fs.close()
        tw.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--out", default=os.path.expanduser("~/nf-p/pau86/results/s0"))
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--fault", default=None, choices=[None, "wrong_slot", "wrong_sign", "suppressed_fake", "lag_exceeded", "hz_stalled"])
    a = ap.parse_args()
    run_s0(a.out, reuse=a.reuse, fault=a.fault)


if __name__ == "__main__":
    main()
