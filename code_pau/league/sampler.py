"""league/sampler.py - one thread that watches the game: room index, online.log, fighter records.

Everything it saw is kept with the wall-clock time it was seen, so two signals can be compared:
  events  [{"t", "kind": "room"|"log"|"size", ...}]   room index changes, new online.log lines
  rows    [{"t", "room", "raw": {addr: bytes}}]         only while `record` is True (raw 0x200 reads)
  latest  {addr: record dict or None}                   for the control loop of the caller

One thread owns every spy read, because the spy's command channel is a single file; callers read
`latest` and never call n.memory themselves while it runs.
"""
from __future__ import annotations

import os
import struct
import threading
import time

from league import fsm

n = fsm.n


class Sampler(threading.Thread):
    def __init__(self, iid=0, hz=50.0):
        super().__init__(daemon=True)
        self.iid, self.dt = iid, 1.0 / hz
        self.pid = fsm.s.pid_of(iid)
        self.addrs = []
        self.record = False
        self.events, self.rows, self.latest = [], [], {}
        self._halt = threading.Event()
        self._seen_lines = 0
        self._room = None
        self.log = fsm.log_file(iid)
        self.cycle_ms = []
        self.room_none = 0

    def stop(self):
        self._halt.set()
        self.join(5)

    def _log_poll(self, t):
        try:
            rows, mtime = fsm.online_log(self.iid, self.log)
        except OSError:
            return
        if len(rows) < self._seen_lines:          # rotated: a new launch
            self.events.append({"t": t, "kind": "rotate", "was": self._seen_lines})
            self._seen_lines = 0
        for r in rows[self._seen_lines:]:
            self.events.append({"t": t, "kind": "log", "clock": r["t"], "room_name": r["room"],
                                "mtime": mtime})
        self._seen_lines = len(rows)

    def run(self):
        try:
            self._seen_lines = len(fsm.online_log(self.iid, self.log)[0])
        except OSError:
            self._seen_lines = 0
        last_size = -1
        while not self._halt.is_set():
            t0 = time.time()
            idx = fsm.room(self.iid)
            if idx is None:
                self.room_none += 1
            elif idx != self._room:
                self.events.append({"t": t0, "kind": "room", "from": self._room, "to": idx})
                self._room = idx
            try:
                size = os.path.getsize(self.log)
            except OSError:
                size = -1
            if size != last_size:
                last_size = size
                self._log_poll(t0)
            latest, raws = {}, {}
            for a in list(self.addrs):
                raw = n.memory(self.pid, a, fsm.REC, "/tmp/s1_sm_%x.bin" % (a & 0xFFFF))
                if raw and len(raw) >= fsm.REC:
                    raws[a] = raw
                    u = struct.unpack("<128I", raw)
                    x, y = struct.unpack("<ff", raw[0xEC:0xF4])
                    latest[a] = {"id": u[0xB4 // 4], "type": u[0xB8 // 4], "x": x, "y": y, "addr": a}
                else:
                    latest[a] = None
            self.latest = latest
            if self.record:
                self.rows.append({"t": t0, "room": idx, "raw": raws})
            dt = time.time() - t0
            self.cycle_ms.append(dt * 1000)
            if dt < self.dt:
                time.sleep(self.dt - dt)
