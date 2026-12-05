#!/usr/bin/env python3
"""What the census scanner actually sees, printed in the order the entry depends on it.

WHY (supervisor 2026-12-05T17:28Z): every cycle since the identity restore writes a run dir with only
`meta.json`, and the mechanism named in the log is `census look: 0 records []` - the scanner that feeds
`entry_health` sees no fighter record at all, so the entry never sees READY, `enter_match_v2` returns
False, the relaunch cap is hit and the run ends with no rows. The working runs of this morning printed
`census look: 1 records [(102639, 244, 1027, 192)]`. This probe asks, on the game that is running now,
each question in that chain and prints the measurement rather than a verdict:

  pid, whether spy/nidspy.so is mapped into it and what its own environment says, the spy's answer to a
  ping, how many heaps are scannable, the raw candidate count per type word with the first ids and
  coordinates, the frame the spy serves, and the entry's own discriminators (fighters / wall / menu /
  room).

Nothing is written and no key is pressed unless `--launch` is given, which launches instance 0 through
`train_state.InstanceManager` (the same path the trainer uses) and waits for the game pid.

  ~/nf-p/venv/bin/python3 code_pau/tools/entry_census_probe.py [--launch] [--pid P]
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p")
sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")

import nidlinux as n  # noqa: E402
import nidstate as s  # noqa: E402
from tools import death_detector as dd  # noqa: E402
from tools import enter_live as el  # noqa: E402
from tools import p1_impact_probe as p1i  # noqa: E402


def line(key, value):
    print(f"  {key:26s} {value}", flush=True)


def ask(label, fn):
    t0 = time.time()
    try:
        v = fn()
    except Exception as exc:                                     # a refusal is a measurement too
        v = f"{type(exc).__name__}: {exc}"
    print(f"  {label:26s} {v}   [{time.time() - t0:.1f}s]", flush=True)
    return v


def probe(pid):
    line("pid", pid)
    try:
        maps = open(f"/proc/{pid}/maps").read()
        line("nidspy in /proc/maps", maps.count("nidspy"))
        exe = os.readlink(f"/proc/{pid}/exe")
        line("exe", exe)
    except OSError as exc:
        line("proc", f"{type(exc).__name__}: {exc}")
    try:
        env = open(f"/proc/{pid}/environ", "rb").read().decode("utf8", "replace").split("\0")
        line("LD_PRELOAD", next((e for e in env if e.startswith("LD_PRELOAD")), "NOT SET"))
        line("DISPLAY / WINEPREFIX",
             [e for e in env if e.startswith(("DISPLAY=", "WINEPREFIX="))])
    except OSError as exc:
        line("environ", f"{type(exc).__name__}: {exc}")

    ask("n.ping(pid)", lambda: n.ping(pid))
    ask("spy_alive(pid)", lambda: el.spy_alive(pid))
    ask("regions(pid)", lambda: len(s.regions(pid)))
    ask("_cached_heaps(pid)", lambda: len(s._cached_heaps(pid) or []))
    ask("frame(0).shape", lambda: None if n.frame(0, "probe") is None else n.frame(0, "probe").shape)

    c = ask("candidates {155,244}", lambda: {k: len(v) for k, v in
                                             dd.find_player_candidates(pid, types=(155, 244)).items()})
    if isinstance(c, dict) and any(c.values()):
        raw = dd.find_player_candidates(pid, types=(155, 244))
        for t, lst in raw.items():
            for addr, rid, _spr in lst[:3]:
                f = p1i.fields(pid, addr) or {}
                line(f"  cand type {t}", f"addr={addr:#x} id={rid} "
                                         f"x={f.get('x')} y={f.get('y')}")
    line("census(pid) len", len(el.census(pid)) if isinstance(c, dict) else "skipped")

    ask("_fighters_visible(0)", lambda: s._fighters_visible(0, "pv"))
    ask("_wall_x(0)", lambda: s._wall_x(0, "pw"))
    ask("menu_geometry(0)", lambda: s.menu_geometry(0, "pm"))
    ask("room_index(0)", lambda: s.room_index(0))
    ask("in_match(0)", lambda: s.in_match(0, "pi"))
    ask("live_match(0)", lambda: s.live_match(0, "pl"))


def main(argv):
    if "--launch" in argv:
        import train_state as TS
        m = TS.InstanceManager(iid=0)
        print("launching instance 0 through train_state.InstanceManager ...", flush=True)
        m.launch()
        t0 = time.time()
        while time.time() - t0 < 180:
            p = s.pid_of(0) or n._game_pid(0)
            if p:
                print(f"game pid {p} after {time.time() - t0:.0f}s", flush=True)
                break
            time.sleep(3)
        else:
            print("no game pid within 180 s", flush=True)
            return 3
    pid = None
    if "--pid" in argv:
        pid = int(argv[argv.index("--pid") + 1])
    pid = pid or s.pid_of(0) or n._game_pid(0)
    if not pid:
        print("no game pid: nothing to probe (launch one with --launch)", flush=True)
        return 3
    probe(pid)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
