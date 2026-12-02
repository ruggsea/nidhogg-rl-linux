#!/usr/bin/env python3
"""Bounded entry to a VERIFIED LIVE round, then stop. Exits 0 only when the gate passes.

Why this exists: entering a match is not the same as being in one. `room_sequence_proof.enter_bound`
reaches room 29 and Pau's `enter_match_v2` returns True because `find_players_by_input` sees one
record answer our key — a one-sided test. Row 29 (`r2_attempt3b`) was exactly that state: our fighter
drivable, room 29, and no drivable opponent at all, so a 180 s window measured the room of a round
nobody was in. This loops the proven entry route a bounded number of times and applies Pau's causal
pair test — `nidstate.find_fighters_verified` (origin/main nidstate.py:995): P1 answers `d` while P2
stays bit-identical, then P2 answers `Right` while P1 stays — plus a room check, before it calls the
round live. It changes nothing about the entry itself: relaunch, `entry_health.settle_ready`,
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
import nidstate as ns                        # noqa: E402
from tools import entry_health as eh         # noqa: E402
from tools import p1_impact_probe as p1i     # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

ARENA_ROOMS = (26, 27, 28, 29, 30, 31, 32)


def census(pid: int, types=(155, 244)):
    """Every plausible fighter record, no floor-band filter (the band hides the y=160 record)."""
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
        state = ns.match_state(0)
        pair = ns.find_fighters_verified(0) if state == "live" else None
        print(f"BLOCK {k} match_state={state} pair="
              f"{None if not pair else {k2: (hex(v) if isinstance(v, int) else v) for k2, v in pair.items()}}",
              flush=True)
        for c in census(pid):
            print(f"BLOCK {k} record {c['addr']:#x} type={c['type']} id={c['id']} "
                  f"x={round(c['x'], 1)} y={round(c['y'], 1)}", flush=True)
        ok = bool(pair) and (room in ARENA_ROOMS or not a.arena_only)
        print(f"BLOCK {k} live={ok} trace={json.dumps(trace)}", flush=True)
        if ok:
            print(f"VERDICT LIVE room={room} p1={pair['P1']:#x} p2={pair['P2']:#x} "
                  f"type={pair['type']} trace={json.dumps(pair['trace'])}", flush=True)
            return 0
    print("VERDICT NOT LIVE after the bounded tries: no round with a record answering each "
          "player's own key", flush=True)
    return 9


if __name__ == "__main__":
    raise SystemExit(main())
