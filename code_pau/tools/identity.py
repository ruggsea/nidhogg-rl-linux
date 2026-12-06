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

import struct

import nidlinux as n
import nidstate as s

#: game pid -> object definition whose instance list is the two players.
TYPE_CACHE: dict = {}


def plausible(pid, rec):
    """The five discriminators that killed every junk pair during Gate A.

    `typ > 0x10000` (a heap pointer, not a type word), `0 < anim < 10000`, a facing of exactly
    -1.0/1.0, x inside the screen (0..2200) and y in 15..300 (a fighter is never outside those).
    """
    raw = n.memory_many(pid, [(rec + 0x80, 0x80, "/tmp/id_rec.bin")])[0]
    if raw is None or len(raw) < 0x80:
        return False
    typ = struct.unpack_from("<I", raw, 0x88 - 0x80)[0]
    anim = struct.unpack_from("<I", raw, 0xBC - 0x80)[0]
    facing, x, y = (struct.unpack_from("<f", raw, off - 0x80)[0] for off in (0xD8, 0xEC, 0xF0))
    return (typ > 0x10000 and 0 < anim < 10000 and facing in (-1.0, 1.0)
            and 0.0 <= x <= 2200.0 and 15.0 <= y <= 300.0)


def plausible_instances(pid, type_ptr):
    """The instances of one object definition that pass `plausible`."""
    return [i for i in s.instances_of_type(pid, type_ptr) if plausible(pid, i["rec"])]


def resolve_type(pid, seeds, max_seeds=6):
    """The object definition whose instance list is exactly the two players, or (None, why).

    `seeds` is a list of record addresses to try as the starting point; the CALLER decides the order
    (its own measured actor first). The cache is consulted first and re-resolved when it stops
    yielding exactly two plausible instances - one full memory dump per re-resolution, not per call.
    """
    cached = TYPE_CACHE.get(pid)
    if cached:
        ok = plausible_instances(pid, cached)
        if len(ok) == 2:
            return cached, "cache"
        TYPE_CACHE.pop(pid, None)
        why = f"cached type {cached:#x} now has {len(ok)} plausible instance(s), re-resolving"
    else:
        why = None
    tried = []
    for rec in list(seeds)[:max_seeds]:
        if not rec:
            continue
        if rec in tried:
            continue
        tried.append(rec)
        cand = s.type_of_record(pid, rec)
        if not cand:
            continue
        ok = plausible_instances(pid, cand)
        if len(ok) == 2:
            TYPE_CACHE[pid] = cand
            return cand, (why or f"seed {rec:#x} -> type {cand:#x}")
    return None, (why or f"no object definition with exactly two plausible instances "
                         f"(seeds tried: {[hex(r) for r in tried]})")


def players(pid, seeds, max_seeds=6):
    """(the two players, why) where each player is {'rec','id','x','y'} - or ([], why).

    Exactly two, or none: one player and a sprite is not a match, and the caller must not be handed a
    half pair it would then have to type-word its way out of.
    """
    type_ptr, why = resolve_type(pid, seeds, max_seeds=max_seeds)
    if not type_ptr:
        return [], why
    out = []
    for inst in plausible_instances(pid, type_ptr):
        out.append({"rec": inst["rec"], "id": inst["id"],
                    "x": s.read_x(pid, inst["rec"]), "y": s.read_y(pid, inst["rec"])})
    if len(out) != 2:
        return [], f"type {type_ptr:#x} holds {len(out)} plausible instance(s), not two"
    return out, f"type {type_ptr:#x} ({why})"


def forget(pid=None):
    """Drop the cache for one pid (or all). Called when a game process dies."""
    if pid is None:
        TYPE_CACHE.clear()
    else:
        TYPE_CACHE.pop(pid, None)
