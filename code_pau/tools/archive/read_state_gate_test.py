"""The reader ruling of 2026-12-06T15:1xZ, clause by clause (critic, DECISIONS.md).

Three things were true at once and each one was measured on a real row:

* `read_state` preferred the direct read and, when that refused on an id mismatch, read the bridge file
  `/tmp/nid_state_{iid}.txt` - six floats, no ids - and returned it as the episode's positions. Cycle 6
  `g0i1r1`: armed me=105936@0x18e0600 at x=973, and the log printed `me_x=1261.6708984375` (= the
  previous pair 105189@1262). Fractional x is the file, not memory.
* `read_direct` had no id check at all, and the census (a different rule, not a second opinion) stood
  behind it, so a channel that mismatched was silently replaced and the row came out `invalid:not-live`.
* The only observable was the verdict, so a reader failure read as a fact about the fighter.

These tests use stubs only: no game, no memory, no display.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as TW                                    # noqa: E402
from tools import fast_state as FS                        # noqa: E402

MEASURED = {"type": 244, "id": 105936}


def push_sample(me_id, me_x=973.0, them_x=778.0, id_source="read"):
    return {"me_id": me_id, "them_id": 103820, "src": "push", "me_x": me_x, "me_y": 192.0,
            "them_x": them_x, "them_y": 192.0, "have154": 1, "have242": 1,
            "id_source": id_source}


class ReaderGate(unittest.TestCase):
    def setUp(self):
        self._orig = (FS.read, FS.read_direct, TW._census_pair, TW._MEASURED_ACTOR, FS.ensure)
        self.ensures = []
        FS.ensure = lambda iid=0, me_id=None, them_id=None, me_rec=None, log=print: self.ensures.append(
            (me_id, me_rec)) or True
        TW.reader_reset()

        def restore():
            FS.read, FS.read_direct = self._orig[0], self._orig[1]
            TW._census_pair, TW._MEASURED_ACTOR = self._orig[2], self._orig[3]
            FS.ensure = self._orig[4]
        self.addCleanup(restore)

    # --- clause (a): an id mismatch makes read_state return None, on every route ------------------

    def test_a_push_sample_with_another_id_is_refused_not_replaced(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: push_sample(105189)          # the previous pair's id
        FS.read_direct = lambda iid=0: push_sample(105189)
        TW._census_pair = lambda iid: (None, None, {})
        self.assertIsNone(TW.read_state(0))
        self.assertEqual(TW._READER["mismatch"], 2)
        self.assertEqual(TW._READER["census"], 0)

    def test_the_direct_route_is_id_checked_too(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: None
        FS.read_direct = lambda iid=0: push_sample(105189)
        TW._census_pair = lambda iid: (None, None, {})
        self.assertIsNone(TW.read_state(0))
        self.assertEqual(TW._READER["mismatch"], 1)

    def test_the_measured_id_is_accepted_and_counted(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: push_sample(105936)
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        d = TW.read_state(0)
        self.assertEqual(d["me_x"], 973.0)
        self.assertEqual((TW._READER["accepted"], TW._READER["src"]), (1, "push"))

    # --- clause (a), second half: the census only when no actor was measured ----------------------

    def test_the_census_answers_when_no_actor_was_measured(self):
        TW._MEASURED_ACTOR = None
        FS.read = lambda iid=0: None
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: ({"id": 104158, "x": 1050.0, "y": 192.0}, None, {"ids": []})
        d = TW.read_state(0)
        self.assertEqual(d["src"], "census")
        self.assertEqual(TW._READER["census"], 1)

    def test_a_census_answer_with_a_measured_actor_is_a_reader_row(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        TW._READER["census"] = 1
        self.assertTrue(TW.reader_bad())
        self.assertEqual(TW.row_validity({"consistent": True}, False, False, TW.reader_bad()),
                         "invalid:reader-id-mismatch")
        # and it is never counted as a verdict about the game
        self.assertNotEqual(TW.row_validity({"consistent": True}, False, False, True),
                            "invalid:not-live")

    # --- clause (b): the bridge file carries no positions ----------------------------------------

    def test_the_bridge_file_is_not_a_position_source(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: None
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        fd, path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w") as f:
            f.write("1239.0 192.0 1261.6708984375 192.0 1 1\n")
        self.addCleanup(os.unlink, path)
        orig = TW.TS.STATE
        TW.TS.STATE = path
        self.addCleanup(lambda: setattr(TW.TS, "STATE", orig))
        self.assertIsNone(TW.read_state(0))
        self.assertIsNone(TW.read_raw(0))

    # --- clause (c): the one observable ----------------------------------------------------------

    def test_the_reader_line_has_the_ruling_shape(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: push_sample(105936)
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        for _ in range(118):
            TW.read_state(0)
        line = TW.reader_line(0)
        self.assertRegex(line, r"^READER iid=0 measured_id=105936 src=push accepted=118/118 "
                               r"mismatch=0 census=0 wrong_id=0 unreadable=0$")

    # --- the id gate: a stale ARM is corrected, and refusals are counted by kind ------------------

    def test_a_stale_arm_is_corrected_once_and_the_samples_then_pass(self):
        """Measured 2026-12-06T18:2xZ, p2999602: 0 of 620 accepted, 1240 refusals, for one reason.

        The push route's me_id is the id the ARM was given (n.state carries no ids), so a disagreement
        with the press-named id says the arm is stale. The episode refused every sample for a whole
        window instead of re-arming once on the measured record's address.
        """
        TW._MEASURED_ACTOR = dict(MEASURED, rec=0x1915E00)
        FS.read = lambda iid=0: push_sample(102700, id_source="armed")
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        self.assertIsNone(TW.read_state(0))
        self.assertEqual(self.ensures, [(105936, 0x1915E00)])      # once, on the measured address
        self.assertEqual(TW._READER["wrong_id"], 1)
        FS.read = lambda iid=0: push_sample(105936, id_source="armed")   # the arm is right now
        d = TW.read_state(0)
        self.assertEqual(d["me_x"], 973.0)
        self.assertEqual(len(self.ensures), 1)                     # not one re-arm per sample
        self.assertEqual((TW._READER["accepted"], TW._READER["wrong_id"]), (1, 1))

    def test_an_unreadable_sample_is_counted_apart_from_a_wrong_id(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: None
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        TW.read_state(0)
        self.assertEqual((TW._READER["unreadable"], TW._READER["wrong_id"]), (1, 0))

    def test_a_whole_window_with_no_usable_sample_is_a_reader_row_not_a_verdict(self):
        TW._MEASURED_ACTOR = dict(MEASURED, rec=0x1915E00)
        FS.read = lambda iid=0: push_sample(102700, id_source="read")
        FS.read_direct = lambda iid=0: push_sample(102700, id_source="read")
        TW._census_pair = lambda iid: (None, None, {})
        for _ in range(20):
            TW.read_state(0)
        self.assertEqual(TW._READER["accepted"], 0)
        self.assertTrue(TW.reader_bad())
        ident = {"consistent": True}
        self.assertEqual(TW.row_validity(ident, False, False, TW.reader_bad()),
                         "invalid:reader-id-mismatch")

    def test_a_few_bad_samples_do_not_make_a_reader_row(self):
        TW._MEASURED_ACTOR = dict(MEASURED)
        FS.read = lambda iid=0: None
        FS.read_direct = lambda iid=0: None
        TW._census_pair = lambda iid: (None, None, {})
        for _ in range(5):
            TW.read_state(0)
        self.assertFalse(TW.reader_bad())


if __name__ == "__main__":
    unittest.main(verbosity=2)
