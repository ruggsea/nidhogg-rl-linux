"""The pushed state file: one sample per game tick, read in one open.

Runs without a game: it writes the same 128-byte file the spy publishes (nidlinux.STATE_FMT) and points
the module at it. The point of these cases is the arithmetic and the staleness rule, because the loop's
sample rate now depends on them (the census walk it replaces costs 1.4 s; measured 2026-12-03T10:5xZ).
"""
import os
import struct
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidlinux as n                                    # noqa: E402
from tools import fast_state as fs                      # noqa: E402


def _pack(pid, seq=1, tick=42, flags=None, p1=(100.0, 192.0), p2=(400.0, 160.0),
          p1_anim=3, p2_anim=5, score=29, magic=None, version=1):
    flags = int(n.FLAG_P1 | n.FLAG_P2 | n.FLAG_SCORE) if flags is None else flags
    buf = struct.pack(n.STATE_FMT, int(n.STATE_MAGIC if magic is None else magic), version,
                      seq, int(1e9), tick, flags,
                      p1[0], p1[1], 1.0, p1_anim,
                      p2[0], p2[1], -1.0, p2_anim,
                      score, 0, b"\0" * 56)
    assert len(buf) == n.STATE_SIZE, len(buf)
    open(f"/tmp/nid_state_{pid}", "wb").write(buf)


class FastState(unittest.TestCase):
    pid = os.getpid()

    def setUp(self):
        fs._ARM.clear()
        self.addCleanup(lambda: fs._ARM.clear())

    def tearDown(self):
        try:
            os.unlink(f"/tmp/nid_state_{self.pid}")
        except OSError:
            pass

    def _arm(self, **kw):
        _pack(self.pid, **kw)
        fs._ARM[0] = {"pid": self.pid, "ids": (102639, 102642),
                      "addrs": (0x190e200, 0x190e000), "tick_addr": 0x1234,
                      "seq": None, "last_new": time.time()}

    def test_read_returns_the_two_positions_and_our_roles(self):
        self._arm()
        d = fs.read(0)
        self.assertEqual((d["me_x"], d["me_y"]), (100.0, 192.0))
        self.assertEqual((d["them_x"], d["them_y"]), (400.0, 160.0))
        self.assertTrue(d["roles_set"])          # OUR record is p1: _roles must not swap again
        self.assertEqual(d["tick"], 42)
        self.assertEqual(d["room"], 29)          # the room travels in the score slot, as nidmem does

    def test_not_armed_reads_nothing(self):
        _pack(self.pid)
        self.assertIsNone(fs.read(0))

    def test_a_missing_file_reads_nothing(self):
        fs._ARM[0] = {"pid": self.pid, "ids": (1, 2), "addrs": (0, 0), "tick_addr": 0,
                      "seq": None, "last_new": time.time()}
        self.assertIsNone(fs.read(0))

    def test_flags_say_which_slots_are_valid(self):
        self._arm(flags=int(n.FLAG_P1 | n.FLAG_SCORE))
        d = fs.read(0)
        self.assertEqual(d["have242"], 1)        # our slot
        self.assertEqual(d["have154"], 0)        # the opponent's slot carries no position
        self.assertEqual(d["them_x"], 0.0)

    def test_a_short_file_is_refused(self):
        open(f"/tmp/nid_state_{self.pid}", "wb").write(b"\0" * 40)
        fs._ARM[0] = {"pid": self.pid, "ids": (1, 2), "addrs": (0, 0), "tick_addr": 0,
                      "seq": None, "last_new": time.time()}
        self.assertIsNone(fs.read(0))

    def test_a_foreign_magic_is_refused(self):
        self._arm(magic=0xDEADBEEF)
        self.assertIsNone(fs.read(0))

    def test_fresh_then_stale_on_the_same_seq(self):
        self._arm()
        self.assertFalse(fs.stale(0, 1.5))
        fs._ARM[0]["last_new"] = time.time() - 5.0
        self.assertTrue(fs.stale(0, 1.5))

    def test_a_new_seq_makes_it_fresh_again(self):
        self._arm()
        fs._ARM[0]["last_new"] = time.time() - 5.0
        self.assertTrue(fs.stale(0, 1.5))
        _pack(self.pid, seq=2)
        fs.read(0)
        self.assertFalse(fs.stale(0, 1.5))

    def test_armed_reports_the_id_it_was_armed_for(self):
        self._arm()
        self.assertTrue(fs.armed(0, 102639))
        self.assertFalse(fs.armed(0, 999999))
        self.assertTrue(fs.armed(0))
        self.assertFalse(fs.armed(7))




class PickPairAtTheLiveHeight(unittest.TestCase):
    """The spy's pair is the fighting pair, not the first record in a wide band (run 222200 armed
    me=102924/them=102921, two parked records at y=160 and y=160, against our actor 104002 at y=192)."""

    PARKED = [{"id": 102924, "type": 155, "x": 426.0, "y": 160.0},
              {"id": 102921, "type": 244, "x": 166.0, "y": 160.0},
              {"id": 103209, "type": 155, "x": 1112.0, "y": 99.0}]
    LIVE = [{"id": 104002, "type": 155, "x": 1108.0, "y": 192.0},
            {"id": 103999, "type": 244, "x": 1035.0, "y": 192.0}]

    def test_it_takes_the_live_pair_when_one_exists(self):
        me, them, why = fs.pick_pair(self.PARKED + self.LIVE)
        self.assertEqual(me["id"], 104002, why)
        self.assertEqual(them["id"], 103999, why)
        self.assertEqual((me["y"], them["y"]), (192.0, 192.0))

    def test_no_live_height_orders_by_height_instead_of_refusing(self):
        """The critic's rule: height orders, it never vetoes (2026-12-05: fresh ids at y=128, none at 192).

        Falsifier: with the pre-patch rule this returns (None, None, "no record within 24 px ...").
        """
        me, them, why = fs.pick_pair(self.PARKED)
        self.assertIsNotNone(me, why)
        self.assertIsNotNone(them, why)
        self.assertNotEqual(me["type"], them["type"], "the pair is still cross-type")
        self.assertIn("ordering by height", why)
        self.assertIn("press test", why)
        self.assertEqual(me["y"], 160.0, "the nearest to the live height wins")

    def test_an_empty_census_refuses(self):
        me, them, why = fs.pick_pair([])
        self.assertIsNone(me)
        self.assertIn("empty", why)

    def test_one_type_only_refuses(self):
        me, them, why = fs.pick_pair([{"id": 1, "type": 155, "x": 10.0, "y": 192.0},
                                      {"id": 2, "type": 155, "x": 20.0, "y": 192.0}])
        self.assertIsNone(me)
        self.assertIn("cross-type", why)

    def test_a_measured_id_outranks_the_height(self):
        me, them, why = fs.pick_pair(self.PARKED + self.LIVE, me_id=102924)
        self.assertEqual(me["id"], 102924)
        self.assertIn("press test", why)
        self.assertEqual(them["type"], 244, "the partner is still cross-type")


class XdotoolDeadline(unittest.TestCase):
    """A wedged X server must cost seconds, not the run (2026-12-03T11:38Z: 1 h 45 min on one
    `xdotool search` that never returned)."""

    def test_a_call_that_hangs_returns_none_at_the_deadline(self):
        import time as _t
        t0 = _t.time()
        r = n._xdo(["sleep", "30"], 0, timeout=0.4)
        self.assertIsNone(r)
        self.assertLess(_t.time() - t0, 5.0)

    def test_a_missing_binary_is_not_fatal(self):
        import unittest.mock as mock
        with mock.patch("subprocess.run", side_effect=FileNotFoundError):
            self.assertIsNone(n._xdo(["search"], 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
