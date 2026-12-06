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
        self.calls = {"type_of_record": 0, "instances_of_type": 0, "memory_many": 0,
                      "keydown": 0, "keyup": 0}
        self.xs = {}              # rec -> x, so a faked press can move one record
        self.moves = {}           # rec -> px added to x on every press (the controllable fighter)
        self._real = (ident.n.memory_many, ident.s.type_of_record, ident.s.instances_of_type,
                      ident.s.read_x, ident.s.read_y, ident.n.spy_keydown, ident.n.spy_keyup,
                      ident.time)
        ident.n.memory_many = self.memory_many
        ident.s.type_of_record = self.type_of_record
        ident.s.instances_of_type = self.instances_of_type
        ident.s.read_x = self.read_x
        ident.s.read_y = lambda pid, rec: 192.0
        ident.n.spy_keydown = self.spy_keydown
        ident.n.spy_keyup = self.spy_keyup
        ident.time = _NoSleep()

    def close(self):
        (ident.n.memory_many, ident.s.type_of_record, ident.s.instances_of_type,
         ident.s.read_x, ident.s.read_y, ident.n.spy_keydown, ident.n.spy_keyup,
         ident.time) = self._real

    def read_x(self, pid, rec):
        return self.xs.get(rec, 100.0 + (rec % 10))

    def spy_keydown(self, pid, key):
        self.calls["keydown"] += 1

    def spy_keyup(self, pid, key):
        self.calls["keyup"] += 1
        for rec, d in self.moves.items():          # only the record that answers 'd' moves
            self.xs[rec] = self.read_x(None, rec) + d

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


class _NoSleep:
    """`press_pair` holds 'd' for 0.15-0.30 s of game time; a fake that presses needs no clock."""

    def sleep(self, _s):
        pass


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


class RejectReason(unittest.TestCase):
    """A refusal must name WHICH test dropped the record, with the value read (supervisor,
    2026-12-06). A bool that is quietly wrong looks exactly like "no fighters on screen"."""

    def setUp(self):
        self.g = FakeGame()
        self.g.bufs[0x1000] = _rec_buf()

    def tearDown(self):
        self.g.close()

    def test_a_passing_record_has_no_reason(self):
        self.assertIsNone(ident.reject_reason(1, 0x1000))

    def test_every_discriminator_can_name_itself_and_the_value(self):
        cases = [("typ>0x10000", _rec_buf(typ=0x100)), ("0<anim<10000", _rec_buf(anim=0)),
                 ("facing in (-1,1)", _rec_buf(facing=0.5)), ("0<=x<=2200", _rec_buf(x=2500.0)),
                 ("15<=y<=300", _rec_buf(y=400.0))]
        for name, buf in cases:
            self.g.bufs[0x1000] = buf
            why = ident.reject_reason(1, 0x1000)
            self.assertIn(name, why, f"{name} did not name itself")
            self.assertRegex(why, r"got ", f"{name} did not print the value it read")

    def test_an_unreadable_record_says_so(self):
        self.g.bufs.clear()
        self.assertEqual(ident.reject_reason(1, 0x1000), "unreadable")

    def test_a_transient_short_read_is_retried(self):
        """The trainer reads the same heap: one short read must not drop a player out of the pair."""
        real = self.g.memory_many
        state = {"n": 0}

        def flaky(pid, reqs, timeout=None):
            state["n"] += 1
            return [None] if state["n"] == 1 else real(pid, reqs, timeout)

        ident.n.memory_many = flaky
        self.assertTrue(ident.plausible(1, 0x1000))
        self.assertEqual(state["n"], 2)


class Players(unittest.TestCase):
    """The pair from the engine's list, and WHICH chain is the players' decided by control."""

    def setUp(self):
        self.g = FakeGame()
        ident.forget()
        self.g.bufs[0x1000] = _rec_buf()
        self.g.bufs[0x2000] = _rec_buf()
        self.g.types[0x1000] = 0x16E9A00
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 11}, {"rec": 0x2000, "id": 22}]

    def tearDown(self):
        self.g.close()
        ident.forget()

    def test_the_pair_is_the_census_fighters_of_one_chain(self):
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22}, verify=False)
        self.assertEqual([p["id"] for p in out], [11, 22])
        self.assertEqual(len(out), 2)
        self.assertTrue(all(set(p) == {"rec", "id", "x", "y"} for p in out))
        self.assertIn("type 0x16e9a00", why)

    def test_control_decides_which_of_two_chains_is_the_players(self):
        """THE BUG THIS CLASS EXISTS FOR (measured live 2026-12-06T03:0xZ): the census held three
        plausible pairs and two of their chains each held exactly two census fighters. The list alone
        picked the y=128 pair, which does not move on 'd'. The pair that answers 'd' is the players."""
        self.g.bufs[0x3000] = _rec_buf()
        self.g.bufs[0x4000] = _rec_buf()
        self.g.types[0x3000] = 0xBBBB00
        self.g.chains[0xBBBB00] = [{"rec": 0x3000, "id": 33}, {"rec": 0x4000, "id": 44}]
        self.g.moves = {0x3000: 30.0}          # only the second pair answers 'd'
        out, why = ident.players(7, [0x1000, 0x3000], fighter_ids={11, 22, 33, 44})
        self.assertEqual([p["id"] for p in out], [33, 44])
        self.assertEqual([p["role"] for p in out], ["me", "them"])
        self.assertIn("moved on 'd'", why)
        self.assertEqual(ident.TYPE_CACHE[7], 0xBBBB00)
        self.assertEqual(ident.PRESS_CACHE[7], 0x3000)

    def test_a_pair_nobody_controls_is_refused(self):
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22})
        self.assertEqual(out, [])
        self.assertIn("no candidate pair answered 'd'", why)
        self.assertIn("0x16e9a00", why)

    def test_the_verified_chain_and_the_mover_are_cached(self):
        self.g.moves = {0x1000: 30.0}
        ident.players(7, [0x1000], fighter_ids={11, 22})
        dumps, presses = self.g.calls["type_of_record"], self.g.calls["keyup"]
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22})
        self.assertEqual(why, "type 0x16e9a00 (cached)")
        self.assertEqual([p["role"] for p in out], ["me", "them"])
        self.assertEqual(self.g.calls["type_of_record"], dumps, "a cached chain must not re-dump")
        self.assertEqual(self.g.calls["keyup"], presses, "a cached chain must not press again")

    def test_a_cached_chain_that_stops_holding_two_census_fighters_is_re_resolved(self):
        self.g.moves = {0x1000: 30.0}
        ident.players(7, [0x1000], fighter_ids={11, 22})
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 11}]
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22})
        self.assertEqual(out, [])
        self.assertNotIn(7, ident.TYPE_CACHE)

    def test_the_measured_id_orders_the_candidates(self):
        self.g.bufs[0x3000] = _rec_buf()
        self.g.bufs[0x4000] = _rec_buf()
        self.g.types[0x3000] = 0xBBBB00
        self.g.chains[0xBBBB00] = [{"rec": 0x3000, "id": 33}, {"rec": 0x4000, "id": 44}]
        out, why = ident.players(7, [0x1000, 0x3000], fighter_ids={11, 22, 33, 44},
                                 measured_id=33, verify=False)
        self.assertEqual([p["id"] for p in out], [33, 44])
        self.assertEqual([p["role"] for p in out], ["me", "them"])

    def test_a_chain_with_one_census_fighter_is_not_a_candidate(self):
        self.g.chains[0x16E9A00] = [{"rec": 0x1000, "id": 11}]
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22})
        self.assertEqual(out, [])
        self.assertIn("no instance list holds two", why)

    def test_forget_clears_both_caches(self):
        self.g.moves = {0x1000: 30.0}
        ident.players(7, [0x1000], fighter_ids={11, 22})
        ident.forget(7)
        self.assertNotIn(7, ident.TYPE_CACHE)
        self.assertNotIn(7, ident.PRESS_CACHE)


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=2).result
    bad = len(r.failures) + len(r.errors)
    print("identity_test:", "FAIL" if bad else "all checks passed", f"({bad} failure(s))")
    raise SystemExit(1 if bad else 0)
