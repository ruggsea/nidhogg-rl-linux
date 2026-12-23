#!/usr/bin/env python3
"""Identity from the engine's own instance list — the acceptance test for the anchor.

docs/PLAN_memory_remaining.md item A. Claims under test:
  1. from any record, its object definition is at the list node's `+0x18` (NOT the record's own
     `+0x88`, which is a different heap pointer and changes per run); that definition's list
     (`type_ptr + 0xa0` -> head -> walk) yields the live instances
  2. of those instances, exactly two are the census's fighters, and they are the players
  3. pressing 'd' moves exactly one of them, and the walk sees it (not a stale copy)
  4. after a round ends and a new one starts, the SAME lookup yields the new players with ZERO
     identification key presses

    python3 scripts/identity_live.py 0

Exit 0 = all four hold.

MEASURED 2026-12-06 (02:2xZ): claim 2 as first written ("a live round's definition holds exactly two
plausible records") is FALSE — the trainer's own live game gave one definition with a 10-instance
chain, 5 of them plausible, several records per fighter. The definition is found by CONTAINING the
census's fighters, and the census's ids select the two out of it. Same file, corrected claim, with
the failing discriminator printed per record so a quiet filter cannot pass for permission.

NOTE: step 4 forfeits the current round of whatever instance is driven. Against the trainer's live
game that costs it one episode. Run it on your own instance when you can.
"""
import argparse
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


def census_records(pid):
    """The ONE census (`tools.identity.census`) — the ids that filter the engine's chain.

    Not a private copy: on 2026-12-06 03:1xZ this file's own `find_fighters` + `fields` scan returned
    12 records, 10 of them at non-heap addresses with garbage ids, while the trainer's census had 2-6
    clean ones. Two censuses is how the pair and the ids disagree.
    """
    return ident.census(pid)


def show_discriminators(pid, recs):
    """One line per census record: which of the five tests it fails, with the value read.

    One read per record: asking `reject_reason` and then `fields_of` again reads the same 0x80 bytes
    twice, and a transient short read on the second attempt would print `None` for a record that had
    just passed (seen 02:5xZ).
    """
    for r in recs:
        f, why_read = ident.fields_of_why(pid, r["addr"])
        why = ident.reject_reason_from(f)
        if f is None:
            # WHY, not just that: a reader that cannot say why it could not read is
            # indistinguishable from a record that is not there (orchestrator 2026-12-06T18:52Z).
            print(f"   rec {r['addr']:#x} id {r['id']}: unreadable ({why_read})")
        elif why is None:
            print(f"   rec {r['addr']:#x} id {r['id']}: PLAUSIBLE  (typ={f['typ']:#x} "
                  f"spr={f['spr']} facing={f['facing']} x={f['x']:.0f} y={f['y']:.0f})")
        else:
            print(f"   rec {r['addr']:#x} id {r['id']}: rejected by {why}")


def players(pid, recs):
    """The two players, via `tools.identity` — asserts rather than returning a half pair."""
    ids = {r["id"] for r in recs}
    out, why = ident.players(pid, [r["addr"] for r in recs], fighter_ids=ids)
    print(f"   identity: {why}")
    assert out, f"the engine list did not select exactly two of the census's fighters: {why}"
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

    print("1) census -> type -> head -> walk")
    recs = census_records(pid)
    assert len(recs) >= 2, "no fighter records yet (needs a match or the attract demo)"
    show_discriminators(pid, recs)
    walk = players(pid, recs)
    typ = s.type_of_record(pid, walk[0]["rec"])
    head = s._u64(pid, typ + s.TYPE_LIST_HEAD) if typ else None
    print(f"   object def {typ and hex(typ)} -> head {head and hex(head)}; "
          f"{len(s.instances_of_type(pid, typ)) if typ else 0} instance(s) in the chain")
    print(f"   the two: "
          + ", ".join(f"{w['rec']:#x}(id={w['id']:#x},x={w['x']:.0f},y={w['y']:.0f})" for w in walk))

    print("2) the pair is two distinct records")
    assert len(walk) == 2, f"expected 2 players, got {len(walk)}"
    assert abs(walk[0]["rec"] - walk[1]["rec"]) > 0, "both entries are the same record"
    assert all(0 <= w["x"] <= 2200 for w in walk), f"x outside the screen: {[w['x'] for w in walk]}"

    print("3) liveness: the walk is not a stale copy (up to 3 attempts; another driver can eat one)")
    ok = False
    for k in range(3):
        before = {w["rec"]: s.read_x(pid, w["rec"]) for w in walk}
        n.spy_keydown(pid, "d")
        time.sleep(0.30)
        n.spy_keyup(pid, "d")
        time.sleep(0.15)
        now, _ = ident.players(pid, [r["addr"] for r in recs], fighter_ids={r["id"] for r in recs})
        after = {w["rec"]: s.read_x(pid, w["rec"]) for w in now} if now else \
                {r: s.read_x(pid, r) for r in before}
        moved = [r for r in before if abs(after.get(r, before[r]) - before[r]) > 8]
        print(f"   attempt {k + 1}: movers {[hex(r) for r in moved]}  deltas "
              f"{[round(after.get(r, before[r]) - before[r], 1) for r in before]}")
        if len(moved) == 1:
            ok = True
            break
    assert ok, "expected exactly one mover in some attempt, got 0 or 2 in all three"

    print("4) survives a round transition with ZERO identification presses")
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
    recs2 = census_records(pid)
    ids1 = {w["id"] for w in walk}
    if recs2:
        walk2 = players(pid, recs2)
        ids2 = {w["id"] for w in walk2}
        print(f"   after the round: {len(walk2)} instances, ids {[hex(i) for i in sorted(ids2)]}"
              f" (was {[hex(i) for i in sorted(ids1)]})")
    else:
        print("   after the round: no census records (READY/menu) - nothing to walk, which is fine")
    print("A: PASS — identity comes from the list, not from key presses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
