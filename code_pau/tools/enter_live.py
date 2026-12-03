#!/usr/bin/env python3
"""Bounded entry to a VERIFIED LIVE round, then stop. Exits 0 only when the gate passes.

Why this exists: entering a match is not the same as being in one. `room_sequence_proof.enter_bound`
reaches room 29 and Pau's `enter_match_v2` returns True because `find_players_by_input` sees one
record answer our key — a one-sided test. Row 29 (`r2_attempt3b`) was exactly that state: our fighter
drivable, room 29, and no drivable opponent at all, so a 180 s window measured the room of a round
nobody was in. This loops the proven entry route a bounded number of times and applies the pair test
that works on a live round — `produced_win_probe.round_live`: `rig_gate.plausible`'s type-word census
in the floor band, then OUR key must move one record and a P2 arrow must move a record of the opposite
type word. `nidstate.find_fighters_verified` (origin/main nidstate.py:995) was the first candidate and
is not usable here: it groups by the object-type pointer at +0x88 and Pau's own comment records that in
a live match P2's records sit in a different type group than P1's, so it returns None on the live
rounds this has to enter. It changes nothing about the entry itself: relaunch, `entry_health.settle_ready`,
`nidstate.enter_match_v2`.

Prints one BLOCK per try (room, match_state, the pair's record addresses and trace, the record
census) and a final VERDICT line. No memory is written; keys go through the spy's own channel.

  ~/nf-p/venv/bin/python3 tools/enter_live.py [--tries 3] [--arena-only]
"""
from __future__ import annotations

import argparse
import json
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                         # noqa: E402  (spy_alive/census go through it)
import nidstate as ns                        # noqa: E402
from tools import entry_health as eh         # noqa: E402
from tools import p1_impact_probe as p1i     # noqa: E402
from tools import produced_win_probe as pw   # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

ARENA_ROOMS = (26, 27, 28, 29, 30, 31, 32)


def spy_alive(pid: int, log=None, tries=3, wait=0.4):
    """True when the in-game spy answers. Cheap, and it gates the census.

    Measured 2026-12-03T15:54Z with `tools/match_present_probe.py` on game pid 1691179 (alive 15 min,
    wine cmdline Z:/home/ruggsea/nf-p/game/Nidhogg.exe): `n.ping(pid)` -> None while a direct memory read
    returned the room counter, and every census read then BLOCKED, four out of four, killed at a 20 s
    deadline each. The census needs the spy (it reads and scans through `spy/nidspy.so`); without it the
    call waits out its timeouts and says nothing. So: ask first, and report the reason instead of blocking.
    """
    # RETRIES, BECAUSE "BUSY" IS NOT "DEAD" (measured 2026-12-03T19:5xZ on live game pid 2548571: a
    # single ping returned None and this function then made census report 0 records in 0.00 s, while the
    # very next ping in the same state answered `pong 2548571`; the spy serves one command at a time and
    # the running trainer keeps it busy). A false "dead spy" silently produced "no fighters", which is a
    # worse failure than the block it replaced.
    import time as _t
    ok = False
    for _k in range(tries):
        try:
            ok = bool(n.ping(pid))
        except NameError:
            raise                    # a programming error, not a dead spy: this is how the gate was
                                     # permanently false from 2026-12-03T17:0xZ (enter_live never imported
                                     # nidlinux as n, so every ping raised NameError and was swallowed)
        except Exception:
            ok = False
        if ok:
            break
        _t.sleep(wait)
    if not ok and log is not None:
        log(f"  spy not answering on pid {pid}: the census needs the in-game spy "
            f"(spy/nidspy.so); every scan through it will block, so this read is skipped")
    return ok


def census(pid: int, types=(155, 244)):
    """Every plausible fighter record, no floor-band filter (the band hides the y=160 record)."""
    if not spy_alive(pid):
        return []
    from tools import death_detector as dd
    out = []
    for t in types:
        for addr, rid, _spr in dd.find_player_candidates(pid, types=[t]).get(t, []):
            f = p1i.fields(pid, addr)
            if f and 90000 <= rid <= 200000 and 0.0 <= f["x"] <= 1943.0:
                out.append({**f, "type_word": t})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--arena-only", action="store_true",
                    help="require the room to be a known arena room as well")
    a = ap.parse_args()
    for k in range(a.tries):
        print(f"\n--- try {k + 1}/{a.tries} {time.strftime('%H:%M:%SZ', time.gmtime())} ---",
              flush=True)
        pid, how, trace = rsp.enter_bound(0, relaunch=True, verbose=True)
        room = rsp.room_index(0)
        print(f"BLOCK {k} pid={pid} how={how} room={room}", flush=True)
        if not pid:
            continue
        state = "live" if ns.in_match(0) else "not in_match"
        gate = pw.round_live(0, verbose=True)
        pair = None
        print(f"BLOCK {k} match_state={state} pair={pair}", flush=True)
        for c in census(pid):
            print(f"BLOCK {k} record {c['addr']:#x} type={c['type']} id={c['id']} "
                  f"x={round(c['x'], 1)} y={round(c['y'], 1)}", flush=True)
        ok = bool(gate["live"]) and (room in ARENA_ROOMS or not a.arena_only)
        print(f"BLOCK {k} live={ok} trace={json.dumps(trace)}", flush=True)
        if ok:
            print(f"VERDICT LIVE room={room} p1={gate['p1']:#x} p2={gate['p2']:#x} "
                  f"type={gate['type']} gate_trace={json.dumps(gate['trace'])}", flush=True)
            return 0
    print("VERDICT NOT LIVE after the bounded tries: no round with a record answering each "
          "player's own key", flush=True)
    return 9


if __name__ == "__main__":
    raise SystemExit(main())
