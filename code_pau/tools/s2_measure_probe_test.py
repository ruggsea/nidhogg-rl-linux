"""Offline unit tests for tools/s2_measure_probe.py helpers."""
import unittest
import numpy as np

from tools import s2_measure_probe as pr


class S2ProbeTest(unittest.TestCase):
    def test_due_jumps_uses_independent_side_timers(self):
        self.assertEqual(pr.due_jumps(2.0, 0.0, 1.5, interval=0.85), (True, False))
        self.assertEqual(pr.due_jumps(2.0, 1.2, 1.2, interval=0.85), (False, False))
        self.assertEqual(pr.due_jumps(2.0, 1.0, 1.1, interval=0.85), (True, True))

    def test_top55_pixels_counts_yellow_and_orange_only_in_rows_0_to_54(self):
        fr = np.zeros((200, 320, 3), dtype=np.uint8)
        fr[0:5, 10:13] = [245, 240, 30]
        fr[10:12, 20:25] = [240, 150, 60]
        fr[60:70, 0:320] = [245, 240, 30]
        self.assertEqual(pr.top55_pixels(fr), (15, 10))
        self.assertEqual(pr.top55_pixels(None), (0, 0))

    def test_update_owner_provenance_uses_only_single_slot_idchange(self):
        prev = {}
        o, src = pr.update_owner(prev, {1: 10, 2: 20}, 0, "unknown")
        self.assertEqual((o, src), (0, "unknown"))          # no HUD seed, first sighting
        o, src = pr.update_owner(prev, {1: 10, 2: 21}, o, src)
        self.assertEqual((o, src), (1, "idchange"))         # lose_sl died -> win_sl owned
        o, src = pr.update_owner(prev, {1: 11, 2: 22}, o, src)
        self.assertEqual((o, src), (0, "ambiguous"))        # both changed: unknown
        o, src = pr.update_owner(prev, {1: None, 2: 22}, o, src)
        self.assertEqual((o, src), (0, "ambiguous"))        # missing id does not seed/change
        self.assertEqual(prev, {1: 11, 2: 22})
        o2, src2 = pr.update_owner({}, {1: 30, 2: 40}, 0, "unknown")
        self.assertEqual((o2, src2), (0, "unknown"))

    def test_summarize_room_min_y_non_arrow_px_and_false_flips(self):
        samples = [
            {"arr_col": "yellow", "arr_dir": 1, "arrow_owner": 1, "arrow_owner_src": "idchange",
             "y": {"1": 120.0, "2": 192.0}, "px": {"yellow": 700, "orange": 0}},
            {"arr_col": "orange", "arr_dir": -1, "arrow_owner": 1, "arrow_owner_src": "idchange",
             "y": {"1": 140.0, "2": 115.0}, "px": {"yellow": 0, "orange": 50}},
            {"arr_col": None, "arr_dir": None, "arrow_owner": 0, "arrow_owner_src": "unknown",
             "y": {"1": None, "2": 150.0}, "px": {"yellow": 3, "orange": 4}},
            {"arr_col": "yellow", "arr_dir": 1, "arrow_owner": 1, "arrow_owner_src": "idchange",
             "y": {"1": 192.0, "2": 192.0}, "px": {"yellow": 900, "orange": 0}},
            {"arr_col": "yellow", "arr_dir": 1, "arrow_owner": 1, "arrow_owner_src": "idchange",
             "y": {"1": 192.0, "2": 192.0}, "px": {"yellow": 745, "orange": 160}},
            {"arr_col": "orange", "arr_dir": -1, "arrow_owner": 1, "arrow_owner_src": "unknown",
             "y": {"1": 160.0, "2": 160.0}, "px": {"yellow": 0, "orange": 745}},
        ]
        s = pr.summarize_room(30, samples)
        self.assertTrue(s["reached"])
        self.assertEqual(s["samples_n"], 6)
        self.assertEqual(s["min_y"], 115.0)
        self.assertEqual(s["min_y_by_slot"], {"1": 120.0, "2": 115.0})
        self.assertEqual(s["jump_samples_by_slot"], {"1": 2, "2": 1})
        self.assertEqual(s["max_arrow_top55"], 900)
        self.assertEqual(s["max_non_arrow_top55"], 160)
        self.assertEqual(s["max_arrow_extra_top55"], 155)
        self.assertEqual(s["arrow_baseline_px"], 745)
        self.assertEqual(s["same_colour_intrusion_n"], 1)
        self.assertEqual(s["same_colour_intrusion_ge150_n"], 1)
        self.assertEqual(s["owner_known_n"], 4)
        self.assertEqual(s["owner_source_n"], {"idchange": 4, "ambiguous": 0, "unknown": 2})
        self.assertEqual(s["owner_mismatch_n"], 1)
        self.assertEqual(s["false_flips"], 1)
        self.assertEqual(s["false_flips_new_ge400"], 0)
        self.assertEqual(s["old_threshold_px"], 150)
        self.assertEqual(s["new_threshold_px"], 400)
        self.assertEqual(s["old_arrow_detected_n"], 4)
        self.assertEqual(s["new_arrow_detected_n"], 5)
        self.assertEqual(s["max_non_arrow_new_top55"], 160)

    def test_summarize_reports_old_150_and_new_400_counts_side_by_side(self):
        samples = [
            {"arr_col": "yellow", "arrow_owner": 0, "arrow_owner_src": "unknown",
             "y": {"1": 192.0, "2": 192.0}, "px": {"yellow": 745, "orange": 450}},
            {"arr_col": "yellow", "arrow_owner": 0, "arrow_owner_src": "unknown",
             "y": {"1": 192.0, "2": 192.0}, "px": {"yellow": 745, "orange": 200}},
        ]
        s = pr.summarize_room(27, samples)
        self.assertEqual(s["false_flips"], 2)       # old >=150: both non-arrow 450 and 200
        self.assertEqual(s["false_flips_new_ge400"], 1)  # new >=400: only 450
        self.assertEqual(s["max_arrow_top55"], 745)
        self.assertEqual(s["max_non_arrow_top55"], 450)
        empty = pr.summarize_room(27, [])
        self.assertFalse(empty["reached"])
        self.assertIsNone(empty["min_y"])
        self.assertEqual(empty["max_non_arrow_top55"], 0)
        self.assertEqual(empty["min_y_by_slot"], {"1": None, "2": None})

if __name__ == "__main__":
    unittest.main()
