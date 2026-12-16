#!/usr/bin/env python3
"""The player pair from the ENGINE'S OWN instance list, in one place.

The claim (docs/PLAN_memory_remaining.md item A, measured 2026-12-05): from any record, its object
definition is at the list node's `+0x18` (NOT the record's own `+0x88`, which is a different heap
pointer and changes per run), and that definition's list (`type_ptr + 0xa0` -> head -> walk) yields
the live instances. A live match has exactly two instances that pass the five discriminators below,
and they are the two players. `scripts/identity_live.py` is the live acceptance test for it.

ONE READER. `identity_live.py` used to carry its own copy of `plausible()`/`player_type()`, and
`train_win._pick_pair` carried a third, purely census-based pair decision (type word + fighting height
+ nearest). Two readers of one fact is how this project produced the same disagreement twice on
2026-12-05 (a census pair whose two records shared one type word; a row bound to a roster sprite at
y=160). Everything that needs the player pair reads it here.

Cost: `nidstate.type_of_record` scans read-write memory once (~1.2 s, measured in its own docstring),
so the resolved definition is cached per game pid and only re-resolved when the walk stops yielding
exactly two plausible instances (a new process, or a list that changed under us).
"""
from __future__ import annotations

import os
import struct
import time

import nidlinux as n
import nidstate as s
from league import fsm as _fsm

#: game pid -> object definition whose instance list holds the two players (verified by pressing).
TYPE_CACHE: dict = {}
#: game pid -> record of the fighter that moved when we pressed `d` (our side, measured).
PRESS_CACHE: dict = {}


#: name -> (field, test). Kept as data so a refusal can say WHICH ONE dropped a record: a
#: discriminator that is quietly wrong looks exactly like "no fighters on screen".
#:
#: The type word is at 0xB8, not 0x88 (measured 2026-12-06T13:5xZ, five census records on a live
#: round, three identical reads each): 0xB8 holds the small type word the rest of the project uses
#: (155/244, and 199 for a non-player object per the critic's hex dump), while 0x88 held 0 on three
#: of the five - so the old `typ > 0x10000` test read a field that is not the type and dropped three
#: real fighters (ids 102833 type 155, 103158 type 244, 102698 type 244). 0xBC is the sprite index
#: (critic's dump: 226/518/572/633), which this module had been calling `anim`.
DISCRIMINATORS = (
    ("0<typ<0x10000", "typ", lambda v: 0 < v < 0x10000),
    ("0<spr<10000", "spr", lambda v: 0 < v < 10000),
    ("facing in (-1,1)", "facing", lambda v: v in (-1.0, 1.0)),
    ("0<=x<=2200", "x", lambda v: 0.0 <= v <= 2200.0),
    ("15<=y<=300", "y", lambda v: 15.0 <= v <= 300.0),
)


#: The record block one read must cover. 0x200 bytes at `rec` is what `p1_impact_probe.fields`
#: reads, and on a live round it came back complete for 12 of 12 census records (critic,
#: 2026-12-06T05:2xZ) while the 0x80 window at rec+0x80 is the read that flaps: one candidate gave
#: `plausible_instances` 0 and then 5 on two back-to-back calls with identical arguments.
REC = 0x200


def fields_of_why(pid, rec, tries=2):
    """(the five discriminator fields, or None and WHY) - a refusal that names its cause.

    `identity_live` printed "unreadable (no fields this attempt)" for a record whose read had
    failed, and the orchestrator read that as the defect: a reader that cannot say why it could not
    read is indistinguishable from a record that is not there. The reason is one of three measured
    facts now - how many bytes came back, on which attempt, and what the address was.
    """
    raw, last = None, "not attempted"
    for k in range(max(1, tries)):
        raw = n.memory_many(pid, [(rec, REC, "/tmp/id_rec.bin")])[0]
        if raw is not None and len(raw) >= REC:
            break
        last = ("short read %d/%d B at %#x (attempt %d)" %
                (len(raw) if raw is not None else 0, REC, rec, k + 1))
    if raw is None or len(raw) < REC:
        return None, last
    out = {"typ": struct.unpack_from("<I", raw, 0xB8)[0],
           "spr": struct.unpack_from("<I", raw, 0xBC)[0]}
    for key, off in (("facing", 0xD8), ("x", 0xEC), ("y", 0xF0)):
        out[key] = struct.unpack_from("<f", raw, off)[0]
    return out, None


def fields_of(pid, rec, tries=2):
    """The five discriminator fields of one record, or None when its memory will not read.

    Reads the WHOLE record (`REC` bytes at `rec`), not the 0x80 window above it. That window read
    was the flap measured on the live game (2026-12-06T03:50Z): `fields_of` returned None once and
    the same call a second later resolved the pair, so records left the census as if they were junk
    and the episode became a `no_match`. Two tries as well, because the trainer scans the same heap.
    The reason for a refusal is in `fields_of_why`.
    """
    return fields_of_why(pid, rec, tries=tries)[0]


def reject_reason_from(f):
    """The failing discriminators of one ALREADY-READ field dict (or None when it passes)."""
    if f is None:
        return "unreadable"
    fails = [f"{name} (got {f[key]!r})" for name, key, ok in DISCRIMINATORS if not ok(f[key])]
    return "; ".join(fails) or None


def reject_reason(pid, rec):
    """None when the record passes all five, else the failing ones with the value read.

    A bool is not enough (supervisor, 2026-12-06): "do not loosen a discriminator without knowing
    which record it is dropping". Every refusal in the log names the record and the test.
    """
    return reject_reason_from(fields_of(pid, rec))


def plausible(pid, rec):
    """The five discriminators that killed every junk pair during Gate A.

    A small type word at 0xB8, a sprite index 0 < spr < 10000 at 0xBC, a facing of exactly -1.0/1.0,
    x inside the screen (0..2200) and y in 15..300 (a fighter is never outside those). The type test
    reads the real type field as of 2026-12-06T13:5xZ; see `DISCRIMINATORS` for the measurement that
    moved it off 0x88.
    """
    return reject_reason(pid, rec) is None


def plausible_instances(pid, type_ptr):
    """The instances of one object definition that pass `plausible`."""
    return [i for i in s.instances_of_type(pid, type_ptr) if plausible(pid, i["rec"])]


def _scan_type_buf(raw, base, type_word):
    import numpy as np
    if not raw or len(raw) < REC:
        return []
    u = np.frombuffer(raw[:len(raw) // 4 * 4], "<u4")
    k = 0xB8 // 4 + 2
    if len(u) < k:
        return []
    idx = np.arange(0, len(u) - k, 0x200 // 4)
    objs, ids = u[idx + 0xB8 // 4], u[idx + 0xB4 // 4]
    xs = u[idx + 0xEC // 4].view("<f4")
    ys = u[idx + 0xF0 // 4].view("<f4")
    out = []
    for j in np.nonzero(objs == int(type_word))[0]:
        rid, x, y = int(ids[j]), float(xs[j]), float(ys[j])
        if _fsm.ID_MIN <= rid <= _fsm.ID_MAX and 0.0 <= x <= 1943.0 and 50.0 <= y <= 250.0:
            out.append({"addr": base + int(idx[j]) * 4, "id": rid, "type": int(type_word), "x": x, "y": y})
    return out


def find_type_near(pid, near_addr, type_word, span=0x200000):
    """Fast local scan for live records of `type_word` within +-`span` of `near_addr`."""
    regs = [r for r in s.regions(pid) if r[0] <= int(near_addr) < r[1]]
    ra, rb = regs[0] if regs else (0, 1 << 40)
    lo = max(ra, int(near_addr) - span) & ~0xFFF
    hi = min(rb, int(near_addr) + span + 0xFFF) & ~0xFFF
    if hi <= lo:
        return []
    tmp = f"/tmp/id_near_{pid}.bin"
    raw = n.memory(pid, lo, hi - lo, tmp)
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return _scan_type_buf(raw, lo, type_word)


def find_type_anywhere(pid, type_word):
    """Fallback vectorized region scan for `type_word` (cheap replacement for census)."""
    out = []
    tmp = f"/tmp/id_any_{pid}.bin"
    for ra, rb in s.regions(pid):
        if rb - ra < REC:
            continue
        raw = n.memory(pid, ra, rb - ra, tmp)
        out.extend(_scan_type_buf(raw, ra, type_word))
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return out


def census(pid, types=(155, 244)):
    """Every fighter-shaped record, by type word, with an id and a legal x — our one census.

    MOVED HERE 2026-12-06 from `tools/enter_live.census`, which now calls this. It has to be the same
    function for the trainer and for `scripts/identity_live.py`: the script carried its own copy
    (`nidstate.find_fighters` + `p1i.fields`) and on a live round that copy returned TWELVE records
    whose addresses were not heap records at all (0x7517486e0000, ids 1057964032) - so its
    "census" and the trainer's were different sets, and `identity.players` was being handed junk ids
    to filter the chain with. The id range and the legal-x test below are what makes it a census.
    """
    from tools import death_detector as dd
    from tools import p1_impact_probe as p1i
    if not n.ping(pid):
        return []
    out = []
    for t in types:
        for addr, rid, _spr in dd.find_player_candidates(pid, types=[t]).get(t, []):
            # A 32-bit heap address. `nidstate.find_fighters` admitted two records at 64-bit host
            # addresses (0x7517xxx...) whose "id" was a float re-read as u32 (1061486592 = 6.4) —
            # critic 2026-12-06T05:2xZ. The id range below rejects those too; this is the cheap
            # second door, because a junk address that happens to land in the id range would not be.
            if not (0 < addr < 0x100000000):
                continue
            f = p1i.fields(pid, addr)
            if f and _fsm.ID_MIN <= rid <= _fsm.ID_MAX and 0.0 <= f["x"] <= 1943.0:
                out.append({**f, "type_word": t})
    return out


CENSUS_CACHE = {}
def cached_census(pid, ttl=0.5):
    key = (int(pid), id(census))
    now = time.monotonic()
    hit = CENSUS_CACHE.get(key)
    if hit is None or now - hit[0] > ttl:
        t0 = time.perf_counter()
        rows = census(pid)
        hit = (now, rows, (time.perf_counter() - t0) * 1000.0)
        CENSUS_CACHE[key] = hit
    return hit[1], hit[2]


def resolve_type(pid, seeds, fighter_ids=None, max_seeds=24):
    """(object definition, why) for the list that holds the two players, or (None, why).

    MEASURED 2026-12-06T02:2xZ against the trainer's own live game (pid 819016, room 29), and it
    corrects this module's first version. That version asked for "an object definition whose instance
    list is exactly two plausible records", which is what `identity_live.py` had observed on a
    READY/attract screen. In a live round it is false:

      * `type_of_record` returned None for 6 of the 7 census records (it scans memory for a qword and
        validates by walking the chain; the node layout it assumes holds for some records only);
      * the one record that resolved gave a chain of **10** instances with **5** plausible ones -
        several records per fighter (104091/104092 at (254,180), 104094/104095 at (558,160),
        102455 at (406,132)), so `len(plausible) == 2` could never hold;
      * `plausible` is therefore a filter, not an identity: it keeps actor-like records, and the
        fight's two players are among them.

    So the definition is found by CONTAINING the fighter records, not by holding exactly two:
    `fighter_ids` (the census's own fighter scan, which is how this project has always found candidate
    records) selects from the engine's list. The two records it selects ARE the pair; if it selects
    one, three or none the answer is (None, why) and the caller refuses.

    The seeds are tried in the caller's order (its measured actor first) and each one costs one
    `type_of_record` scan, so a successful definition is cached per pid.
    """
    cached = TYPE_CACHE.get(pid)
    if cached:
        ok = select(pid, cached, fighter_ids)
        if len(ok) == 2:
            return cached, "cache"
        TYPE_CACHE.pop(pid, None)
        why = f"cached type {cached:#x} selects {len(ok)} fighter(s), re-resolving"
    else:
        why = None
    per_def, tried = {}, []
    for rec in list(seeds)[:max_seeds]:
        if not rec or rec in tried:
            continue
        tried.append(rec)
        cand = s.type_of_record(pid, rec)
        if not cand:
            per_def.setdefault(None, 0)
            per_def[None] += 1
            continue
        if cand not in per_def:
            per_def[cand] = len(select(pid, cand, fighter_ids))
        if per_def[cand] == 2:
            TYPE_CACHE[pid] = cand
            return cand, (why or f"seed {rec:#x} -> type {cand:#x}")
    detail = ", ".join(f"{('None' if k is None else hex(k))}:{v} fighter(s)"
                       for k, v in sorted(per_def.items(), key=lambda kv: str(kv[0])))
    return None, (why or f"no instance list holds two of the census's fighters "
                         f"({detail}; {len(tried)} seed(s) tried)")


def select(pid, type_ptr, fighter_ids=None):
    """The instances of one definition that pass `plausible` and, if given, are census fighters."""
    ok = plausible_instances(pid, type_ptr)
    if fighter_ids is not None:
        ok = [i for i in ok if i["id"] in fighter_ids]
    return ok


def cross_type(pid, two):
    """True when the pair is one 155 and one 244 - what a match IS, by type word.

    MEASURED 2026-12-06T18:2xZ on the trainer's live game (pid 2959681): the census held ids 104980
    (typ 155, y=160) and 104893 (typ 244, y=192) as the arena pair, and the object definition that
    resolved (0x16e9200) had an EMPTY instance list while `type_of_record` returned None for 3 of 5
    seeds. A list holding "two census fighters" can therefore hold two of the SAME type, and before
    this a same-type pair satisfied the count and was then pressed and refused ("0 of 2 moved").
    """
    if len(two) != 2:
        return False
    ts = []
    for i in two:
        t = i.get("typ")
        if t is None:
            f = fields_of(pid, i["rec"])
            t = f["typ"] if f else None
        ts.append(t)
    return sorted(ts) == [155, 244]


def pair_from_census(pid, recs, min_gap=40.0):
    """Cross-type candidate pairs drawn from the census ITSELF, nearest-in-x first.

    WHY THIS EXISTS (measured 2026-12-06T18:2xZ, pid 2959681): `type_of_record` resolved 1 of 5 census
    seeds and the definition it returned had an EMPTY instance list, so `players` said "no instance
    list holds two of the census's fighters" while the census plainly held one 155 at x=1565.5 and one
    244 at x=1261.5 in the same round - the live pair, which the trainer's own press test named. The
    engine rebuilds its lists per round; a rule that requires a list to still hold the fighters makes
    the identity depend on the engine's bookkeeping instead of on the game. Membership here is the
    census (`recs`: record addresses), and the PRESS still decides which member our keys drive, so
    nothing is asserted that is not measured.
    """
    out = []
    for addr in recs:
        f = fields_of(pid, addr)
        if f is None:
            continue
        rid = None
        raw = n.memory(pid, addr + 0xB4, 4, "/tmp/id_pfc.bin")
        if raw:
            rid = struct.unpack("<i", raw)[0]
        out.append({"rec": addr, "id": rid, "typ": f["typ"], "spr": f["spr"],
                    "x": f["x"], "y": f["y"]})
    left = [r for r in out if r["typ"] == 155]
    right = [r for r in out if r["typ"] == 244]
    pairs = [[a, b] for a in left for b in right]
    pairs.sort(key=lambda ab: (0 if abs(ab[0]["x"] - ab[1]["x"]) >= min_gap else 1,
                               abs(ab[0]["x"] - ab[1]["x"])))
    return pairs


def press_pair(pid, two, hold=0.30, min_move=8.0):
    """(the mover's record, why) after pressing `d` — the actor test, at the level of a PAIR.

    WHY THIS IS NOT OPTIONAL (measured 2026-12-06T03:0xZ on the trainer's live game, pid 859588, room
    29): the census held TWELVE records that pass `plausible`, i.e. THREE plausible pairs - ids
    100413/100414 at y=128, 100384/100385 at y=160, 105248/105251 at y=192. Two of them are not
    controllable and the chain that selects exactly two census fighters existed for more than one
    definition, so `select(...) == 2` alone picked the y=128 pair, which does not move on `d` (three
    attempts, deltas [0.0, 0.0]). `scripts/identity_live.py` step 3 caught it. A pair whose
    membership is decided by a list must still be shown to be the players by behaviour.
    """
    before = {i["rec"]: s.read_x(pid, i["rec"]) for i in two}
    if any(v is None for v in before.values()):
        # A REFUSAL, NOT A TRACEBACK (critic 2026-12-06T03:50Z: `press_pair` raised
        # `TypeError: unsupported operand type(s) for -: 'NoneType' and 'float'` on the first pair
        # `~/idjudge/census_breakdown.py` tried). A record whose x will not read is not a mover.
        gone = [hex(r) for r, v in before.items() if v is None]
        return None, f"x unreadable on {gone} before the press - not pressed"
    n.spy_keydown(pid, "d")
    time.sleep(hold)
    n.spy_keyup(pid, "d")
    time.sleep(0.15)
    after = {i["rec"]: s.read_x(pid, i["rec"]) for i in two}
    moved = [r for r in before if abs((after[r] if after.get(r) is not None else before[r])
                                     - before[r]) > min_move]
    deltas = [round((after[r] if after.get(r) is not None else before[r]) - before[r], 1)
              for r in before]
    if len(moved) != 1:
        return None, f"{len(moved)} of 2 moved on 'd' (deltas {deltas})"
    return moved[0], f"one of 2 moved on 'd' (deltas {deltas})"


def _oriented(pid, two, me_rec=None, measured_id=None):
    """`two` with 'me'/'them' named from the press (strongest), else the measured id, else nothing."""
    me = next((i for i in two if i["rec"] == me_rec), None) if me_rec else None
    if me is None and measured_id is not None:
        me = next((i for i in two if i["id"] == measured_id), None)
    if me is None:
        return [{"rec": i["rec"], "id": i["id"], "x": s.read_x(pid, i["rec"]),
                 "y": s.read_y(pid, i["rec"])} for i in two], None
    them = next(i for i in two if i is not me)
    return ([{"rec": me["rec"], "id": me["id"], "x": s.read_x(pid, me["rec"]),
              "y": s.read_y(pid, me["rec"]), "role": "me"},
             {"rec": them["rec"], "id": them["id"], "x": s.read_x(pid, them["rec"]),
              "y": s.read_y(pid, them["rec"]), "role": "them"}], me["rec"])


def players(pid, seeds, fighter_ids=None, measured_id=None, max_seeds=24, max_defs=4,
            verify=True, hold=0.30):
    """(the two players, why) where each player is {'rec','id','x','y'[,'role']} - or ([], why).

    Exactly two, or none: one player and a sprite is not a match, and the caller must not be handed a
    half pair it would then have to type-word its way out of.

    Membership = the engine's list, filtered by the census's fighter ids. WHICH of the definitions
    that hold two census fighters is the players' is decided BY PRESSING `d` (one member of the pair
    must move and the other must not), because the census on a live round holds several plausible
    pairs and the list does not say which is controllable. The verified definition and the record
    that moved are cached per game pid, so the press is paid once per process, and the moving record
    is our side - orientation comes out of the same measurement instead of a type word.
    """
    cached = TYPE_CACHE.get(pid)
    if cached:
        two = select(pid, cached, fighter_ids)
        if len(two) == 2 and cross_type(pid, two):
            out, me_rec = _oriented(pid, two, PRESS_CACHE.get(pid), measured_id)
            return out, f"type {cached:#x} (cached)"
        TYPE_CACHE.pop(pid, None)
        PRESS_CACHE.pop(pid, None)
    cands, tried, no_def = [], [], 0
    for rec in list(seeds)[:max_seeds]:
        if not rec or rec in tried:
            continue
        tried.append(rec)
        cand = s.type_of_record(pid, rec)
        if not cand:
            no_def += 1
            continue
        if any(cand == c for c, _ in cands):
            continue
        two = select(pid, cand, fighter_ids)
        if len(two) == 2 and cross_type(pid, two):
            cands.append((cand, two))
            if len(cands) >= max_defs:
                break
    whys = []
    # The measured record's own definition first, then the rest: a pair containing this episode's
    # measured actor is the likely one, and if the press then fails we still try the others.
    cands.sort(key=lambda c: 0 if any(i["id"] == measured_id for i in c[1]) else 1)
    for cand, two in cands:
        if not verify:
            out, me_rec = _oriented(pid, two, None, measured_id)
            return out, f"type {cand:#x} (not verified)"
        me_rec, why = press_pair(pid, two, hold=hold)
        whys.append(f"type {cand:#x}: {why}")
        if me_rec:
            TYPE_CACHE[pid] = cand
            PRESS_CACHE[pid] = me_rec
            out, _ = _oriented(pid, two, me_rec, measured_id)
            return out, f"type {cand:#x} ({why})"
    # NO LIST ANSWERED THE PRESS (or none held a cross-type pair): the census pairs are pressed next.
    # Measured 2026-12-06T18:2xZ, pid 2959681: the definition that resolved (0x16e9200) held two
    # cross-type census records, the press moved neither, and the round plainly had one 155 at x=1566
    # and one 244 at x=1262 - the pair the trainer's own press test named. The engine rebuilds its
    # lists per round; requiring a list to hold the fighters makes identity depend on the engine's
    # bookkeeping instead of on the game. Membership becomes the census, the PRESS stays the proof.
    out = _press_census_pairs(pid, seeds, measured_id, hold, whys)
    if out is not None:
        return out
    return [], (f"no instance list holds two of the census's fighters that answer 'd' "
                f"({len(tried)} seed(s) tried, {no_def} unresolved) and no census pair answered "
                f"'d' (" + "; ".join(whys) + ")")


def _press_census_pairs(pid, seeds, measured_id, hold, whys):
    """Press cross-type census pairs, nearest in x first; (pair, why) or None."""
    for two in pair_from_census(pid, seeds)[:6]:
        me_rec, why = press_pair(pid, two, hold=hold)
        whys.append(f"census {sorted(i['id'] for i in two)}: {why}")
        if me_rec:
            PRESS_CACHE[pid] = me_rec
            out, _ = _oriented(pid, two, me_rec, measured_id)
            return out, "census pair (" + why + ")"
    return None


def forget(pid=None):
    """Drop the cache for one pid (or all). Called when a game process dies."""
    if pid is None:
        TYPE_CACHE.clear()
        PRESS_CACHE.clear()
    else:
        TYPE_CACHE.pop(pid, None)
        PRESS_CACHE.pop(pid, None)
