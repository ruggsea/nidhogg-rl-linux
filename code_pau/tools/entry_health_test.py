#!/usr/bin/env python3
"""Unit test for the entry-health gate (tools/entry_health.py). No game, no display.

nidlinux / nidstate are stubbed before entry_health is imported, so this runs anywhere:
    python3 -m unittest code_pau.tools.entry_health_test
    python3 tools/entry_health_test.py
Exit 0 = all pass. The live end-to-end check is tools/entry_swap_check.py (farm + game).
"""
import os
import sys
import types
import unittest

# Make `import entry_health` work no matter which directory unittest is started from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


_stub("nidlinux", _game_pid=lambda i: 1, stop_id=lambda i: None,
      start_ids=lambda ids, fresh=False: None, key=lambda i, k, hold=0.0: None)
_stub("nidstate", enter_match_v2=lambda i, verbose=True: True,
      _fighters_visible=lambda i, name="": True, _wall_x=lambda i, name="": None,
      frame=lambda i, name="": None, _mask=lambda a, which: a,
      on_ready_screen=lambda i: True, enter_ready=lambda i, tries=8, wait=1.0: True)

import entry_health as eh  # noqa: E402


class FakeTime:
    """time() advances 1 s per call and sleep() is free, so the 20 s poll is instant."""

    def __init__(self):
        self.t = 0.0

    def time(self):
        self.t += 1.0
        return self.t

    def sleep(self, _s):
        pass


class StuckSig(unittest.TestCase):
    def test_stuck(self):
        self.assertTrue(eh.stuck_sig({"fv": False, "wall": None, "yel": 0}))

    def test_live(self):
        self.assertFalse(eh.stuck_sig({"fv": True, "wall": None, "yel": 2980}))

    def test_ready_wall(self):
        self.assertFalse(eh.stuck_sig({"fv": True, "wall": 319.5, "yel": 984}))

    def test_yellow_only_is_not_stuck(self):
        self.assertFalse(eh.stuck_sig({"fv": False, "wall": None, "yel": 5}))


class EnsureEntry(unittest.TestCase):
    """ensure_entry under the ONE STUCK RULE (entry_health.stuck).

    An entry is a fresh decision point: the rule's memory is cleared between tests, the direct read
    is stubbed (never the real game), and the wake step is stubbed so no key is pressed. Snapshots
    are keyed by tag, not popped from a list, so the assertions do not depend on call order.
    """

    def setUp(self):
        eh._STUCK_MEM.clear()        # per-instance memory must not leak between cases
        eh.time = FakeTime()
        self.calls = []
        self.xy = (100.0, 200.0)
        # A RELAUNCH THAT WORKS RETURNS TRUE (7d0591c). The stub used to return None (append's
        # value), which the code reads as "no game pid -> this instance failed" and returns False,
        # so three tests here were red for hours while the rig ran. The falsy case has its own test.
        eh.relaunch = lambda iid=0: (self.calls.append("relaunch"), True)[1]
        eh.settle_ready = lambda iid=0, max_loops=12: {}
        eh.read_xy = lambda iid=0: self.xy
        eh.drivable_now = staticmethod(lambda iid=0: True)     # wake step becomes a no-op

    def _stub(self, entered=True, **by_tag):
        by_tag.setdefault("default", {"fv": False, "wall": None, "yel": 0})
        eh.snapshot = lambda tag, iid=0: by_tag.get(tag, by_tag["default"])
        eh.ns.enter_match_v2 = lambda i, verbose=True: self.calls.append("enter") or entered

    def _make_stuck(self):
        """Seed the rule's memory: the same read, 120 s ago, no arena room -> verdict 'stuck'."""
        eh._STUCK_MEM[0] = ((None, self.xy), eh.time.time() - 120.0)

    def test_first_empty_look_does_not_relaunch(self):
        """THE NIGHT'S BUG: one empty look is not a verdict. It enters; the retry (a failed entry)
        is the only relaunch, and it is not charged to the stuck rule."""
        self._stub(entered=False)
        self.assertFalse(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter", "relaunch", "enter"])

    def test_relaunch_that_yields_no_pid_is_false_and_does_not_retry(self):
        """7d0591c: a failed INSTANCE is not a dead run. relaunch() False -> ensure_entry False with
        no second enter attempt into the same dead instance."""
        self._make_stuck()
        self._stub(entered=False)
        eh.relaunch = lambda iid=0: (self.calls.append("relaunch"), False)[1]
        self.assertFalse(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["relaunch"])

    def test_live_arena_empty_floor_walks_not_relaunches(self):
        """87274fb: the floor gate is one read and the walk is the cheap answer. In run
        20261205-051642 a relaunch cost a game restart and 1 of 3 cap units, and the walk the branch
        refused then took 15.5 s."""
        self._stub(entered=True, default={"fv": False, "room": 29}, ee_after={"fv": True})
        eh.floor_report = lambda iid=0: (0, [160.0, 160.0], 2)
        self.assertTrue(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter"], "the empty floor must not relaunch")

    def test_stuck_memory_relaunches_then_enters(self):
        self._make_stuck()
        self._stub(entered=True, ee_after={"fv": True})
        self.assertTrue(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["relaunch", "enter"])

    def test_live_room_is_accepted(self):
        """The audition that mattered: enter_match_v2 succeeds and the final snapshot reads fv False
        in an arena room, which used to return False and relaunch a live match all night."""
        self._stub(entered=True, default={"fv": False, "wall": None, "yel": 0, "room": 29})
        self.assertTrue(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter"])

    def test_poll_accepts_late_spawn(self):
        self._stub(entered=False, ee_poll={"fv": True, "wall": None, "yel": 2980},
                   ee_after={"fv": True})
        self.assertTrue(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter"])

    def test_poll_accepts_live_room(self):
        self._stub(entered=False, ee_poll={"fv": False, "wall": None, "yel": 0, "room": 29},
                   ee_after={"fv": False, "room": 29})
        self.assertTrue(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter"])

    def test_gives_up_after_one_retry(self):
        self._make_stuck()
        self._stub(entered=False)
        self.assertFalse(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["relaunch", "enter", "relaunch", "enter"])

    def test_entered_but_no_fighters_is_false(self):
        self._stub(entered=True)
        self.assertFalse(eh.ensure_entry(0))
        self.assertEqual(self.calls, ["enter"])

    def test_non_arena_room_does_not_accept(self):
        """room 20 is rMatchStats, not an arena: the override must not swallow a real failure."""
        self._stub(entered=True, default={"fv": False, "wall": None, "yel": 0, "room": 20})
        self.assertFalse(eh.ensure_entry(0))


if __name__ == "__main__":
    unittest.main(verbosity=2)