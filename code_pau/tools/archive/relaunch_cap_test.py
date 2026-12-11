"""Three consecutive relaunches without a live match, then stop.

Supervisor 2026-12-03T15:3xZ: 28 run directories and 0 rewards in one day, one cycle every seven minutes,
nobody watching each cycle. The counter is CONSECUTIVE relaunches without a live match; note_live clears
it. os._exit cannot be caught, so what is tested here is the counter and the predicate that guards it.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import entry_health as eh                      # noqa: E402


class RelaunchCap(unittest.TestCase):
    def setUp(self):
        eh._RELAUNCH_N.clear()
        self.addCleanup(eh._RELAUNCH_N.clear)

    def test_the_first_three_are_allowed(self):
        for _ in range(eh.RELAUNCH_CAP):
            self.assertFalse(eh.at_relaunch_cap(0))
            eh._RELAUNCH_N[0] = eh._RELAUNCH_N.get(0, 0) + 1
        self.assertEqual(eh.relaunch_count(0), eh.RELAUNCH_CAP)

    def test_the_fourth_is_refused(self):
        eh._RELAUNCH_N[0] = eh.RELAUNCH_CAP
        self.assertTrue(eh.at_relaunch_cap(0))

    def test_a_live_match_clears_the_chain(self):
        eh._RELAUNCH_N[0] = eh.RELAUNCH_CAP
        eh.note_live(0)
        self.assertEqual(eh.relaunch_count(0), 0)
        self.assertFalse(eh.at_relaunch_cap(0))

    def test_instances_are_counted_separately(self):
        eh._RELAUNCH_N[0] = eh.RELAUNCH_CAP
        self.assertFalse(eh.at_relaunch_cap(1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
