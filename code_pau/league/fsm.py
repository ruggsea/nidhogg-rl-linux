"""league/fsm.py - what is the game doing right now, from the game's own records.

Three read-only sources, each with a timestamp so they can be compared:

  online_log(iid)     the game's own online.log, parsed: [{"t": seconds since midnight, "room": name,
                      "line": raw}], plus the file's mtime. One line per room entered.
  room(iid)           the room index from memory (the number the game's engine is in).
  Fighters(pid)       the fighter records. A census (1.3 s) finds candidate addresses ONCE; after that
                      each record is one 0x200 read at its address (~2 ms), and the id at +0xB4 says
                      whether it is still the same instance.

Nothing here presses a key. Keys are in league/slots.py (later); S-1 uses the small driver in
league/s1_signals.py.
"""
from __future__ import annotations

import os
import re
import struct
import sys
import time

CODE = os.environ.get("CODE_PAU", os.path.expanduser("~/nf-p/code_pau"))
if CODE not in sys.path:
    sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n          # noqa: E402
import nidstate as s          # noqa: E402

REC = 0x200
LOG_REL = "pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log"
LINE = re.compile(r"^(\d+):(\d+):(\d+) H\d \[room\] (\w+) ")
FLOOR = (150.0, 230.0)        # fighting height band (ground y = 192); statues sit at 96/128
ROOM_NAME = {26: "rCastleLeftEnd", 27: "rCastleLeftB", 28: "rCastleLeftA", 29: "rCastleCenter",
             30: "rCastleRightA", 31: "rCastleRightB", 32: "rCastleRightEnd", 20: "rMatchStats",
             17: "rLevelSelect"}


def log_file(iid=0):
    return os.path.join(os.environ["NIDFARM"], "inst", str(iid), LOG_REL)


def online_log(iid=0, path=None):
    """(rows, mtime). A row is {t: seconds since midnight (game clock), room, line}."""
    p = path or log_file(iid)
    rows = []
    with open(p, "rb") as fh:
        text = fh.read().decode("latin-1")
    for ln in text.splitlines():
        m = LINE.match(ln)
        if m:
            h, mi, se, room = int(m[1]), int(m[2]), int(m[3]), m[4]
            rows.append({"t": h * 3600 + mi * 60 + se, "room": room, "line": ln.strip()})
    return rows, os.path.getmtime(p)


def clock_now():
    """The game clock is the machine's local time (same timezone as time.localtime): seconds since midnight."""
    lt = time.localtime()
    return lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec + (time.time() % 1)


def room(iid=0):
    return s.room_index(iid)


def read_record(pid, addr):
    """One 0x200 read -> {id, type, x, y, facing, spr, addr} or None (unreadable). No sanity filter."""
    raw = n.memory(pid, addr, REC, "/tmp/s1_%x.bin" % (addr & 0xFFFF))
    if not raw or len(raw) < REC:
        return None
    u = struct.unpack("<128I", raw)
    x, y = struct.unpack("<ff", raw[0xEC:0xF4])
    face = struct.unpack("<f", raw[0xD8:0xDC])[0]
    return {"id": u[0xB4 // 4], "type": u[0xB8 // 4], "spr": u[0xBC // 4],
            "x": x, "y": y, "facing": face, "addr": addr}


def sane(r):
    return (r is not None and 0.0 <= r["x"] <= 1943.0 and 0.0 <= r["y"] <= 260.0
            and 90000 <= r["id"] <= 400000)


class Fighters:
    """Candidate fighter records, read at fixed addresses. `refresh()` re-walks the census."""

    def __init__(self, pid):
        self.pid = pid
        self.addrs = []
        self.refresh()

    def refresh(self):
        from tools import identity as ident
        recs = ident.census(self.pid)
        self.addrs = [r["addr"] for r in recs if FLOOR[0] <= r["y"] <= FLOOR[1]]
        return recs

    def read(self):
        """{addr: record or None} for every watched address."""
        return {a: read_record(self.pid, a) for a in self.addrs}
