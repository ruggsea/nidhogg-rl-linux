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


def _rec_buf(typ=155, spr=226, facing=1.0, x=500.0, y=192.0, size=None, at88=0):
    """The record buffer `fields_of` reads: `REC` bytes at `rec`, offsets absolute.

    Type word at 0xB8 and sprite at 0xBC (the fields the whole project uses: `p1_impact_probe`,
    `death_detector`, `nidlinux.type_of_record`). `at88` is the field this module used to call its
    type word: on a live round it reads 0 for real fighters (measured 2026-12-06T13:5xZ).
    """
    b = bytearray(size if size is not None else ident.REC)
    struct.pack_into("<I", b, 0x88, at88)
    struct.pack_into("<I", b, 0xB8, typ)
    struct.pack_into("<I", b, 0xBC, spr)
    struct.pack_into("<f", b, 0xD8, facing)
    struct.pack_into("<f", b, 0xEC, x)
    struct.pack_into("<f", b, 0xF0, y)
    return bytes(b)


class FakeGame:
    """n.memory_many + s.type_of_record + s.instances_of_type, all from dicts."""

    def __init__(self):
        self.bufs = {}            # rec -> the 0x80 bytes at rec+0x80
        self.types = {}           # rec -> object definition
        self.chains = {}          # type_ptr -> [{"rec":..., "id":...}]
        self.calls = {"type_of_record": 0, "instances_of_type": 0, "memory_many": 0,
                      "keydown": 0, "keyup": 0}
        self.reqs = []            # (address, size) of every read asked for
        self.xs = {}              # rec -> x, so a faked press can move one record
        self.moves = {}           # rec -> px added to x on every press (the controllable fighter)
        self.ids = {}             # rec -> the int at rec+0xB4 (the record's own id)
        self._real = (ident.n.memory_many, ident.s.type_of_record, ident.s.instances_of_type,
                      ident.s.read_x, ident.s.read_y, ident.n.spy_keydown, ident.n.spy_keyup,
                      ident.time, ident.n.memory)
        ident.n.memory = self.memory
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
         ident.time, ident.n.memory) = self._real

    def read_x(self, pid, rec):
        return self.xs.get(rec, 100.0 + (rec % 10))

    def spy_keydown(self, pid, key):
        self.calls["keydown"] += 1

    def spy_keyup(self, pid, key):
        self.calls["keyup"] += 1
        for rec, d in self.moves.items():          # only the record that answers 'd' moves
            self.xs[rec] = self.read_x(None, rec) + d

    def memory(self, pid, addr, size, path=None):
        """The 4-byte id read `pair_from_census` does at rec+0xB4."""
        self.calls.setdefault("memory", 0)
        self.calls["memory"] += 1
        for rec, rid in self.ids.items():
            if addr == rec + 0xB4 and size == 4:
                return struct.pack("<i", rid)
        return None

    def memory_many(self, pid, reqs, timeout=None):
        self.calls["memory_many"] += 1
        out = []
        for addr, size, _f in reqs:
            self.reqs.append((addr, size))
            out.append(self.bufs.get(addr))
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

    def test_a_type_word_out_of_range_fails(self):
        for typ in (0, 0x100000):
            self.g.bufs[0x1000] = _rec_buf(typ=typ)
            self.assertFalse(ident.plausible(1, 0x1000), f"typ {typ:#x} passed")

    def test_a_real_fighter_survives_a_zero_at_0x88(self):
        """MEASURED 2026-12-06T13:5xZ, a live round: three of five census fighters (ids 102833/155,
        103158/244, 102698/244) read 0 at 0x88 while their type word at 0xB8 was a real 155/244.
        The old `typ > 0x10000` test read 0x88 and dropped all three."""
        self.g.bufs[0x1000] = _rec_buf(typ=244, spr=659, x=975.0, y=160.0, at88=0)
        self.assertTrue(ident.plausible(1, 0x1000), ident.reject_reason(1, 0x1000))
        self.assertEqual(ident.fields_of(1, 0x1000)["typ"], 244)

    def test_an_animation_counter_out_of_range_fails(self):
        for spr in (0, 10000):
            self.g.bufs[0x1000] = _rec_buf(spr=spr)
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
        cases = [("0<typ<0x10000", _rec_buf(typ=0x100000)), ("0<spr<10000", _rec_buf(spr=0)),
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


class WholeRecordRead(unittest.TestCase):
    """`fields_of` reads the whole record, because the window read is the one that flaps.

    Measured on the live game (critic, 2026-12-06T03:50Z): the same candidate gave
    `plausible_instances` 0 and then 5 on two back-to-back calls while the 0x200 read came back
    complete 12 of 12. A short read must be refused, not unpacked: half a record of zeros passes
    `0<=x<=2200` and would put a fighter at x=0.0.
    """

    def setUp(self):
        self.g = FakeGame()

    def tearDown(self):
        self.g.close()

    def test_the_read_is_the_whole_record_at_its_own_address(self):
        self.g.bufs[0x1000] = _rec_buf(x=655.0, y=170.0)
        self.assertTrue(ident.plausible(1, 0x1000))
        self.assertEqual(self.g.reqs[0], (0x1000, ident.REC),
                         "the read must be REC bytes at rec, not a window above it")
        self.assertEqual(ident.fields_of(1, 0x1000)["x"], 655.0)

    def test_a_truncated_record_is_refused_not_unpacked(self):
        self.g.bufs[0x1000] = _rec_buf(size=0x100)
        self.assertIsNone(ident.fields_of(1, 0x1000))
        self.assertEqual(ident.reject_reason(1, 0x1000), "unreadable")


class Census(unittest.TestCase):
    """The census is the one place fighter records are collected, and it must not admit junk.

    `nidstate.find_fighters` handed two records at 64-bit host addresses to a live check whose "id"
    was a float re-read as u32 (1061486592 = 6.4). Critic 2026-12-06T05:2xZ.
    """

    def setUp(self):
        from tools import death_detector as dd
        from tools import p1_impact_probe as p1i
        self._real = (dd.find_player_candidates, p1i.fields, ident.n.ping)
        ident.n.ping = lambda pid: True

        def cands(pid, types=(155, 244)):
            return {t: [(0x190e200, 102639, 226),        # a real record
                        (0x7517486e0000, 1057964032, 518)]  # 64-bit junk, id out of range
                       if t == 155 else [] for t in types}
        dd.find_player_candidates = cands
        p1i.fields = lambda pid, addr: {"id": 0, "x": 1000.0, "y": 192.0, "addr": addr}

    def tearDown(self):
        from tools import death_detector as dd
        from tools import p1_impact_probe as p1i
        dd.find_player_candidates, p1i.fields, ident.n.ping = self._real

    def test_a_64_bit_address_and_an_out_of_range_id_are_not_census_records(self):
        got = ident.census(1, types=(155, 244))
        addrs = [r["addr"] for r in got]
        self.assertIn(0x190e200, addrs)
        self.assertNotIn(0x7517486e0000, addrs)


class Players(unittest.TestCase):
    """The pair from the engine's list, and WHICH chain is the players' decided by control."""

    def setUp(self):
        self.g = FakeGame()
        ident.forget()
        # ONE 155 AND ONE 244: a pair is cross-type (2026-12-06T18:2xZ); two of the same type is not
        # a match pair however plausible each record is.
        self.g.bufs[0x1000] = _rec_buf(typ=155)
        self.g.bufs[0x2000] = _rec_buf(typ=244, spr=659)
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
        self.g.bufs[0x3000] = _rec_buf(typ=244, spr=659)
        self.g.bufs[0x4000] = _rec_buf(typ=155)
        self.g.types[0x3000] = 0xBBBB00
        self.g.chains[0xBBBB00] = [{"rec": 0x3000, "id": 33}, {"rec": 0x4000, "id": 44}]
        self.g.moves = {0x3000: 30.0}          # only the second pair answers 'd'
        out, why = ident.players(7, [0x1000, 0x3000], fighter_ids={11, 22, 33, 44})
        self.assertEqual([p["id"] for p in out], [33, 44])
        self.assertEqual([p["role"] for p in out], ["me", "them"])
        self.assertIn("moved on 'd'", why)
        self.assertEqual(ident.TYPE_CACHE[7], 0xBBBB00)
        self.assertEqual(ident.PRESS_CACHE[7], 0x3000)

    def test_an_unreadable_x_is_refused_not_a_traceback(self):
        """Measured 2026-12-06T03:50Z: `press_pair` raised `TypeError: unsupported operand type(s)
        for -: 'NoneType' and 'float'` on the first pair `~/idjudge/census_breakdown.py` tried."""
        self.g.xs[0x1000] = None
        me, why = ident.press_pair(7, [{"rec": 0x1000, "id": 11}, {"rec": 0x2000, "id": 22}])
        self.assertIsNone(me)
        self.assertIn("x unreadable", why)
        self.assertEqual(self.g.calls["keydown"], 0, "a pair that cannot be read is not pressed")

    def test_a_pair_nobody_controls_is_refused(self):
        out, why = ident.players(7, [0x1000], fighter_ids={11, 22})
        self.assertEqual(out, [])
        self.assertIn("answered 'd'", why)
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
        self.g.bufs[0x3000] = _rec_buf(typ=244, spr=659)
        self.g.bufs[0x4000] = _rec_buf(typ=155)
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


class FieldsSayWhy(unittest.TestCase):
    """`fields_of_why`: a refusal names its cause instead of the old "no fields this attempt"."""

    def test_a_short_read_names_the_bytes_and_the_address(self):
        g = FakeGame()
        self.addCleanup(g.close)
        g.bufs[0x1E3600] = _rec_buf()[:64]
        f, why = ident.fields_of_why(1, 0x1E3600)
        self.assertIsNone(f)
        self.assertIn("short read 64/512", why)
        self.assertIn("0x1e3600", why)

    def test_a_missing_record_says_zero_bytes_not_nothing(self):
        g = FakeGame()
        self.addCleanup(g.close)
        f, why = ident.fields_of_why(1, 0x1E7200)
        self.assertIsNone(f)
        self.assertIn("0/512", why)

    def test_a_good_read_has_no_reason(self):
        g = FakeGame()
        self.addCleanup(g.close)
        g.bufs[0x1E9200] = _rec_buf(typ=244, x=1261.5)
        f, why = ident.fields_of_why(1, 0x1E9200)
        self.assertIsNone(why)
        self.assertEqual((f["typ"], f["x"]), (244, 1261.5))


class CrossTypeOnly(unittest.TestCase):
    """A pair is one 155 and one 244; two of the same type is not a match pair."""

    def test_two_of_the_same_type_is_not_a_pair(self):
        self.assertFalse(ident.cross_type(1, [{"rec": 0x10, "typ": 155}, {"rec": 0x20, "typ": 155}]))
        self.assertFalse(ident.cross_type(1, [{"rec": 0x10, "typ": 244}, {"rec": 0x20, "typ": 244}]))
        self.assertTrue(ident.cross_type(1, [{"rec": 0x10, "typ": 244}, {"rec": 0x20, "typ": 155}]))

    def test_a_same_type_instance_list_is_not_offered_as_a_pair(self):
        """Measured 2026-12-06T18:2xZ: the list held two 155s, was pressed, and moved neither."""
        g = FakeGame()
        self.addCleanup(g.close)
        for rec, typ in ((0x1E3600, 155), (0x1922800, 155), (0x1E7200, 244), (0x1921B00, 244)):
            g.bufs[rec] = _rec_buf(typ=typ)
            g.ids[rec] = 100000 + rec % 1000
            g.xs[rec] = 500.0
        g.types[0x1E3600] = 0x16E9200
        g.chains[0x16E9200] = [{"rec": 0x1E3600, "id": 100000}, {"rec": 0x1922800, "id": 100000}]
        g.moves[0x1E3600] = 13.0
        out, why = ident.players(1, [0x1E3600, 0x1922800, 0x1E7200, 0x1921B00],
                                fighter_ids={g.ids[r] for r in g.bufs})
        # the same-type list is refused; the census pairs are pressed instead
        self.assertIn("census pair", why)


class CensusPairFallback(unittest.TestCase):
    """When no instance list holds a cross-type pair, the census pairs are pressed, nearest x first."""

    def _game(self, mover_typ=155, mover_x=1565.5):
        g = FakeGame()
        self.addCleanup(g.close)
        recs = {0x1E3600: (155, 1565.5, 104980), 0x1922800: (155, 1066.0, 104712),
                0x1E7200: (244, 1261.5, 104893), 0x1F2E00: (244, 889.0, 104709)}
        for rec, (typ, x, rid) in recs.items():
            g.bufs[rec] = _rec_buf(typ=typ, x=x)
            g.ids[rec] = rid
            g.xs[rec] = x
            if typ == mover_typ and abs(x - mover_x) < 1.0:
                g.moves[rec] = 13.0
        return g, list(recs)

    def test_the_census_pair_that_answers_d_wins(self):
        g, seeds = self._game()
        out, why = ident.players(1, seeds, fighter_ids={g.ids[r] for r in seeds})
        self.assertEqual(len(out), 2)
        self.assertIn("census pair", why)
        recs = {w["rec"] for w in out}
        self.assertEqual(recs, {0x1E3600, 0x1E7200})     # our 155 and the nearest 244
        self.assertEqual(out[0]["rec"], 0x1E3600)         # the mover is 'me'
        self.assertEqual(out[0].get("role"), "me")

    def test_a_census_with_no_cross_type_pair_says_so(self):
        g = FakeGame()
        self.addCleanup(g.close)
        for rec in (0x1E3600, 0x1922800):
            g.bufs[rec] = _rec_buf(typ=155)
            g.ids[rec] = 104000 + rec % 100
            g.xs[rec] = 400.0
        out, why = ident.players(1, [0x1E3600, 0x1922800], fighter_ids={g.ids[0x1E3600], g.ids[0x1922800]})
        self.assertEqual(out, [])
        self.assertIn("no census pair answered", why)


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=2).result
    bad = len(r.failures) + len(r.errors)
    print("identity_test:", "FAIL" if bad else "all checks passed", f"({bad} failure(s))")
    raise SystemExit(1 if bad else 0)
