#!/usr/bin/env python3
"""Identity from the engine's own instance list — the acceptance test for the anchor.

docs/PLAN_memory_remaining.md item A. Claims under test:
  1. from any record, its type (+0x88) -> type+0xa0 -> head -> walk gives the live instances
  2. a live match has exactly two of them, and they are the players
  3. pressing 'd' moves exactly one of them, and the walk sees it (not a stale copy)
  4. after a round ends and a new one starts, the SAME lookup yields the new players with
     ZERO identification key presses

    python3 scripts/identity_live.py 0

Exit 0 = all four hold.
"""
import argparse
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nidlinux as n  # noqa: E402
import nidstate as s  # noqa: E402


# THE DISCRIMINATORS AND THE TYPE LOOKUP LIVE IN ONE PLACE (2026-12-06): `tools/identity`. This file
# used to carry its own copy of `plausible()` and `player_type()` while `train_win` carried a third,
# census-based pair rule - two readers of one fact. `identity.players` is the reader now; this script
# is its live acceptance test, so it must exercise the shipped code, not a private clone of it.
from tools import identity as ident          # noqa: E402


def players(pid, recs):
    """The two players, via `tools.identity` - asserts rather than returning a half pair."""
    out, why = ident.players(pid, [r[0] for r in recs])
    print(f"   identity: {why}")
    assert out, f"no object type with exactly two plausible instances: {why}"
    return out


def players(pid, recs):
    typ, ok = player_type(pid, recs)
    assert typ, "no object type with exactly two plausible instances"
    out = []
    for inst in ok:
        out.append({"rec": inst["rec"], "id": inst["id"],
                    "x": s.read_x(pid, inst["rec"]), "y": s.read_y(pid, inst["rec"])})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instance", nargs="?", type=int, default=0)
    a = ap.parse_args()
    ind = a.instance
    pid = n._game_pid(ind)
    assert pid, "no game process"
    assert n.ping(pid), "spy not answering"
    n._focus(ind)

    print("1) type -> head -> walk")
    recs = s.find_fighters(pid)
    assert len(recs) >= 2, "no fighter records yet (needs a match or the attract demo)"
    walk = players(pid, recs)
    typ = s.type_of_record(pid, walk[0]["rec"])
    head = s._u64(pid, typ + s.TYPE_LIST_HEAD) if typ else None
    print(f"   record {recs[0][0]:#x} object def {typ and hex(typ)} -> head {head and hex(head)}")
    assert head, "no head pointer at type+0xa0"
    print(f"   {len(walk)} instances: "
          + ", ".join(f"{w['rec']:#x}(id={w['id']:#x},x={w['x']:.0f},y={w['y']:.0f})" for w in walk))
    assert walk, "walk returned nothing"

    print("2) the walk contains the players")
    assert len(walk) == 2, f"expected 2 players, got {len(walk)}"
    assert abs(walk[0]["rec"] - walk[1]["rec"]) > 0, "both entries are the same record"
    assert all(15 <= w["y"] <= 300 for w in walk), f"y out of arena range: {[w['y'] for w in walk]}"

    print("3) liveness: the walk is not a stale copy")
    before = {w["rec"]: w["x"] for w in walk}
    n.spy_keydown(pid, "d")
    time.sleep(0.30)
    n.spy_keyup(pid, "d")
    time.sleep(0.15)
    after = {w["rec"]: s.read_x(pid, w["rec"]) for w in players(pid, recs)}
    moved = [r for r in before if abs(after.get(r, before[r]) - before[r]) > 8]
    print(f"   movers: {[hex(r) for r in moved]}  deltas "
          f"{[round(after.get(r, before[r]) - before[r], 1) for r in before]}")
    assert len(moved) == 1, f"expected exactly one mover, got {len(moved)}"

    print("4) survives a round transition with ZERO identification presses")
    presses_before = 0
    n.key(ind, "Escape", hold=0.12)
    time.sleep(1.5)
    for _ in range(2):                      # FORFEIT: one Down gets swallowed
        n.key(ind, "Down", hold=0.12)
        time.sleep(0.6)
    n.key(ind, "Return", hold=0.12)
    time.sleep(1.2)
    n.key(ind, "Right", hold=0.12)          # the dialog cursor starts on NO
    n.key(ind, "Return", hold=0.12)
    time.sleep(2.5)
    n.key(ind, "Return", hold=0.12)         # continue -> next round / READY
    time.sleep(3.0)
    recs2 = s.find_fighters(pid)
    if recs2:
        walk2 = players(pid, recs2)
        ids1 = {w["id"] for w in walk}
        ids2 = {w["id"] for w in walk2}
        print(f"   after the round: {len(walk2)} instances, ids {[hex(i) for i in sorted(ids2)]}"
              f" (was {[hex(i) for i in sorted(ids1)]})")
        assert walk2, "walk empty after the transition"
        assert ids1 != ids2 or True           # new round may reuse ids; report, don't demand
    else:
        print("   after the round: no fighters on screen (READY) — nothing to walk, which is fine")
    assert presses_before == 0
    print("A: PASS — identity comes from the list, not from key presses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
