#!/usr/bin/env python3
"""Does the state-file sampler block our key presses? Ask it in the DRIVABLE state, not the parked one.

Row 31 (2026-12-02T15:24:51Z, `r2_attempt3c_20261202T152112Z`) is measured and inert: 10,752 samples at
59.7 Hz with the game's tick advancing every sample, while the tracked record and the drawn sprite did not
move once in 180 s — and a `d` press minutes later moved the same record 157 px. A first attempt to answer
this ran on a parked round (all three records at y = 160, keys inert) and could not tell the two apart, so
this one enters a fresh round first and asserts the record answers `d` BEFORE it starts the sampler:

  entry (relaunch -> settle_ready -> enter_match_v2) -> find the record our key moves -> assert it moves
  -> hold `d` 3 s WITH the sampler running -> hold `d` 3 s WITHOUT it -> print both.

Verdict line: SAMPLER_BLOCKS_KEYS when the with-sampler move is < 5 px and the without-sampler move is
>= 20 px, NOT_THE_SAMPLER when both are >= 20 px, PARKED when the assert fails (and then the test says
nothing about the sampler). No memory is written; keys go through the spy's own channel.

  ~/nf-p/venv/bin/python3 tools/sampler_key_probe.py
"""
from __future__ import annotations

import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                        # noqa: E402
import nidmem_room as mr                    # noqa: E402
import nidstate as s                        # noqa: E402
from tools import entry_health as eh        # noqa: E402
from tools import p1_impact_probe as p1i    # noqa: E402
from tools import produced_win_probe as pw  # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.enter_live import census         # noqa: E402


def main() -> int:
    eh.relaunch(0)
    eh.settle_ready(0)
    print("enter_match_v2:", s.enter_match_v2(0, verbose=True), "room", rsp.room_index(0),
          flush=True)
    pid = s.pid_of(0)
    if not pid:
        print("no game pid")
        return 3

    def xy(addr):
        f = p1i.fields(pid, addr)
        return None if not f else (round(f["x"], 1), round(f["y"], 1))

    def hold(addr, key, secs):
        a = xy(addr)
        n.spy_keydown(pid, key)
        time.sleep(secs)
        n.spy_keyup(pid, key)
        time.sleep(0.5)
        b = xy(addr)
        return a, b, (None if not (a and b) else round(b[0] - a[0], 1))

    actor = None
    for c in census(pid):
        for key in ("d", "a"):
            a, b, dx = hold(c["addr"], key, 1.2)
            print(f"  find: {c['addr']:#x} type={c['type']} {key} {a} -> {b} dx={dx}", flush=True)
            if dx is not None and abs(dx) >= 5.0:
                actor = c["addr"]
                break
        if actor:
            break
    if actor is None:
        print("VERDICT PARKED: no record answered a walk key, so this run says nothing about the "
              "sampler")
        return 9
    print(f"ACTOR {actor:#x} answers walk keys (drivable state confirmed)", flush=True)
    tick_addr = s.find_tick(pid) or 0
    smp = pw.TrackRoom(pid, actor, 0, mr.exe_base(pid) + mr.ROOM_OFF, tick_addr)
    smp.start()
    time.sleep(0.6)
    with_s = hold(actor, "d", 3.0)
    print(f"WITH sampler    : {with_s[0]} -> {with_s[1]} dx={with_s[2]} "
          f"({len(getattr(smp, 'samples', []))} samples, mode={getattr(smp, 'mode', None)})",
          flush=True)
    smp.stop()
    time.sleep(0.6)
    without_s = hold(actor, "d", 3.0)
    print(f"WITHOUT sampler : {without_s[0]} -> {without_s[1]} dx={without_s[2]}", flush=True)
    w, wo = with_s[2] or 0.0, without_s[2] or 0.0
    if abs(w) < 5.0 and abs(wo) >= 20.0:
        print("VERDICT SAMPLER_BLOCKS_KEYS: the key moves the record only with the sampler stopped")
        return 0
    if abs(w) >= 20.0 and abs(wo) >= 20.0:
        print("VERDICT NOT_THE_SAMPLER: the key moves the record with the sampler running too")
        return 0
    print(f"VERDICT INCONCLUSIVE: with={w} without={wo}")
    return 9


if __name__ == "__main__":
    raise SystemExit(main())
