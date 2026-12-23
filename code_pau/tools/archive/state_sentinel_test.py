"""A dead x is not a position: `read_state_direct` must not hand the policy a 0.0.

Measured 2026-12-05T09:0xZ, run `20261205-065611` episode g6i0r2: the reader's own line read

    ACTOR-FALLBACK me=obj244 them=obj155 source=direct me_x=0.0 them_x=1058.0

while the spy's watch of the same record read 1361.47 px, and the window's two-reader guard then said

    g6i0r2: DISCARDED - the state and the probe disagreed for 10 s
            (state me_x=0.0 them_x=1058.0, probe our x=1361.46826171875, closest 303.47)

for three episodes in a row. The census fallback has always refused a dead x (`me["x"] <= 1.0`); the
pushed sample and the direct record read did not, so one channel's 0.0 both blinded the policy and got
the window discarded as a disagreement.

Runs without a game: `tools.fast_state` is stubbed at module level, and the census pair with it.

Run:  ~/nf-p/venv/bin/python3 tools/state_sentinel_test.py     (from ~/nf-p/code_pau)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as TW                                     # noqa: E402
from tools import fast_state as fs                         # noqa: E402


DEAD = {"me_id": 104283, "them_id": 104158, "src": "push",
        "me_x": 0.0, "me_y": 160.0, "them_x": 1058.0, "them_y": 192.0}
ALIVE = {"me_id": 104283, "them_id": 104158, "src": "push",
         "me_x": 1361.5, "me_y": 160.0, "them_x": 1058.0, "them_y": 192.0}
CENSUS = [{"id": 104283, "type": 155, "x": 1360.0, "y": 160.0, "addr": 0x1927c00},
          {"id": 104158, "type": 244, "x": 1058.0, "y": 192.0, "addr": 0x18e9800}]


class DeadSentinelIsNotAPosition(unittest.TestCase):
    def setUp(self):
        self._orig = (fs.read, fs.read_direct, TW._census_pair, TW._MEASURED_ACTOR)
        TW._MEASURED_ACTOR = {"id": 104283, "type": 155}
        TW._FS_DEAD_PRINTED = False
        self.addCleanup(self._restore)

    def _restore(self):
        fs.read, fs.read_direct, TW._census_pair, TW._MEASURED_ACTOR = self._orig

    def test_a_pushed_zero_falls_through_to_the_record_read(self):
        """The push says 0.0, the direct read has the position -> the position is returned."""
        fs.read = lambda iid=0: dict(DEAD)
        fs.read_direct = lambda iid=0: dict(ALIVE)
        TW._census_pair = lambda iid: (CENSUS[0], CENSUS[1], {"ids": []})
        d = TW.read_state_direct(0)
        self.assertIsNotNone(d)
        self.assertEqual(d["me_x"], 1361.5)

    def test_a_zero_from_both_channels_goes_to_the_census(self):
        """Both channels dead -> the census decides, and the census pair is ours."""
        fs.read = lambda iid=0: dict(DEAD)
        fs.read_direct = lambda iid=0: dict(DEAD)
        TW._census_pair = lambda iid: (CENSUS[0], CENSUS[1], {"ids": []})
        d = TW.read_state_direct(0)
        self.assertIsNotNone(d)
        self.assertEqual(d["me_x"], 1360.0)
        self.assertEqual(d["src"], "census")

    def test_a_census_zero_for_us_is_refused(self):
        """No channel alive: the census is the last word, and a dead census x is no position either."""
        fs.read = lambda iid=0: None
        fs.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: ({"id": 104283, "type": 155, "x": 0.0, "y": 160.0,
                                        "addr": 0x1927c00}, CENSUS[1], {"ids": []})
        self.assertIsNone(TW.read_state_direct(0))

    def test_a_live_pushed_sample_is_returned_unchanged(self):
        fs.read = lambda iid=0: dict(ALIVE)
        fs.read_direct = lambda iid=0: (_ for _ in ()).throw(AssertionError("must not be called"))
        TW._census_pair = lambda iid: (_ for _ in ()).throw(AssertionError("must not be called"))
        d = TW.read_state_direct(0)
        self.assertEqual((d["me_x"], d["src"]), (1361.5, "push"))

    def test_the_other_roles_zero_is_not_ours(self):
        """Our actor is the 244 record here and it is alive: a dead 155 opponent read must not trip it."""
        TW._MEASURED_ACTOR = {"id": 104158, "type": 244}
        swap = dict(DEAD, me_id=104158, them_id=104283, me_x=1058.0, them_x=0.0)
        fs.read = lambda iid=0: dict(swap)
        fs.read_direct = lambda iid=0: (_ for _ in ()).throw(AssertionError("must not be called"))
        TW._census_pair = lambda iid: (_ for _ in ()).throw(AssertionError("must not be called"))
        d = TW.read_state_direct(0)
        self.assertIsNotNone(d)
        self.assertEqual(d["me_x"], 1058.0)

    def test_the_helper_matches_the_travel_sentinel_rule(self):
        for v, dead in ((0.0, True), (None, True), (1.0, True), (-0.5, True), (5.1, False),
                        (1361.5, False), ("x", True)):
            self.assertIs(TW._dead_x(v), dead, repr(v))


if __name__ == "__main__":
    unittest.main(verbosity=2)
