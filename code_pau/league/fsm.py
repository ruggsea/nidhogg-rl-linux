"""league/fsm.py - read-only game state from online.log, room index, and pinned fighter records.

Read-only boundary (`PLAN_SELFPLAY.md` 0fb45d9): no key presses, reset logic, reward math, or
learner code. Resolves `3835740` / `2903709`:
  * `parse_online_log` + `LogTailer`: handles `online_prev.log` rotation, `Nidhogg ... started`
    launch headers, `(inode, size, offset)` tailing, cold-launch missing-file guards, 12h/24h
    header-vs-line checks, midnight rollover, and explicit monotonicity checks.
  * `room`: reads `ROOM_OFF` via pid-scoped `/tmp/nid_fsm_room_<pid>.bin`, filtering transient `0`
    (`__Setup`) and `None` flickers.
  * `Fighters`: pins `(addr, id, type_word)` per slot (never assumes `{1: 155, 2: 244}` or drops
    jumpers via one-shot `FLOOR`), batches reads with `n.memory_many`, enforces `sane()` with
    `ID_MIN..ID_MAX = 90000..100000000` (shared with `tools/identity.py`; widened from 1000000 after live IDs reached 1000282 on 2026-12-19), and checks `+0xB4/+0xB8`
    and `+0x04` (`0x6FFF` live vs `0` destroyed).
"""
from __future__ import annotations

import math, os, re, struct, time

import nidlinux as n
import nidstate as s

REC = 0x200
ID_MIN, ID_MAX = 90000, 100000000
X_MAX, Y_MAX = 1943.0, 260.0
LIVE_DW1 = 0x6FFF

LOG_REL = "pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log"
PREV_REL = "pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online_prev.log"
HEADER_RE = re.compile(r"^Nidhogg .* started (\d+/\d+/\d+) (\d+):(\d+):(\d+) (AM|PM)$")
LINE_RE = re.compile(r"^(\d+):(\d+):(\d+) H\d \[room\] (\w+) ")

# S-1 measured Castle + menu room indices (1932d0f).
ROOM_MAP = {
    2: "rMainMenu", 3: "rMultiMenu", 4: "rOnlineLobby", 17: "rLevelSelect",
    20: "rMatchStats", 21: "rTutorial", 25: "rPreMatch",
    26: "rCastleLeftEnd", 27: "rCastleLeftB", 28: "rCastleLeftA", 29: "rCastleCenter",
    30: "rCastleRightA", 31: "rCastleRightB", 32: "rCastleRightEnd", 33: "rCastleSuddenDeath",
}
# Nidhogg writes online.log only from rOnlineLobby (4) onward; rMainMenu (2) is not logged.
LOGGED_ROOMS = frozenset({4, 17, 20, 26, 27, 28, 29, 30, 31, 32, 33})
ARENA_ROOMS = frozenset(range(26, 34))


def _farm_dir():
    return os.environ.get("NIDFARM", os.path.expanduser("~/nf-p/pau86"))


def log_file(iid=0, prev=False):
    rel = PREV_REL if prev else LOG_REL
    return os.path.join(_farm_dir(), "inst", str(iid), rel)


def parse_header(line):
    m = HEADER_RE.match(line.strip())
    if not m:
        return None
    hh = int(m[2]) % 12 + (12 if m[5] == "PM" else 0)
    return {"raw": line.strip(), "date": m[1], "ampm": m[5],
            "hms": hh * 3600 + int(m[3]) * 60 + int(m[4])}


def parse_online_log(path):
    """Parse one online*.log file -> {header, rows, mtime, inode, size, monotone, jumps} or None."""
    try:
        st = os.stat(path)
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    if not raw or not raw.endswith(b"\n"):
        return None
    lines = raw.decode("latin-1").splitlines()
    hdr = parse_header(lines[0]) if lines else None
    if hdr is None:
        return None
    rows, jumps = [], []
    day_off, last_t = 0, None
    for idx, ln in enumerate(lines[1:], 1):
        m = LINE_RE.match(ln)
        if not m:
            continue
        h, mi, se, rm = int(m[1]), int(m[2]), int(m[3]), m[4]
        # Header uses 12h AM/PM while [room] lines are 24h; fix if a line ever arrives 12h in PM.
        if hdr["ampm"] == "PM" and hdr["hms"] >= 43200 and h < 12 and last_t is None and (h * 3600 + mi * 60 + se) + 43200 >= hdr["hms"] - 5:
            h += 12
        t = h * 3600 + mi * 60 + se + day_off
        if last_t is not None and t < last_t:
            if last_t - day_off >= 12 * 3600 and (h * 3600 + mi * 60 + se) < 12 * 3600:  # day rollover
                day_off += 86400
                t += 86400
            else:
                jumps.append((idx, last_t, t))
        last_t = t
        rows.append({"idx": idx, "t": t, "room": rm, "line": ln.strip()})
    return {"header": hdr["raw"], "rows": rows, "mtime": st.st_mtime, "inode": st.st_ino,
            "size": st.st_size, "monotone": len(jumps) == 0, "backward_jumps": jumps}


def online_log(iid=0, path=None, include_prev=False):
    """Return (rows, meta_dict). Handles missing files and optional online_prev.log chronological order."""
    p = path or log_file(iid, prev=False)
    cur = parse_online_log(p)
    rows = []
    monotone = True
    jumps = []
    if include_prev and path is None:
        prev_p = log_file(iid, prev=True)
        prev = parse_online_log(prev_p)
        if prev is not None and (cur is None or prev["header"] != cur["header"]):
            for r in prev["rows"]:
                rows.append({**r, "gen": 0})
            monotone = monotone and prev["monotone"]
            jumps.extend(("prev", j) for j in prev["backward_jumps"])
    if cur is not None:
        gen = 1 if rows else 0
        for r in cur["rows"]:
            rows.append({**r, "gen": gen})
        monotone = monotone and cur["monotone"]
        jumps.extend(("cur", j) for j in cur["backward_jumps"])
    meta = {"mtime": cur["mtime"] if cur else None, "header": cur["header"] if cur else None,
            "monotone": monotone, "backward_jumps": jumps}
    return rows, meta


class LogTailer:
    """Stateful tailer over online.log handling launch rotation, transient empty writes, and order."""

    def __init__(self, iid=0, path=None):
        self.iid, self.path = iid, path or log_file(iid)
        self.inode, self.size, self.header, self.seen, self.gen = None, -1, None, 0, 0
        self.monotone, self.backward_jumps = True, []
        self.poll(bootstrap=True)

    def poll(self, bootstrap=False):
        parsed = parse_online_log(self.path)
        if parsed is None:
            return []
        rotated = (self.header is not None and parsed["header"] != self.header) or (
            self.inode is not None and parsed["inode"] != self.inode and len(parsed["rows"]) < self.seen)
        if rotated:
            self.gen, self.seen = self.gen + 1, 0
        self.inode, self.size, self.header = parsed["inode"], parsed["size"], parsed["header"]
        self.monotone = self.monotone and parsed["monotone"]
        if parsed["backward_jumps"]:
            self.backward_jumps = list(parsed["backward_jumps"])
        new_rows = [{**r, "gen": self.gen, "header": self.header, "mtime": parsed["mtime"]}
                    for r in parsed["rows"][self.seen:]]
        self.seen = len(parsed["rows"])
        return [] if bootstrap else new_rows


_PID_CACHE = {}
_PINNED = {}
def send_pinned(pid, payload):
    if _PINNED and pid not in [check() for check in _PINNED.values()]: raise RuntimeError('wrong game PID')
    n._send(pid, payload)
def _pid_cached(iid):
    if iid in _PINNED: return _PINNED[iid]()
    key, now = int(iid), time.monotonic()
    hit = _PID_CACHE.get(key)
    if hit and now - hit[0] <= 5.0: return hit[1]
    pid = s.pid_of(iid)
    if pid: _PID_CACHE[key] = (now, pid)
    return pid

def room(iid=0, prev=None, filter_zero=True):
    """Read ROOM_OFF using a pid-scoped /tmp path; filters transient 0 (__Setup) when enabled."""
    pid = _pid_cached(iid)
    if not pid: return prev if filter_zero else None
    try:
        from nidmem import ROOM_OFF, exe_base
        raw = n.memory(pid, exe_base(pid) + ROOM_OFF, 4, f"/tmp/nid_fsm_room_{pid}.bin")
        rm = struct.unpack("<i", raw)[0] if (raw and len(raw) == 4) else None
    except Exception:
        return prev if filter_zero else None
    return prev if (rm is None or (filter_zero and rm == 0)) else rm


def decode_record(raw, addr=0):
    if not raw or len(raw) < REC: return None
    u = struct.unpack("<128I", raw[:REC])
    x, y = struct.unpack("<ff", raw[0xEC:0xF4])
    rec = {"id": u[0xB4 // 4], "type": u[0xB8 // 4], "spr": u[0xBC // 4], "dw1": u[1], "dw98": u[98], "x": x, "y": y, "facing": struct.unpack("<f", raw[0xD8:0xDC])[0], "addr": addr}
    rec["prev_x"] = rec["prev_y"] = None
    if len(raw) >= 0x100: rec["prev_x"], rec["prev_y"] = struct.unpack_from("<ff", raw, 0xFC)
    return rec


def sane(r):
    if r is None: return False
    x, y, rid = r["x"], r["y"], r["id"]
    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(r["facing"])): return False
    return 0.0 <= x <= X_MAX and 0.0 <= y <= Y_MAX and ID_MIN <= rid <= ID_MAX


def read_record(pid, addr):
    raw = n.memory(pid, addr, REC, f"/tmp/nid_fsm_{pid}_{addr:x}.bin")
    rec = decode_record(raw, addr)
    return rec if sane(rec) else None


def find_body_records(pid, pinned, regions_fn=None, mem_fn=None):
    """Map slot -> type 74 body record addr (id == fighter_id + 1) for live facing."""
    want = {int(v["id"]) + 1: sl for sl, v in pinned.items() if "id" in v}
    if not want: return {}
    import numpy as np
    bodies, read_fn, regs = {}, (mem_fn or n.memory), list((regions_fn or s.regions)(pid))
    def scan(a, b):
        tmp = f"/tmp/nid_fsm_b74_{pid}.bin"
        raw = read_fn(pid, a, b - a, tmp)
        try: os.unlink(tmp)
        except OSError: pass
        if not raw: return
        u = np.frombuffer(raw[:len(raw) // 4 * 4], "<u4")
        if len(u) < REC // 4: return
        idx = np.arange(0, len(u) - REC // 4 + 1, REC // 4)
        ids, typs = u[idx + 0xB4 // 4], u[idx + 0xB8 // 4]
        for j in np.nonzero(typs == 74)[0]:
            rid = int(ids[j])
            if rid in want: bodies[want[rid]] = a + int(idx[j]) * 4
    fast = []
    for v in pinned.values():
        ap = int(v.get("addr", 0) or 0)
        for ra, rb in regs:
            if ra <= ap < rb and (rb - ra) > 0x400000:
                w = (max(ra, (ap - 0x200000) & ~0xFFF), min(rb, (ap + 0x200000 + 0xFFF) & ~0xFFF))
                if w not in fast: fast.append(w)
    for a, b in fast + regs:
        scan(a, b)
        if len(bodies) == len(want): break
    return bodies


class Fighters:
    """Pinned slot->(addr, id, type_word, body_addr) reader batched via memory_many."""

    def __init__(self, pid, pinned=None):
        self.pid = pid
        self.pinned = {sl: dict(v) for sl, v in (pinned or {}).items()}

    def pin(self, slot, addr, expected_id, expected_type, body_addr=None):
        self.pinned[slot] = {"addr": int(addr), "id": int(expected_id), "type": int(expected_type),
                             "body_addr": int(body_addr) if body_addr is not None else None}

    def bind_bodies(self, slots=None, regions_fn=None, mem_fn=None):
        sub = self.pinned if slots is None else {sl: self.pinned[sl] for sl in slots if sl in self.pinned}
        bodies = find_body_records(self.pid, sub, regions_fn=regions_fn, mem_fn=mem_fn)
        for sl, baddr in bodies.items(): self.pinned[sl]["body_addr"] = int(baddr)
        return bodies

    def read(self, mem_many_fn=None):
        if not self.pinned:
            return {}
        slots = sorted(self.pinned)
        reqs, body_idx = [], {}
        for sl in slots:
            p = self.pinned[sl]
            reqs.append((p["addr"], REC, f"/tmp/nid_fsm_{self.pid}_s{sl}.bin"))
            if p.get("body_addr") is not None:
                body_idx[sl] = len(reqs)
                reqs.append((p["body_addr"], REC, f"/tmp/nid_fsm_{self.pid}_b{sl}.bin"))
        blobs = (mem_many_fn or n.memory_many)(self.pid, reqs)
        out, pos = {}, 0
        for sl in slots:
            p, raw = self.pinned[sl], blobs[pos]; braw = blobs[pos + 1] if sl in body_idx else None; pos += 1 + (sl in body_idx)
            rec = decode_record(raw, p["addr"])
            if rec is None:
                out[sl] = {"ok": False, "alive": False, "id_ok": False, "type_ok": False, "rec": None}
                continue
            id_ok, type_ok, sane_ok = rec["id"] == p["id"], rec["type"] == p["type"], sane(rec)
            alive = bool(id_ok and type_ok and sane_ok and rec["dw1"] == LIVE_DW1)
            brec = decode_record(braw, p["body_addr"]) if braw else None
            if brec is not None and brec["type"] == 74 and brec["id"] == rec["id"] + 1 and brec["facing"] in (-1.0, 1.0):
                rec["facing"], rec["body_spr"], rec["facing_ok"] = float(brec["facing"]), int(brec["spr"]), True
                rec["body"] = brec
            else:
                rec["facing"], rec["facing_ok"] = 0.0, False
            out[sl] = {"ok": sane_ok, "alive": alive, "id_ok": id_ok, "type_ok": type_ok,
                       "rec": rec if (sane_ok and type_ok) else None}
        return out


def which_room(iid=0, prev=None):
    return room(iid, prev=prev, filter_zero=True)


def is_live(room_idx, fighters_state, paused=False):
    return (not paused) and room_idx in ARENA_ROOMS and len(fighters_state) == 2 and all(v["alive"] for v in fighters_state.values())


def has_ended(room_seq, end_room_slot):
    """Return winning slot (1 or 2) on `<end_room> -> 20 (rMatchStats)`, else 'unknown'."""
    seq = [r for r in room_seq if r not in (None, 0)]
    for i in range(1, len(seq)):
        if seq[i] == 20 and seq[i - 1] in end_room_slot:
            return end_room_slot[seq[i - 1]]
    return "unknown"


