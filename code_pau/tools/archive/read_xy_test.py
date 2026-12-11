"""read_xy must say None when the direct read says None.

The verdict line `stuck verdict unknown (first look (0, (0.0, 0.0)))` was read as data for three failed
entries on 2026-12-03 before the supervisor asked what fed it: `read_xy` wrote
`TW.read_state_direct(iid) or {}` and pulled both x values out of the empty dict, so a direct read that
returned None - no census record and no pushed sample, i.e. no match on screen - came out as a live-looking
pair of zeros. Its own docstring already promised None. Separated from entry_health_test.py, which stubs
read_xy at module level and would make these cases test the stub.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as TW                                    # noqa: E402
from tools import entry_health as eh                      # noqa: E402


class ReadXyNone(unittest.TestCase):
    def setUp(self):
        self._orig = TW.read_state_direct
        self.addCleanup(lambda: setattr(TW, "read_state_direct", self._orig))

    def test_an_empty_direct_read_is_none_not_two_zeros(self):
        TW.read_state_direct = lambda iid: None
        self.assertIsNone(eh.read_xy(0))

    def test_a_real_read_is_the_pair(self):
        TW.read_state_direct = lambda iid: {"me_x": 1055.25, "them_x": 1112.5}
        self.assertEqual(eh.read_xy(0), (1055.2, 1112.5))

    def test_the_verdict_says_first_look_with_none(self):
        TW.read_state_direct = lambda iid: None
        # room 2 is the main menu - the room a fresh launch actually sits in when nothing has been
        # driven; room 29 is an arena and is "live" by rule 1 whatever the read says.
        v, why, prev = eh.stuck_verdict(2, None, None, 1000.0)
        self.assertEqual(v, "unknown")
        self.assertIn("first look", why)


if __name__ == "__main__":
    unittest.main(verbosity=2)
