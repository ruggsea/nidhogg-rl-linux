#!/usr/bin/env python3
"""Tests for the one reader of the player pair (`tools/identity.py`), with a fake game.

Every faked read is a real shape: the record buffer the discriminators look at, the object
definition, and the instance chain. Run:

    ~/nf-p/venv/bin/python3 code_pau/tools/identity_test.py
"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import identity as ident                                        # noqa: E402

FAILS = []


def _rec_buf(typ=0x11000, anim=5, facing=1.0, x=500.0, y=192.0):
    """The 0x80 bytes `plausible` reads, from rec+0x80."""
    b = bytearray(0x80)
    struct.pack_into("<I", b, 0x88 - 0x80, typ)
    struct.pack_into("<I", b, 0xBC - 0x80, anim)
    struct.pack_into("<f", b, 0xD8 - 0x80, facing)
    struct.pack_into("<f", b, 0xEC - 0x80, x)
    struct.pack_into("<f", b, 0xF0 - 0x80, y)
    return bytes(b)


class FakeGame:
    """n.memory_many + s.type_of_record + s.instances_of_type, all from dicts."""

    def __init__(self):
        self.bufs = {}            # rec -> the 0x80 bytes at rec+0x80
        self.types = {}           # rec -> object definition
        self.chains = {}          # type_ptr -> [{"rec":..., "id":...}]
        self.calls = {"type_of_record": 0, "instances_of_type": 0, "memory_many": 0}
        self._real = (ident.n.memory_many, ident.s.type_of_record, ident.s.instances_of_type,
                      ident.s.read_x, ident.s.read_y)
        ident.n.memory_many = self.memory_many
        ident.s.type_of_record = self.type_of_record
        ident.s.instances_of_type = self.instances_of_type
        ident.s.read_x = lambda pid, rec: 100.0 + (rec % 10)
        ident.s.read_y = lambda pid, rec: 192.0

    def close(self):
        (ident.n.memory_many, ident.s.type_of_record, ident.s.instances_of_type,
         ident.s.read_x, ident.s.read_y) = self._real

    def memory_many(self, pid, reqs, timeout=None):
        self.calls["memory_many"] += 1
        out = []
        for addr, _n, _f in reqs:
            out.append(self.bufs.get(addr - 0x80))
        return out

    def type_of_record(self, pid, rec, timeout=120, max_candidates=200):
        self.calls["type_of_record"] += 1
        return self.types.get(rec)

    def instances_of_type(self, pid, type_ptr):
        self.calls["instances_of_type"] += 1
        return self.chains.get(type_ptr, [])


class Plausible(unittest.TestCase):
    """The five discriminators, one at a time: each must be able to REJECT (a check that cannot
    reject is not a check - every one of these was a junk pair during Gate A)."""

    def setUp(self):
        self.g = FakeGame()
        self.g.bufs[0x1000] = _rec_buf()

    def tearDown(self):
        self.g.close()

    def test_a_real_record_passes(self):
        self.assertTrue(ident.plausible(1, 0x1000))

    def test_a_type_word_that_is_not_a_heap_pointer_fails(self):
        self.g.bufs[0x1000] = _rec_buf(typ=0x100)
        self.assertFalse(ident.plausible(1, 0x1000))

    def test_an_animation_counter_out_of_range_fails(self):
        for anim in (0, 10000):
            self.g.bufs[0x1000] = _rec_buf(anim=anim)
            self.assertFalse(ident.plausible(1, 0x1000))

    def test_a_facing_that_is_not_pm_one_fails(self):
        self.g.bufs[0x1000] = _rec_buf(facing=0.0)
        self.assertFalse(ident.plausible(1, 0x1000))

    def test_an_x_off_the_screen_fails(self):
        self.g.bufs[0x1000] = _rec_buf(x=2500.0)
        self.assertFalse(ident.plausible(1, 0x1000))

    def test_a_y_outside_the_arena_range_fails(self):
        for y in (14.0, 301.0):
            self.g.bufs[0x1000] = _rec_buf(y=y)
            self.assertFalse(ident.plausible(1, 0x1000))

    def test_an_unreadable_record_fails(self):
        self.g.bufs.clear()
        self.assertFalse(ident.plausible(1, 0x1000))


class ResolveType(unittest.TestCase):
    def setUp(self):
        self.g = FakeGame()
        ident.forget()

    def tearDown(self):
        self.g.close()
        ident.forget()

    def _two(self, a=0x1000, b=0x2000, type_ptr=0x16E9A00):
        for rec in (a, b):
            self.g.bufs[rec] = _rec_buf()
            self.g.types[rec] = type_ptr
        self.g.chains[type_ptr] = [{"rec": a, "id": 1}, {"rec": b, "id": 2}]

    def test_a_type_with_exactly_two_plausible_instances_is_chosen(self):
        self._two()
        typ, why = ident.resolve_type(7, [0x1000, 0x2000])
        self.assertEqual(typ, 0x16E9A00)
        self.assertIn("0x16e9a00", why)

    def test_a_junk_type_is_not_chosen(self):
        """A 13-instance list (swords, particles) was found this way: the shape test rejects it."""
        self.g.bufs[0x1000] = _rec_buf()
        self.g.types[0x1000] = 0xAAAA
        self.g.chains[0xAAAA] = [{"rec": 0x1000, "id": 1}, {"rec": 0x1001, "id": 2},
                                 {"rec": 0x1002, "id": 3}]
        typ, why = ident.resolve_type(7, [0x1000])
        self.assertIsNone(typ)
        self.assertIn("no object definition", why)

    def test_the_resolved_type_is_cached_and_not_re_dumped(self):
        self._two()
        ident.resolve_type(7, [0x1000])
        n = self.g.calls["type_of_record"]
        typ, why = ident.resolve_type(7, [0x1000])
        self.assertEqual(typ, 0x16E9A00)
        self.assertEqual(why, "cache")
        self.assertEqual(self.g.calls["type_of_record"], n, "a cached type must not re-dump memory")

    def test_a_cached_type_that_stops_matching_is_re_resolved(self):
        """A new round reallocates the players: the cached definition's list no longer holds two."""
        self._two()
        ident.resolve_type(7, [0x1000])
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 1}]
        typ, why = ident.resolve_type(7, [0x1000])
        self.assertIsNone(typ)
        self.assertIn("re-resolving", why)

    def test_forget_clears_the_cache(self):
        self._two()
        ident.resolve_type(7, [0x1000])
        ident.forget(7)
        self.assertNotIn(7, ident.TYPE_CACHE)


class Players(unittest.TestCase):
    def setUp(self):
        self.g = FakeGame()
        ident.forget()
        for rec in (0x1000, 0x2000):
            self.g.bufs[rec] = _rec_buf()
            self.g.types[rec] = 0x16E9A00
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 11}, {"rec": 0x2000, "id": 22}]

    def tearDown(self):
        self.g.close()
        ident.forget()

    def test_two_players_with_their_id_and_position(self):
        out, why = ident.players(7, [0x1000])
        self.assertEqual([p["id"] for p in out], [11, 22])
        self.assertEqual(len(out), 2)
        self.assertTrue(all(set(p) == {"rec", "id", "x", "y"} for p in out))
        self.assertIn("type 0x16e9a00", why)

    def test_a_type_with_one_instance_is_not_resolved_at_all(self):
        """`resolve_type` refuses a definition whose list is not exactly two, so `players` reports the
        resolution failure - the message names the seeds it tried."""
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 11}]
        out, why = ident.players(7, [0x1000])
        self.assertEqual(out, [])
        self.assertIn("exactly two plausible instances", why)
        self.assertIn("0x1000", why)

    def test_a_list_that_shrinks_between_the_resolve_and_the_re_walk_is_refused(self):
        """`players` re-walks after resolving the type; a new round can reallocate under it. Then the
        pair is refused as `not two` rather than handed on as a half pair (this branch is why a
        1-instance walk cannot reach the caller as one player)."""
        real = self.g.instances_of_type
        state = {"n": 0}

        def shrinking(pid, type_ptr):
            state["n"] += 1
            if state["n"] == 1:
                return real(pid, type_ptr)          # resolve_type sees two
            return [{"rec": 0x1000, "id": 11}]      # the re-walk sees one

        # the module attribute, because FakeGame bound the method into `ident.s` in __init__
        ident.s.instances_of_type = shrinking
        out, why = ident.players(7, [0x1000])
        self.assertEqual(out, [])
        self.assertIn("not two", why)


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=2).result
    bad = len(r.failures) + len(r.errors)
    print("identity_test:", "FAIL" if bad else "all checks passed", f"({bad} failure(s))")
    raise SystemExit(1 if bad else 0)
