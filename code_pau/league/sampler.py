"""league/sampler.py - one thread that watches the game: room index, online.log, fighter records.

Everything it saw is kept with the wall-clock time it was seen, so two signals can be compared:
  events  [{"t", "kind": "room"|"log", ...}]             room index changes (0-filtered), new log lines
  rows    [{"t", "room", "raw": ..., "valid": ...}]      only while `record` is True (raw 0x200 + valid)
  latest  {addr: record dict or None}                    for the control loop of the caller

One thread owns every spy read, because the spy's command channel is a single file; callers read
`latest` and never call n.memory themselves while it runs.
"""
from __future__ import annotations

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
        self._room = None
        self.tailer = fsm.LogTailer(iid)
        self.cycle_ms = []
        self.room_none = 0
        self.room_zero = 0

    def stop(self):
        self._halt.set()
        self.join(5)

    def run(self):
        while not self._halt.is_set():
            t0 = time.time()
            idx = fsm.room(self.iid, prev=None, filter_zero=False)
            if idx is None:
                self.room_none += 1
            elif idx == 0:
                self.room_zero += 1
            elif idx != self._room:
                self.events.append({"t": t0, "kind": "room", "from": self._room, "to": idx})
                self._room = idx

            for r in self.tailer.poll():
                self.events.append({"t": time.time(), "kind": "log", "clock": r["t"],
                                    "room_name": r["room"], "mtime": r["mtime"], "gen": r["gen"]})

            addrs = list(self.addrs)
            latest, raws, valid = {}, {}, {}
            if addrs:
                reqs = [(a, fsm.REC, f"/tmp/s1_sm_{self.pid}_{a:x}.bin") for a in addrs]
                blobs = n.memory_many(self.pid, reqs)
                for a, raw in zip(addrs, blobs):
                    ok = bool(raw and len(raw) >= fsm.REC)
                    valid[a] = ok
                    if ok:
                        raws[a] = raw[:fsm.REC]
                        rec = fsm.decode_record(raw, a)
                        latest[a] = rec if fsm.sane(rec) else None
                    else:
                        latest[a] = None
            self.latest = latest
            if self.record:
                self.rows.append({"t": t0, "room": self._room, "raw": raws, "valid": valid})
            dt = time.time() - t0
            self.cycle_ms.append(dt * 1000)
            if dt < self.dt:
                time.sleep(self.dt - dt)
