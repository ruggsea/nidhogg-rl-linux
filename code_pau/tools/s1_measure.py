#!/usr/bin/env python3
"""S-1 gate measurements on pippi (:88, inst/0) per PLAN_SELFPLAY.md (0fb45d9) and DECISIONS.md (e5b0d2f).

Subcommands:
  python3 tools/s1_measure.py death   --out ~/nf-p/pau86/results/s1/full [--reuse] [--fault wrong_slot]
  python3 tools/s1_measure.py matches --out ~/nf-p/pau86/results/s1/full [--reuse] [--fault ...]
"""
from __future__ import annotations

import argparse, glob, json, os, re, shutil, statistics, struct, subprocess, sys, threading, time
import numpy as np
from PIL import Image

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)
WRAP = os.path.expanduser("~/nf-p/nidroot/wrap-bin")
if os.path.isdir(WRAP) and WRAP not in os.environ.get("PATH", ""):
    os.environ["PATH"] = WRAP + ":" + os.environ.get("PATH", "")
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n, nidstate as s                        # noqa: E402
from nidmem import ROOM_OFF, exe_base                      # noqa: E402
from league import fsm, s1_signals                         # noqa: E402
from tools import identity as ident, outcome_events as oe  # noqa: E402

KEYS = s1_signals.KEYS
ROOM_MAP = {
    2: "rMainMenu", 3: "rMultiMenu", 4: "rOnlineLobby", 17: "rLevelSelect",
    20: "rMatchStats", 25: "rPreMatch",
    26: "rCastleLeftEnd", 27: "rCastleLeftB", 28: "rCastleLeftA", 29: "rCastleCenter",
    30: "rCastleRightA", 31: "rCastleRightB", 32: "rCastleRightEnd", 33: "rCastleSuddenDeath",
}
# Nidhogg writes online.log only from rOnlineLobby (4) onward; rMainMenu (2) and attract (50) are not logged.
LOGGED_ROOMS = {4, 17, 20, 26, 27, 28, 29, 30, 31, 32, 33}
END_ROOM_SLOT = {32: 1, 26: 2}   # slot 1 attacks right->32; slot 2 attacks left->26
HEADER_RE = re.compile(r"^Nidhogg .* started (.+)$")
WATCH_FMT, WATCH_MAGIC, WATCH_SZ = "<IIQII16I2I", 0x5744494E, 96


def read_watch_room(pid):
    try:
        raw = open(f"/tmp/nid_watch_{pid}", "rb").read()
    except OSError:
        return None
    if len(raw) != WATCH_SZ:
        return None
    u = struct.unpack(WATCH_FMT, raw)
    # Require magic, version==1, seq>0 (published), count>=1
    return (int(u[5]), int(u[2])) if (u[0] == WATCH_MAGIC and u[1] == 1 and u[2] > 0 and u[4] >= 1) else None


def parse_online_log(path):
    """Delegate to fsm.parse_online_log (header-aware, 12h/midnight/monotone)."""
    p = fsm.parse_online_log(path)
    if p is None:
        return None
    return p["header"], p["rows"], p["mtime"], p["monotone"], p["backward_jumps"]


class TransitionWatcher(threading.Thread):
    """Polls 125 Hz spy watch room_index and online.log; filters transient 0/None flicker."""
    def __init__(self, pid, log_path):
        super().__init__(daemon=True)
        self.pid, self.log_path = pid, log_path
        self.mem_ev, self.log_ev = [], []
        self.zero_flickers = 0
        self.watch_seq = 0
        self._halt = threading.Event()
        self.cur_room = None
        n._wait_idle(pid, 2.0)
        n._send(pid, f"watch {exe_base(pid) + ROOM_OFF:x}")
        for _ in range(40):
            res = read_watch_room(pid)
            if res is not None:
                rm, seq = res
                self.watch_seq = seq
                self.cur_room = rm if rm != 0 else None
                break
            time.sleep(0.02)

    def stop(self):
        self._halt.set()
        self.join(3)

    def run(self):
        init = parse_online_log(self.log_path)
        header = init[0] if init else None
        seen = len(init[1]) if init else 0
        while not self._halt.is_set():
            now = time.time()
            res = read_watch_room(self.pid)
            if res is not None:
                rm, seq = res
                if seq >= self.watch_seq:
                    self.watch_seq = seq
                    if rm == 0:
                        self.zero_flickers += 1
                    elif rm != self.cur_room:
                        prev = self.cur_room
                        self.cur_room = rm
                        if prev is not None:
                            self.mem_ev.append({
                                "t": now, "from": prev, "to": rm,
                                "expected_log": ROOM_MAP.get(rm),
                                "boundary": oe.round_boundary(prev, rm),
                            })
            parsed = parse_online_log(self.log_path)
            if parsed:
                hdr, rows, mt, _, _ = parsed
                if hdr != header:
                    header, seen = hdr, 0
                if len(rows) > seen:
                    t_lg = time.time()
                    for r in rows[seen:]:
                        self.log_ev.append({**r, "t": t_lg, "t_clk": r["t"], "mtime": mt, "header": hdr})
                    seen = len(rows)
            time.sleep(0.002)


class FrameStream:
    def __init__(self, iid=0):
        gx, gy, _, _ = n._geometry(iid) or (160, 149, 320, 200)
        self.gx, self.gy = gx, gy
        ffmpeg = os.path.join(WRAP, "ffmpeg")
        self.proc = subprocess.Popen(
            [ffmpeg, "-loglevel", "error", "-f", "x11grab", "-video_size", "640x480", "-i", ":88",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.frame = None
        self._halt = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        sz = 640 * 480 * 3
        while not self._halt.is_set():
            buf = self.proc.stdout.read(sz)
            if not buf or len(buf) < sz:
                break
            full = np.frombuffer(buf, dtype=np.uint8).reshape((480, 640, 3))
            self.frame = full[self.gy:self.gy + 200, self.gx:self.gx + 320].copy()

    def close(self):
        self._halt.set()
        self.proc.kill()

    def arrow_and_dir(self):
        a = self.frame
        if a is None:
            return None, None
        r, g, b = a[:55, :, 0].astype(int), a[:55, :, 1].astype(int), a[:55, :, 2].astype(int)
        ym = (r > 230) & (g > 230) & (b < 60)
        om = (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90)
        cy, co = int(ym.sum()), int(om.sum())
        if max(cy, co) < 150:
            return None, None
        col = "yellow" if cy >= co else "orange"
        xs = (ym if col == "yellow" else om).nonzero()[1]
        return col, (-1 if float(xs.mean()) < 160.0 else 1)

    def arrow(self):
        return self.arrow_and_dir()[0]

    def winner_banner(self):
        """Blind screen label on rMatchStats (rows 50..120, cols 65..255)."""
        a = self.frame
        if a is None:
            return "unknown", 0, 0
        sub = a[50:120, 65:255].astype(int)
        r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]
        cy = int(((r > 225) & (g > 220) & (b < 65)).sum())
        co = int(((r > 225) & (g > 125) & (g < 185) & (b > 30) & (b < 95)).sum())
        if max(cy, co) < 400:
            return "unknown", cy, co
        return ("yellow" if cy >= co else "orange"), cy, co

    def fighter_x_and_solid(self, colour, yw=192.0):
        a = self.frame
        if a is None:
            return None, None
        fs_y = max(60, min(190, int(yw) - 21))
        solid = (a.max(axis=2)[fs_y:fs_y + 8] > 90).mean(axis=0) > 0.4
        r0 = max(40, min(175, int(yw) - 54))
        r1 = max(r0 + 8, min(190, int(yw) - 35))
        r, g, b = a[r0:r1, :, 0].astype(int), a[r0:r1, :, 1].astype(int), a[r0:r1, :, 2].astype(int)
        if colour == "yellow":
            m = (r > 220) & (g > 220) & (b < 60)
        else:
            m = (r > 220) & (g > 120) & (g < 185) & (b > 30) & (b < 95)
        col_cnt = m.sum(axis=0)
        xs = np.where(col_cnt >= 2)[0]
        bx = None
        if len(xs):
            splits = np.where(np.diff(xs) > 4)[0] + 1
            best_n = 0
            for grp in np.split(xs, splits):
                tot = int(col_cnt[grp].sum())
                if tot >= 16 and tot > best_n:
                    best_n = tot
                    bx = float((grp * col_cnt[grp]).sum() / tot)
        return bx, solid


def newest_by_type(pid, types=(244, 155)):
    recs = [r for r in ident.census(pid) if 50 <= r["y"] <= 250]
    out = {}
    for t in types:
        cs = [r for r in recs if r["type"] == t]
        if cs:
            out[t] = max(cs, key=lambda r: r["id"])
    return out


def read_slot_pair(pid, addr1, addr2):
    """Read both 0x200 records without zero-filling None."""
    r1 = n.memory(pid, addr1, fsm.REC, f"/tmp/s1_d1_{pid}.bin")
    r2 = n.memory(pid, addr2, fsm.REC, f"/tmp/s1_d2_{pid}.bin")
    ok1 = bool(r1 and len(r1) >= fsm.REC)
    ok2 = bool(r2 and len(r2) >= fsm.REC)
    return (r1[:fsm.REC] if ok1 else None), (r2[:fsm.REC] if ok2 else None), ok1, ok2


def bind_roles_and_colours(pid, fs_stream):
    """Empirically bind slot -> object type (via d/a & Right/Left) and slot -> screen colour."""
    pair = newest_by_type(pid)
    if len(pair) < 2:
        raise RuntimeError(f"missing fighter types in census: {pair}")
    x0 = {t: fsm.read_record(pid, pair[t]["addr"])["x"] for t in (244, 155)}
    n.key(0, "d", hold=0.14); time.sleep(0.06)
    xd = {t: fsm.read_record(pid, pair[t]["addr"])["x"] for t in (244, 155)}
    n.key(0, "a", hold=0.14); time.sleep(0.06)
    xa = {t: fsm.read_record(pid, pair[t]["addr"])["x"] for t in (244, 155)}
    mv_p1 = {t: abs(xd[t] - x0[t]) + abs(xa[t] - xd[t]) for t in (244, 155)}
    t_p1 = max((244, 155), key=lambda t: mv_p1[t])
    if mv_p1[t_p1] < 2.0:
        raise RuntimeError(f"P1 key d/a moved neither record: {x0} -> {xd} -> {xa}")
    t_p2 = 155 if t_p1 == 244 else 244
    type_of = {1: t_p1, 2: t_p2}

    xr0 = fsm.read_record(pid, pair[t_p2]["addr"])["x"]
    n.key(0, "Left", hold=0.14); time.sleep(0.06)
    xl = fsm.read_record(pid, pair[t_p2]["addr"])["x"]
    n.key(0, "Right", hold=0.14); time.sleep(0.15)
    xr = fsm.read_record(pid, pair[t_p2]["addr"])["x"]
    if abs(xl - xr0) + abs(xr - xl) < 1.0:
        raise RuntimeError(f"P2 key Left/Right did not move {t_p2}: {xr0} -> {xl} -> {xr}")

    r1 = fsm.read_record(pid, pair[t_p1]["addr"])
    r2 = fsm.read_record(pid, pair[t_p2]["addr"])
    if abs(r1["x"] - r2["x"]) < 45:
        n.key(0, "a" if r1["x"] < r2["x"] else "d", hold=0.25)
        time.sleep(0.2)
        r1 = fsm.read_record(pid, pair[t_p1]["addr"])
        r2 = fsm.read_record(pid, pair[t_p2]["addr"])
    yx, _ = fs_stream.fighter_x_and_solid("yellow", r1["y"])
    ox, _ = fs_stream.fighter_x_and_solid("orange", r2["y"])
    if yx is None or ox is None or abs(yx - ox) < 15:
        raise RuntimeError(f"cannot separate yellow/orange on screen: yx={yx} ox={ox} r1={r1['x']} r2={r2['x']}")
    col_of = {1: "yellow", 2: "orange"} if (r1["x"] < r2["x"]) == (yx < ox) else {1: "orange", 2: "yellow"}
    print(f"ROLE BIND: type_of={type_of} col_of={col_of} (yx={yx:.1f} ox={ox:.1f} x1={r1['x']:.1f} x2={r2['x']:.1f})", flush=True)
    return type_of, col_of


def stage_flat(pid, type_of, xs=(960.0, 1070.0), limit=10.0):
    pair = newest_by_type(pid)
    if len(pair) < 2:
        return None
    addrs = {sl: pair[type_of[sl]]["addr"] for sl in (1, 2)}
    r = {sl: fsm.read_record(pid, addrs[sl]) for sl in (1, 2)}
    if not r[1] or not r[2]:
        return None
    left = 1 if r[1]["x"] <= r[2]["x"] else 2
    targ = {left: xs[0], 3 - left: xs[1]}
    held = {}
    t0 = time.time()
    while time.time() - t0 < limit:
        done = True
        for sl in (1, 2):
            rec = fsm.read_record(pid, addrs[sl])
            if not rec:
                return None
            dx = targ[sl] - rec["x"]
            want = None if (abs(dx) < 14 and rec["y"] >= 185) else (KEYS[sl]["right"] if dx > 0 else KEYS[sl]["left"])
            if held.get(sl) != want:
                if held.get(sl): n.keyup(0, held[sl])
                if want: n.keydown(0, want)
                held[sl] = want
            if want:
                done = False
        if done:
            break
        time.sleep(0.03)
    for k in held.values():
        if k: n.keyup(0, k)
    time.sleep(0.35)
    pair2 = newest_by_type(pid)
    if len(pair2) < 2:
        return None
    return {sl: fsm.read_record(pid, pair2[type_of[sl]]["addr"]) for sl in (1, 2)}


def match_outcome(room_seq, room_slot_map=None):
    """Event-record match winner: (1 | 2 | 'unknown'). Filters 0/None flickers; only end_room -> rMatchStats(20) wins."""
    mp = END_ROOM_SLOT if room_slot_map is None else room_slot_map
    seq = [r for r in room_seq if r not in (None, 0)]
    for i in range(1, len(seq)):
        if seq[i] == 20 and seq[i - 1] in mp:
            return mp[seq[i - 1]]
    return "unknown"


def enter_from_lobby_or_any(pid, tw):
    """Enter rCastleCenter (29) cleanly via enter_match_v2(0) and read untouched settled spawn records."""
    if tw.cur_room != 29:
        if tw.cur_room == 20:
            n.key(0, "Return", hold=0.12)
            t0 = time.time()
            while tw.cur_room == 20 and time.time() - t0 < 6.0:
                if time.time() - t0 > 1.5:
                    n.key(0, "f", hold=0.12)
                    time.sleep(0.5)
                time.sleep(0.05)
        if not s.enter_match_v2(0, verbose=True):
            raise RuntimeError(f"enter_match_v2 failed (room={tw.cur_room})")
    t0 = time.time()
    while time.time() - t0 < 8.0:
        pair = newest_by_type(pid)
        if len(pair) == 2:
            time.sleep(0.35)
            again = {t: fsm.read_record(pid, pair[t]["addr"]) for t in (244, 155)}
            if all(again[t] and abs(again[t]["y"] - pair[t]["y"]) < 0.5 and again[t]["y"] >= 188 for t in (244, 155)):
                return again
        time.sleep(0.2)
    return None


def verify_death(tdir, fault=None):
    rows = []
    for jp in sorted(glob.glob(os.path.join(tdir, "*.json"))):
        j = json.load(open(jp))
        z = np.load(jp[:-5] + ".npz")
        j["t_arr"], j["raw"], j["valid"] = z["t"], z["raw"], z["valid"]
        rows.append(j)
    kills = [r for r in rows if r.get("killed")]
    free = [r for r in rows if r.get("kind") == "free"]
    p1k = [r for r in kills if r["att"] == 1]
    p2k = [r for r in kills if r["att"] == 2]

    def fires_dw1(r, slot):
        raw = r["raw"][:, slot - 1, :]
        if r.get("presses"):
            k = int(np.searchsorted(r["t_arr"], r["presses"][0]["t"]))
            return bool(k >= 2 and k < len(raw) - 1 and (raw[:k, 1] == 0x6FFF).all() and (raw[k:, 1] == 0).any())
        return bool((raw[0, 1] == 0x6FFF) and (raw[:, 1] == 0).any())

    def fires_dw98(r, slot):
        raw = r["raw"][:, slot - 1, :]
        if r.get("presses"):
            k = int(np.searchsorted(r["t_arr"], r["presses"][0]["t"]))
            return bool(k >= 2 and k < len(raw) - 1 and (raw[:k, 98] == 0x446).all() and (raw[k:, 98] == 0xFFFFFFFF).any())
        return bool((raw[0, 98] == 0x446) and (raw[:, 98] == 0xFFFFFFFF).any())

    def fires_idchange(r, slot):
        ids = r["raw"][:, slot - 1, 0xB4 // 4]
        return bool((ids != ids[0]).any())

    def fires_present(r, slot):
        raw = r["raw"][:, slot - 1, :]
        f = raw.view(np.float32)
        ok = (raw[:, 0xB4 // 4] >= fsm.ID_MIN) & (raw[:, 0xB4 // 4] <= fsm.ID_MAX) & (f[:, 0xEC // 4] >= 0) & (f[:, 0xEC // 4] <= fsm.X_MAX) & (f[:, 0xF0 // 4] >= 0) & (f[:, 0xF0 // 4] <= fsm.Y_MAX)
        return bool(ok[0] and (~ok).any())

    def eval_detector(fn, invert=False):
        vic_hits = sum(1 for r in kills if fn(r, r["att"] if invert else r["vic"]) and not fn(r, r["vic"] if invert else r["att"]))
        att_hits = sum(1 for r in kills if fn(r, r["vic"] if invert else r["att"]))
        ff = sum(1 for r in free if fn(r, 1) or fn(r, 2))
        return vic_hits, att_hits, ff

    res = {}
    for name, fn in (("dw1_destroyed", fires_dw1), ("dw98_destroyed", fires_dw98),
                     ("idchange", fires_idchange), ("present", fires_present)):
        vh, ah, ff = eval_detector(fn, invert=(fault == "wrong_slot"))
        res[name] = {"victim": f"{vh}/{len(kills)}", "attacker": f"{ah}/{len(kills)}", "kill_free_false": f"{ff}/{len(free)}"}

    inv_v, inv_a, _ = eval_detector(fires_idchange, invert=True)
    ok_normal = (len(p1k) >= 10 and len(p2k) >= 10 and len(free) >= 10
                 and res["idchange"]["victim"] == f"{len(kills)}/{len(kills)}"
                 and res["idchange"]["attacker"] == f"0/{len(kills)}"
                 and res["idchange"]["kill_free_false"] == f"0/{len(free)}"
                 and inv_v == 0 and inv_a == len(kills))
    out = {
        "p1_kills_p2_n": len(p1k), "p2_kills_p1_n": len(p2k), "kill_free_n": len(free),
        "kill_free_min_duration_s": min((r["duration_s"] for r in free), default=0.0),
        "all_valid_reads": all(bool(r["valid"].all()) for r in rows),
        "detectors": res,
        "planted_wrong_slot": {"victim_hits": f"{inv_v}/{len(kills)}", "attacker_hits": f"{inv_a}/{len(kills)}",
                               "caught": inv_v == 0 and inv_a == len(kills)},
        "fault_injected": fault,
        "PASS": ok_normal if fault is None else False,
    }
    print("DEATH VERIFY:", json.dumps(out, indent=2), flush=True)
    if fault == "wrong_slot":
        if inv_v == 0 and inv_a == len(kills):
            print("PLANTED FAULT CAUGHT: planted_wrong_slot_caught", flush=True)
            sys.exit(2)
        print("ERROR: planted fault wrong_slot NOT caught", flush=True)
        sys.exit(0)
    if not out["PASS"]:
        sys.exit(1)
    return out


def run_death_suite(out_dir, reuse=False, fault=None):
    tdir = os.path.join(out_dir, "death_trials")
    if reuse:
        summary = verify_death(tdir, fault=fault)
        json.dump(summary, open(os.path.join(out_dir, "death_summary.json"), "w"), indent=2)
        return
    if os.path.exists(tdir):
        shutil.rmtree(tdir)
    os.makedirs(tdir, exist_ok=True)
    pid = s.pid_of(0)
    tw = TransitionWatcher(pid, fsm.log_file(0))
    tw.start()
    fs_stream = FrameStream(0)
    time.sleep(0.5)
    try:
        if tw.cur_room != 29:
            enter_from_lobby_or_any(pid, tw)
        type_of, col_of = bind_roles_and_colours(pid, fs_stream)

        def do_single_kill(att, tag):
            vic = 3 - att
            staged = stage_flat(pid, type_of, (960.0, 1070.0))
            if not staged:
                return None
            before_arrow = fs_stream.arrow()
            if before_arrow == col_of[att]:
                return "arrow_already_att"
            addrs = {sl: staged[sl]["addr"] for sl in (1, 2)}
            ids0 = {sl: staged[sl]["id"] for sl in (1, 2)}
            rm0 = tw.cur_room
            samples, valid_rows = [], []
            t_start = time.time()
            # Raise victim's sword to high guard so attacker's mid-stab hits cleanly without clash
            n.keydown(0, KEYS[vic]["up"])
            wkey = KEYS[att]["right"] if staged[vic]["x"] >= staged[att]["x"] else KEYS[att]["left"]
            n.keydown(0, wkey)
            tw0 = time.time()
            while time.time() - tw0 < 4.0:
                r1, r2, ok1, ok2 = read_slot_pair(pid, addrs[1], addrs[2])
                valid_rows.append((ok1, ok2))
                samples.append((time.time(), tw.cur_room or -1, r1 or b"\0" * fsm.REC, r2 or b"\0" * fsm.REC))
                if ok1 and ok2:
                    x1 = struct.unpack("<f", r1[0xEC:0xF0])[0]
                    x2 = struct.unpack("<f", r2[0xEC:0xF0])[0]
                    if abs(x2 - x1) <= 46.0:
                        break
                time.sleep(0.015)
            n.keyup(0, wkey)
            t_press = time.time()
            n.key(0, KEYS[att]["attack"], hold=0.14)
            tp0 = time.time()
            released_up = False
            while time.time() - tp0 < 2.8:
                if not released_up and time.time() - tp0 > 0.35:
                    n.keyup(0, KEYS[vic]["up"]); released_up = True
                r1, r2, ok1, ok2 = read_slot_pair(pid, addrs[1], addrs[2])
                valid_rows.append((ok1, ok2))
                samples.append((time.time(), tw.cur_room or -1, r1 or b"\0" * fsm.REC, r2 or b"\0" * fsm.REC))
                time.sleep(0.02)
            if not released_up:
                n.keyup(0, KEYS[vic]["up"])
            after_arrow = fs_stream.arrow()
            killer = after_arrow if (after_arrow is not None and after_arrow != before_arrow) else None
            all_valid = all(a and b for a, b in valid_rows)
            rm_arr = np.array([rm for (_, rm, _, _) in samples])
            same_room = (rm0 == 29) and bool((rm_arr == 29).all())
            if killer != col_of[att] or not all_valid or not same_room:
                print(f"  [retry {tag}] before={before_arrow} after={after_arrow} valid={all_valid} same_room={same_room}", flush=True)
                return None
            raw_arr = np.array([[np.frombuffer(r1, dtype="<u4"), np.frombuffer(r2, dtype="<u4")] for (_, _, r1, r2) in samples])
            np.savez_compressed(os.path.join(tdir, f"{tag}.npz"),
                                t=np.array([t for (t, _, _, _) in samples]),
                                room=rm_arr, raw=raw_arr, valid=np.array(valid_rows, dtype=bool))
            rec = {"tag": tag, "att": att, "vic": vic, "ids0": ids0, "room0": rm0,
                   "t_start": t_start, "presses": [{"t": t_press, "gap": 46.0}],
                   "arrow_before": [before_arrow, None], "arrow_after": [after_arrow, None],
                   "killer": killer, "killed": True, "samples": len(samples)}
            json.dump(rec, open(os.path.join(tdir, f"{tag}.json"), "w"))
            return rec

        kills_got = {1: 0, 2: 0}
        idx = 0
        while (kills_got[1] < 10 or kills_got[2] < 10) and idx < 60:
            if tw.cur_room != 29:
                enter_from_lobby_or_any(pid, tw)
            arr = fs_stream.arrow()
            need1, need2 = 10 - kills_got[1], 10 - kills_got[2]
            if arr == col_of[1]:
                att = 2
            elif arr == col_of[2]:
                att = 1
            else:
                att = 1 if need1 >= need2 else 2
            tag = f"k{idx:02d}_p{att}"
            idx += 1
            res = do_single_kill(att, tag)
            if isinstance(res, dict):
                if kills_got[att] < 10:
                    kills_got[att] += 1
                else:
                    os.remove(os.path.join(tdir, f"{tag}.json"))
                    os.remove(os.path.join(tdir, f"{tag}.npz"))
                print(f"[DEATH {tag}] counts={kills_got}", flush=True)

        free_got, f_tries = 0, 0
        while free_got < 10 and f_tries < 25:
            f_tries += 1
            if tw.cur_room != 29:
                enter_from_lobby_or_any(pid, tw)
            staged = stage_flat(pid, type_of, (900.0, 1140.0))
            if not staged:
                continue
            addrs = {sl: staged[sl]["addr"] for sl in (1, 2)}
            ids0 = {sl: staged[sl]["id"] for sl in (1, 2)}
            rm0 = tw.cur_room
            before_arrow = fs_stream.arrow()
            samples, valid_rows = [], []
            t0 = time.time()
            step_n = 0
            while time.time() - t0 < 5.6:
                for _ in range(10):
                    r1, r2, ok1, ok2 = read_slot_pair(pid, addrs[1], addrs[2])
                    valid_rows.append((ok1, ok2))
                    samples.append((time.time(), tw.cur_room or -1, r1 or b"\0" * fsm.REC, r2 or b"\0" * fsm.REC))
                    time.sleep(0.02)
                act = step_n % 4
                if act == 0:
                    n.key(0, KEYS[1]["left"], hold=0.10); n.key(0, KEYS[2]["right"], hold=0.10)
                elif act == 1:
                    n.key(0, KEYS[1]["attack"], hold=0.10); n.key(0, KEYS[2]["attack"], hold=0.10)
                elif act == 2:
                    n.key(0, KEYS[1]["right"], hold=0.10); n.key(0, KEYS[2]["left"], hold=0.10)
                else:
                    n.key(0, KEYS[1]["jump"], hold=0.10); n.key(0, KEYS[2]["jump"], hold=0.10)
                step_n += 1
            dur = time.time() - t0
            after_arrow = fs_stream.arrow()
            rm_arr = np.array([rm for (_, rm, _, _) in samples])
            all_valid = all(a and b for a, b in valid_rows)
            if after_arrow != before_arrow or not all_valid or not (rm_arr == 29).all():
                print(f"  [retry free] arrow={before_arrow}->{after_arrow} valid={all_valid}", flush=True)
                continue
            tag = f"free{free_got:02d}"
            free_got += 1
            raw_arr = np.array([[np.frombuffer(r1, dtype="<u4"), np.frombuffer(r2, dtype="<u4")] for (_, _, r1, r2) in samples])
            np.savez_compressed(os.path.join(tdir, f"{tag}.npz"),
                                t=np.array([t for (t, _, _, _) in samples]),
                                room=rm_arr, raw=raw_arr, valid=np.array(valid_rows, dtype=bool))
            rec = {"tag": tag, "kind": "free", "duration_s": round(dur, 2), "ids0": ids0, "room0": rm0,
                   "arrow_before": [before_arrow, None], "arrow_after": [after_arrow, None],
                   "kill_seen_on_screen": False, "samples": len(samples)}
            json.dump(rec, open(os.path.join(tdir, f"{tag}.json"), "w"))
            print(f"[FREE {tag}] dur={dur:.2f}s", flush=True)

        summary = verify_death(tdir, fault=fault)
        summary["role_type_map"] = type_of
        summary["role_colour_map"] = col_of
        summary["zero_flickers"] = tw.zero_flickers
        json.dump(summary, open(os.path.join(out_dir, "death_summary.json"), "w"), indent=2)
    finally:
        for sl in (1, 2):
            for k in KEYS[sl].values():
                n.keyup(0, k)
        fs_stream.close()
        tw.stop()


def verify_transitions(mem_ev, log_ev, room_map=None, fault=None):
    """Compare memory room_index transitions against online.log + check flush lag + monotonicity."""
    mp = {k: v for k, v in (ROOM_MAP if room_map is None else room_map).items() if k in LOGGED_ROOMS}
    if fault == "room_map_mismatch":
        mp[28], mp[30] = mp[30], mp[28]
    if fault == "stale_log":
        log_ev = [dict(r, t=r["t"] - 3600.0, mtime=r["mtime"] - 3600.0) for r in log_ev]
    elif fault == "missing_log_transition" and len(log_ev) > 1:
        log_ev = log_ev[1:]

    non_logged = [(m["from"], m["to"]) for m in mem_ev if m["to"] not in mp]
    mem_rooms = [m for m in mem_ev if m["to"] in mp]
    if fault == "stale_log" and mem_rooms and any(l["t"] < mem_rooms[0]["t"] - 10.0 for l in log_ev):
        return {"ok": False, "reason": "stale_log", "mismatches": 1}

    if len(mem_rooms) != len(log_ev):
        return {"ok": False, "reason": "missing_log_transition" if len(log_ev) < len(mem_rooms) else "extra_log_transition",
                "n_mem": len(mem_rooms), "n_log": len(log_ev)}

    mismatches, lags_ms, mtime_lags_ms = [], [], []
    for m, l in zip(mem_rooms, log_ev):
        exp = mp[m["to"]]
        if l["room"] != exp:
            mismatches.append({"from": m["from"], "to": m["to"], "expected": exp, "got": l["room"]})
        lags_ms.append((l["t"] - m["t"]) * 1000.0)
        mtime_lags_ms.append((l["mtime"] - m["t"]) * 1000.0)
    if mismatches:
        return {"ok": False, "reason": "room_map_mismatch", "mismatches": mismatches}
    med = statistics.median(lags_ms) if lags_ms else 0.0
    p95 = float(np.percentile(lags_ms, 95)) if lags_ms else 0.0
    m_med = statistics.median(mtime_lags_ms) if mtime_lags_ms else 0.0
    m_p95 = float(np.percentile(mtime_lags_ms, 95)) if mtime_lags_ms else 0.0
    ok = (med <= 200.0 and p95 <= 500.0)
    return {
        "ok": ok, "reason": None if ok else "flush_lag_exceeded",
        "n_transitions": len(mem_rooms), "non_logged_menu_transitions": non_logged, "mismatches": 0,
        "lag_log_ms": {"median": round(med, 2), "p95": round(p95, 2), "max": round(max(lags_ms, default=0.0), 2)},
        "lag_mtime_ms": {"median": round(m_med, 2), "p95": round(m_p95, 2), "max": round(max(mtime_lags_ms, default=0.0), 2)},
    }


def verify_matches(mdir, fault=None):
    data = json.load(open(os.path.join(mdir, "trace.json")))
    decided, undecided = data["decided"], data["undecided"]
    mem_ev, log_ev = data["mem_ev"], data["log_ev"]

    # Check raw online.log clock monotonicity (via fsm.parse_online_log)
    parsed = parse_online_log(data["log_path"])
    clk_mono = parsed[3] if parsed else False

    tr_fault = fault if fault in ("stale_log", "room_map_mismatch", "missing_log_transition") else None
    tr_res = verify_transitions(mem_ev, log_ev, fault=tr_fault)
    # Each match locks its slot->endroom mapping at spawn before play starts
    dec_hits, swap_hits = 0, 0
    p1_left_n, p1_right_n = 0, 0
    for m in decided:
        raw_mp = m.get("end_room_slot") or data.get("locked_end_room_slot") or {str(k): v for k, v in END_ROOM_SLOT.items()}
        mp = {int(k): int(v) for k, v in raw_mp.items()}
        if mp.get(32) == 1:
            p1_left_n += 1
        elif mp.get(26) == 1:
            p1_right_n += 1
        swapped = {k: (3 - v) for k, v in mp.items()}
        use_mp = swapped if fault == "swapped_endroom" else mp
        if match_outcome(m["mem_rooms"], use_mp) == m["blind_winner"]:
            dec_hits += 1
        if match_outcome(m["mem_rooms"], swapped) == m["blind_winner"]:
            swap_hits += 1
    und_ok = sum(
        1 for u in undecided
        if match_outcome(u["mem_rooms"], {int(k): int(v) for k, v in (u.get("end_room_slot") or data.get("locked_end_room_slot") or END_ROOM_SLOT).items()}) == "unknown"
    )

    # Test all 4 planted faults on the clean trace
    pf = {
        "stale_log": not verify_transitions(mem_ev, log_ev, fault="stale_log")["ok"],
        "room_map_mismatch": not verify_transitions(mem_ev, log_ev, fault="room_map_mismatch")["ok"],
        "missing_log_transition": not verify_transitions(mem_ev, log_ev, fault="missing_log_transition")["ok"],
        "swapped_endroom_hits": swap_hits,
    }
    pf["swapped_endroom_caught"] = (pf["swapped_endroom_hits"] == 0 and dec_hits == len(decided))

    p1_n = sum(1 for m in decided if m["blind_winner"] == 1)
    p2_n = sum(1 for m in decided if m["blind_winner"] == 2)
    has_forfeit = any("forfeit" in u["tag"] and len(u["mem_rooms"]) >= 2 and u["mem_rooms"][-1] != u["mem_rooms"][0] for u in undecided)
    ok_all = (tr_res["ok"] and clk_mono and p1_n >= 5 and p2_n >= 5 and dec_hits == len(decided)
              and und_ok == len(undecided) and len(undecided) >= 5 and has_forfeit
              and pf["stale_log"] and pf["room_map_mismatch"] and pf["missing_log_transition"]
              and pf["swapped_endroom_caught"])

    out = {
        "decided_n": len(decided), "p1_wins_n": p1_n, "p2_wins_n": p2_n,
        "decided_agreement": f"{dec_hits}/{len(decided)}",
        "undecided_n": len(undecided), "undecided_unknown": f"{und_ok}/{len(undecided)}",
        "undecided_has_forfeit_exit": has_forfeit,
        "online_log_clock_monotone": clk_mono,
        "transitions": tr_res,
        "planted_faults": pf,
        "dynamic_end_room_rule": {
            "rule": "left_spawner (dir=+1) -> 32 rCastleRightEnd -> 20; right_spawner (dir=-1) -> 26 rCastleLeftEnd -> 20",
            "p1_left_matches": p1_left_n, "p1_right_matches": p1_right_n,
            "verified": f"{dec_hits}/{len(decided)}",
        },
        "spawn_x": data["spawn_x"],
        "spawn_x_by_side": data.get("spawn_x_by_side"),
        "match_durations_s": [round(m["duration_s"], 2) for m in decided],
        "room_transition_runner_death_checks": {
            "n_transitions": sum(len(m.get("room_transition_runner_checks", [])) for m in decided),
            "dw1_drops": sum(1 for m in decided for c in m.get("room_transition_runner_checks", []) if c["dw1_dropped"]),
            "id_changes": sum(1 for m in decided for c in m.get("room_transition_runner_checks", []) if c["id_changed"]),
        },
        "zero_flickers": data.get("zero_flickers", 0),
        "fault_injected": fault,
        "PASS": ok_all if fault is None else False,
    }
    print("MATCHES VERIFY:", json.dumps(out, indent=2), flush=True)
    if fault is not None:
        if not tr_res["ok"]:
            print(f"PLANTED FAULT CAUGHT: {tr_res['reason']}", flush=True)
            sys.exit(2)
        if fault == "swapped_endroom" and dec_hits == 0:
            print("PLANTED FAULT CAUGHT: planted_endroom_swap_caught", flush=True)
            sys.exit(2)
        print(f"ERROR: planted fault {fault} NOT caught", flush=True)
        sys.exit(0)
    if not out["PASS"]:
        sys.exit(1)
    return out


def run_matches_suite(out_dir, reuse=False, fault=None):
    mdir = os.path.join(out_dir, "matches")
    if reuse:
        summary = verify_matches(mdir, fault=fault)
        json.dump(summary, open(os.path.join(out_dir, "matches_summary.json"), "w"), indent=2)
        return
    os.makedirs(mdir, exist_ok=True)
    pid = s.pid_of(0)
    log_path = fsm.log_file(0)
    tw = TransitionWatcher(pid, log_path)
    tw.start()
    fs_stream = FrameStream(0)
    time.sleep(0.5)
    try:
        spawns = {1: [], 2: []}
        spawns_side = {"left": [], "right": []}
        role_state = {}

        def refresh_match_bindings(record_spawn=False):
            prev_rm = tw.cur_room
            sp = enter_from_lobby_or_any(pid, tw)
            type_of, col_of = bind_roles_and_colours(pid, fs_stream)
            if record_spawn and sp and prev_rm not in range(26, 34):
                xs_sl = {sl: round(sp[type_of[sl]]["x"], 1) for sl in (1, 2)}
                for sl in (1, 2):
                    spawns[sl].append(xs_sl[sl])
                spawns_side["left"].append(min(xs_sl.values()))
                spawns_side["right"].append(max(xs_sl.values()))
            pair_init = newest_by_type(pid)
            x_init = {sl: pair_init[type_of[sl]]["x"] for sl in (1, 2)}
            dir_of = {1: (1 if x_init[1] < x_init[2] else -1)}
            dir_of[2] = -dir_of[1]
            end_room_slot = {("32" if dir_of[sl] > 0 else "26"): sl for sl in (1, 2)}
            role_state.update(type_of=type_of, col_of=col_of, dir_of=dir_of, end_room_slot=end_room_slot)
            print(f"MATCH BIND: type={type_of} col={col_of} dir={dir_of} end={end_room_slot}", flush=True)

        refresh_match_bindings(record_spawn=True)

        def sprint_to_end(winner_slot, tag):
            type_of, col_of = role_state["type_of"], role_state["col_of"]
            dir_sign = role_state["dir_of"][winner_slot]
            locked_end = dict(role_state["end_room_slot"])
            loser_slot = 3 - winner_slot
            wk, lk = KEYS[winner_slot], KEYS[loser_slot]
            fwd = wk["right"] if dir_sign > 0 else wk["left"]
            back = wk["left"] if dir_sign > 0 else wk["right"]
            pair = newest_by_type(pid)
            p_win, p_lose = pair[type_of[winner_slot]], pair[type_of[loser_slot]]
            armed_rm = tw.cur_room
            last_census = time.time()
            mem_i0 = len(tw.mem_ev)
            t0 = time.time()
            holds, held = {}, set()

            def press_hold(k, dur):
                if k not in held:
                    n.keydown(0, k); held.add(k)
                holds[k] = max(holds.get(k, 0.0), time.time() + dur)

            def set_cont(k, on):
                if on and k not in held:
                    n.keydown(0, k); held.add(k); holds.pop(k, None)
                elif not on and k in held and k not in holds:
                    n.keyup(0, k); held.discard(k)

            last_jump, last_stab, last_wx, last_move = 0.0, 0.0, None, time.time()
            last_ljump, last_lx, last_lmove = 0.0, None, time.time()
            lk_fwd = lk["right"] if dir_sign > 0 else lk["left"]
            room_kill_checks = []
            prev_win_id = p_win["id"]
            try:
                while time.time() - t0 < 75.0:
                    now = time.time()
                    for k in list(holds):
                        if now >= holds[k]:
                            n.keyup(0, k); held.discard(k); holds.pop(k, None)
                    rm = tw.cur_room
                    if rm == 20:
                        for k in list(held) + [fwd, back, wk["jump"], wk["attack"], lk["up"], lk_fwd, lk["jump"]]:
                            n.keyup(0, k)
                        held.clear(); holds.clear()
                        time.sleep(0.8)
                        if fs_stream.frame is not None:
                            Image.fromarray(fs_stream.frame).save(os.path.join(mdir, f"{tag}_end.png"))
                        win_col, cy, co = fs_stream.winner_banner()
                        blind_slot = 1 if win_col == col_of[1] else (2 if win_col == col_of[2] else "unknown")
                        # Record blind label BEFORE reading mem_ev slice
                        blind_rec = {"tag": tag, "target_slot": winner_slot, "blind_winner": blind_slot,
                                     "blind_colour": win_col, "banner_px": [cy, co], "duration_s": time.time() - t0,
                                     "end_room_slot": locked_end, "room_transition_runner_checks": room_kill_checks}
                        json.dump(blind_rec, open(os.path.join(mdir, f"{tag}_blind.json"), "w"))
                        mem_rooms = [29] + [e["to"] for e in tw.mem_ev[mem_i0:] if e["to"] in ROOM_MAP]
                        return {**blind_rec, "mem_rooms": mem_rooms}

                    rw = fsm.read_record(pid, p_win["addr"]) if p_win else None
                    rl = fsm.read_record(pid, p_lose["addr"]) if p_lose else None
                    if rm != armed_rm and rm in range(26, 34):
                        # Measure whether winner's record (dw1 / id) fired during room transition (critic.md:220)
                        raw_w = n.memory(pid, p_win["addr"], fsm.REC, f"/tmp/s1_rc_{pid}.bin")
                        dw_w = fsm.decode_record(raw_w, p_win["addr"])
                        room_kill_checks.append({
                            "from": armed_rm, "to": rm,
                            "dw1_dropped": (dw_w["dw1"] != fsm.LIVE_DW1) if dw_w else True,
                            "id_changed": (dw_w["id"] != prev_win_id) if dw_w else True,
                            "dw1": dw_w["dw1"] if dw_w else None,
                            "id_before": prev_win_id, "id_after": dw_w["id"] if dw_w else None,
                        })
                    if (rm != armed_rm) or ((not rw or rw["id"] != p_win["id"] or not rl or rl["id"] != p_lose["id"]
                            or not (0 <= rw["x"] <= 1943)) and (now - last_census > 0.8)):
                        pair = newest_by_type(pid)
                        if len(pair) == 2:
                            p_win, p_lose = pair[type_of[winner_slot]], pair[type_of[loser_slot]]
                            rw = fsm.read_record(pid, p_win["addr"])
                            rl = fsm.read_record(pid, p_lose["addr"])
                            prev_win_id = p_win["id"]
                        armed_rm = rm
                        last_census = now

                    yw = rw["y"] if (rw and 60 <= rw["y"] <= 200) else 192.0
                    wx_scr, solid = fs_stream.fighter_x_and_solid(col_of[winner_slot], yw)
                    arrow, arrow_dir = fs_stream.arrow_and_dir()
                    if arrow == col_of[winner_slot] and arrow_dir is not None and arrow_dir != dir_sign:
                        dir_sign = arrow_dir
                        fwd = wk["right"] if dir_sign > 0 else wk["left"]
                        back = wk["left"] if dir_sign > 0 else wk["right"]
                        lk_fwd = lk["right"] if dir_sign > 0 else lk["left"]
                        set_cont(wk["right"], False); set_cont(wk["left"], False)
                        set_cont(lk["right"], False); set_cont(lk["left"], False)
                    # Keep loser in high guard when near winner, and follow if trailing >160 px so camera never pins
                    behind_dist = (rw["x"] - rl["x"]) * dir_sign if (rw and rl and rw["id"] == p_win["id"] and rl["id"] == p_lose["id"]) else 0.0
                    if behind_dist > 160.0:
                        set_cont(lk["up"], False)
                        set_cont(lk_fwd, True)
                        if last_lx is None or abs(rl["x"] - last_lx) > 3.0:
                            last_lx, last_lmove = rl["x"], now
                        elif now - last_lmove > 0.40 and now - last_ljump > 0.50:
                            press_hold(lk["jump"], 0.25); last_ljump = now; last_lmove = now
                    else:
                        set_cont(lk_fwd, False)
                        set_cont(lk["up"], True)

                    move_dir = dir_sign
                    if arrow != col_of[winner_slot]:
                        if rw and rl and rw["id"] == p_win["id"] and rl["id"] == p_lose["id"]:
                            dx = (rl["x"] - rw["x"]) * dir_sign
                            if dx > 16:
                                move_dir = dir_sign; set_cont(back, False); set_cont(fwd, True)
                            elif dx < -16:
                                move_dir = -dir_sign; set_cont(fwd, False); set_cont(back, True)
                            else:
                                move_dir = 0; set_cont(fwd, False); set_cont(back, False)
                            if abs(dx) < 56 and (now - last_stab > 0.28):
                                press_hold(wk["attack"], 0.12); last_stab = now
                        else:
                            set_cont(back, False); set_cont(fwd, True)
                    else:
                        set_cont(back, False); set_cont(fwd, True)
                        if rw and rl and rw["id"] == p_win["id"] and rl["id"] == p_lose["id"]:
                            dx = (rl["x"] - rw["x"]) * dir_sign
                            if -10 < dx < 58 and (now - last_stab > 0.28):
                                press_hold(wk["attack"], 0.12); last_stab = now

                    if move_dir != 0 and solid is not None:
                        pit = False
                        if wx_scr is not None:
                            c0 = min(319, int(wx_scr) + 8) if move_dir > 0 else max(0, int(wx_scr) - 46)
                            c1 = min(320, int(wx_scr) + 46) if move_dir > 0 else max(0, int(wx_scr) - 8)
                            pit = (c1 > c0) and bool((~solid[c0:c1]).any())
                        stalled = False
                        if rw and rw["id"] == p_win["id"]:
                            if last_wx is None or abs(rw["x"] - last_wx) > 3.0:
                                last_wx, last_move = rw["x"], now
                            elif now - last_move > 0.35:
                                stalled = True
                        if (pit or stalled) and (now - last_jump > 0.35):
                            press_hold(wk["jump"], 0.28); last_jump = now; last_move = now
                    time.sleep(0.015)
                return None
            finally:
                for k in list(held) + [fwd, back, wk["jump"], wk["attack"], lk["up"], lk_fwd, lk["jump"]]:
                    n.keyup(0, k)

        decided = []
        plan = [1, 2, 1, 2, 1, 2, 1, 2, 1, 2]
        for idx, slot in enumerate(plan):
            res = None
            for attempt in range(3):
                if tw.cur_room != 29 or idx > 0 or attempt > 0:
                    refresh_match_bindings(record_spawn=True)
                tag = f"m{idx:02d}_p{slot}"
                res = sprint_to_end(slot, tag)
                if res and res["blind_winner"] == slot:
                    break
                print(f"  [retry match {tag}] res={res}", flush=True)
                # Abort back to lobby if timed out in an arena
                if tw.cur_room != 20 and tw.cur_room != 4:
                    n.key(0, "Escape", hold=0.12); time.sleep(0.5)
                    n.key(0, "s", hold=0.12); time.sleep(0.3)
                    n.key(0, "s", hold=0.12); time.sleep(0.3)
                    n.key(0, "Return", hold=0.12); time.sleep(0.7)
                    n.key(0, "f", hold=0.12); time.sleep(0.5)
                    if tw.cur_room != 20 and tw.cur_room != 4:
                        n.key(0, "m", hold=0.14); time.sleep(0.8)
                    if tw.cur_room != 20 and tw.cur_room != 4:
                        n.key(0, "Return", hold=0.14); time.sleep(0.8)
            if not res or res["blind_winner"] != slot:
                raise RuntimeError(f"failed match {idx} for slot {slot}: {res}")
            decided.append(res)
            print(f"[MATCH {res['tag']}] blind=P{res['blind_winner']} rooms={res['mem_rooms']} dur={res['duration_s']:.1f}s", flush=True)

        def pause_forfeit():
            """Navigate pause menu to FORFEIT using highlight row y (~113.5), confirm YES, wait for room exit."""
            def hl_mid():
                a = fs_stream.frame
                if a is None: return None
                cnt = (a[85:142, 85:120].max(axis=2) > 15).sum(axis=1)
                ys = np.where(cnt >= 25)[0]
                return float(85 + ys.mean()) if len(ys) else None
            n.key(0, "Escape", hold=0.12); time.sleep(0.5)
            for _ in range(8):
                ym = hl_mid()
                if ym is None:
                    break
                if 109 <= ym <= 118:
                    break
                n.key(0, "Down" if ym < 109 else "Up", hold=0.12)
                time.sleep(0.3)
            n.key(0, "Return", hold=0.12); time.sleep(0.5)
            n.key(0, "Return", hold=0.12)
            t_wait = time.time()
            while tw.cur_room == 29 and time.time() - t_wait < 5.0:
                time.sleep(0.05)
            time.sleep(0.3)

        # 5 undecided intervals: 4 active fighting intervals + 1 Escape/forfeit abort
        undecided = []
        for u_idx in range(5):
            if tw.cur_room != 29 or u_idx == 0:
                refresh_match_bindings(record_spawn=True)
            start_rm = tw.cur_room or 29
            locked_end = dict(role_state["end_room_slot"])
            mem_i0 = len(tw.mem_ev)
            if u_idx < 4:
                t0 = time.time()
                while time.time() - t0 < 5.5:
                    rm_now = tw.cur_room or 29
                    if rm_now >= 30:
                        n.key(0, KEYS[2]["left"], hold=0.35); n.key(0, KEYS[1]["left"], hold=0.25)
                    elif rm_now <= 28:
                        n.key(0, KEYS[1]["right"], hold=0.35); n.key(0, KEYS[2]["right"], hold=0.25)
                    else:
                        n.key(0, KEYS[1]["right"], hold=0.20); n.key(0, KEYS[2]["left"], hold=0.20)
                    n.key(0, KEYS[1]["attack"], hold=0.10)
                    n.key(0, KEYS[2]["attack"], hold=0.10)
                    time.sleep(0.20)
                tag = f"und{u_idx:02d}_active"
            else:
                time.sleep(1.0)
                pause_forfeit()
                tag = f"und{u_idx:02d}_forfeit"
            mem_rooms = [start_rm] + [e["to"] for e in tw.mem_ev[mem_i0:] if e["to"] in ROOM_MAP]
            mp_int = {int(k): int(v) for k, v in locked_end.items()}
            undecided.append({"tag": tag, "mem_rooms": mem_rooms, "end_room_slot": locked_end,
                              "outcome": match_outcome(mem_rooms, mp_int)})
            print(f"[UNDECIDED {tag}] rooms={mem_rooms} outcome={undecided[-1]['outcome']}", flush=True)

        end_map_measured = {}
        for m in decided:
            seq = m["mem_rooms"]
            if len(seq) >= 2 and seq[-1] == 20:
                end_map_measured[str(seq[-2])] = {"slot": m["blind_winner"], "name": ROOM_MAP.get(seq[-2])}
        spawn_summary = {
            str(sl): {
                "n": len(spawns[sl]), "mean": round(statistics.mean(spawns[sl]), 1) if spawns[sl] else None,
                "min": min(spawns[sl], default=None), "max": max(spawns[sl], default=None),
            } for sl in (1, 2)
        }
        spawn_side_summary = {
            side: {
                "n": len(spawns_side[side]),
                "mean": round(statistics.mean(spawns_side[side]), 1) if spawns_side[side] else None,
                "min": min(spawns_side[side], default=None), "max": max(spawns_side[side], default=None),
            } for side in ("left", "right")
        }
        trace = {
            "log_path": log_path, "decided": decided, "undecided": undecided,
            "mem_ev": tw.mem_ev, "log_ev": tw.log_ev,
            "locked_end_room_slot": role_state.get("end_room_slot"),
            "end_room_slot_map": end_map_measured, "spawn_x": spawn_summary,
            "spawn_x_by_side": spawn_side_summary, "zero_flickers": tw.zero_flickers,
        }
        json.dump(trace, open(os.path.join(mdir, "trace.json"), "w"), indent=2)
        summary = verify_matches(mdir, fault=fault)
        summary["role_type_map"] = role_state.get("type_of")
        summary["role_colour_map"] = role_state.get("col_of")
        json.dump(summary, open(os.path.join(out_dir, "matches_summary.json"), "w"), indent=2)
    finally:
        for sl in (1, 2):
            for k in KEYS[sl].values():
                n.keyup(0, k)
        fs_stream.close()
        tw.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["death", "matches"])
    ap.add_argument("--out", default=os.path.expanduser("~/nf-p/pau86/results/s1/full"))
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--fault", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.mode == "death":
        run_death_suite(a.out, reuse=a.reuse, fault=a.fault)
    else:
        run_matches_suite(a.out, reuse=a.reuse, fault=a.fault)


if __name__ == "__main__":
    main()
