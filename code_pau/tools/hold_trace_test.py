#!/usr/bin/env python3
"""Tests for tools/hold_trace.py - the classifier that names a stall from one traced run.

Each case plants the condition the trace exists to separate, so the labels are shown able to fire
rather than assumed. Run: python3 tools/hold_trace_test.py
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import hold_trace as ht  # noqa: E402


def samples(n, me_x=1238.0, keys=("d", "Right"), **kv):
    out = []
    for i in range(n):
        s = {"ts": 1000.0 + i, "me_x": me_x, "keys": list(keys),
             "focus_ok": True, "drawn_xc": 1112.0, "tag": "g0i0r0"}
        s.update(kv)
        out.append(s)
    return out


class Stalls(unittest.TestCase):
    def test_frozen_record_with_keys_down_is_one_stall(self):
        st = ht._stalls(samples(30))
        self.assertEqual(len(st), 1)
        self.assertEqual(len(st[0]), 30)

    def test_moving_record_is_not_a_stall(self):
        ss = samples(30)
        for i, s in enumerate(ss):
            s["me_x"] = 1238.0 + i
        self.assertEqual(ht._stalls(ss), [])

    def test_short_freeze_is_not_a_stall(self):
        self.assertEqual(ht._stalls(samples(ht.STALL_SAMPLES - 1)), [])

    def test_no_keys_is_not_a_stall(self):
        self.assertEqual(ht._stalls(samples(30, keys=())), [])


class Labels(unittest.TestCase):
    def setUp(self):
        self.stall = samples(30)

    def test_release_at_the_stall_start(self):
        rel = [{"ev": "release", "reason": "idle", "ts": 999.5}]
        self.assertEqual(ht.classify(self.stall, rel), "released:idle")

    def test_release_long_before_does_not_explain(self):
        rel = [{"ev": "release", "reason": "accept", "ts": 900.0}]
        self.assertNotEqual(ht.classify(self.stall, rel), "released:accept")

    def test_focus_lost(self):
        ss = samples(30)
        ss[5]["focus_ok"] = False
        self.assertEqual(ht.classify(ss, []), "focus")

    def test_attribution_record_frozen_sprite_moving(self):
        ss = samples(30)
        for i, s in enumerate(ss):
            s["drawn_xc"] = 1112.0 + 0.2 * i      # 6 px across the stall
        self.assertEqual(ht.classify(ss, []), "attribution")

    def test_never_applied_when_sprite_frozen_too(self):
        self.assertEqual(ht.classify(self.stall, []), "never-applied")

    def test_unexplained_without_sprite_measurements(self):
        for s in self.stall:
            s["drawn_xc"] = None
        self.assertEqual(ht.classify(self.stall, []), "unexplained")


class Writer(unittest.TestCase):
    def test_inert_when_tracing_is_off(self):
        d = tempfile.mkdtemp()
        old, ht.TRACE = ht.TRACE, False
        try:
            ht.event(d, ev="sample", me_x=1.0)
            self.assertFalse(os.path.exists(os.path.join(d, "hold_trace.jsonl")))
        finally:
            ht.TRACE = old

    def test_writes_one_json_line_when_on(self):
        d = tempfile.mkdtemp()
        old, ht.TRACE = ht.TRACE, True
        try:
            ht.event(d, ev="sample", me_x=1.0)
            p = os.path.join(d, "hold_trace.jsonl")
            self.assertTrue(os.path.exists(p))
            self.assertIn('"me_x": 1.0', open(p).read())
        finally:
            ht.TRACE = old

    def test_report_names_the_site(self):
        d = tempfile.mkdtemp()
        old, ht.TRACE = ht.TRACE, True
        try:
            for i in range(25):
                ht.event(d, ev="sample", me_x=1238.0, keys=["d", "Right"],
                         focus_ok=True, drawn_xc=1112.0, tag="g0i0r0", ts=1000.0 + i)
            ht.event(d, ev="release", reason="idle", ts=999.0, tag="g0i0r0")
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with redirect_stdout(buf):
                ht.report(d)
            out = buf.getvalue()
            self.assertIn("released:idle", out)
        finally:
            ht.TRACE = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
