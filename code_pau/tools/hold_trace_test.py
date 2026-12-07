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




class Fixture(unittest.TestCase):
    """The recorded fixture proves the validator runs with no trace on the box.

    Six hand-built episodes, one per label plus one that must NOT be called a stall:
      gA release `idle` 0.5 s before the freeze, sprite frozen      -> released:idle
      gB no release, focus lost at sample 5 of the stall            -> focus
      gC record frozen, drawn sprite travels 12 px                  -> attribution
      gD keys down, focus ok, sprite frozen, nothing released       -> never-applied
      gE the same freeze with no sprite grab at all                 -> unexplained
      gF x moves every sample, one `accept` release far before      -> no stall
    """

    PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "fixtures", "hold_trace_fixture.jsonl")

    def setUp(self):
        self.a = ht.analyse(ht.read(self.PATH))
        self.by = {e["tag"]: e for e in self.a["episodes"]}

    def test_every_label_fires_once(self):
        self.assertEqual(self.a["sites"], {"released:idle": 1, "focus": 1, "attribution": 1,
                                           "never-applied": 1, "unexplained": 1})

    def test_six_episodes_and_no_bad_lines(self):
        self.assertEqual(len(self.a["episodes"]), 6)
        self.assertEqual(self.a["bad_lines"], 0)
        self.assertEqual(self.a["samples"], 142)
        self.assertEqual(self.a["releases"], 2)

    def test_the_moving_episode_is_not_a_stall(self):
        self.assertEqual(self.by["gF"]["stalls"], [])

    def test_release_site_needs_to_be_near_the_freeze(self):
        self.assertEqual(self.by["gF"]["releases"], {"accept": 1})
        self.assertEqual(self.by["gA"]["stalls"][0]["label"], "released:idle")

    def test_focus_state_is_reported_at_the_freeze(self):
        it = self.by["gB"]["stalls"][0]
        self.assertEqual(it["focus_ok"], True)          # focused when x stopped changing
        self.assertEqual(it["focus_lost"], 1)           # and lost once inside the stall

    def test_attribution_reports_the_sprite_travel(self):
        it = self.by["gC"]["stalls"][0]
        self.assertEqual(it["drawn_span"], 12.0)
        self.assertEqual(it["drawn_first"], 1112.0)

    def test_unexplained_says_it_has_no_sprite(self):
        it = self.by["gE"]["stalls"][0]
        self.assertEqual(it["drawn_n"], 0)
        self.assertIsNone(it["drawn_span"])

    def test_render_prints_a_site_table(self):
        out = ht.render(self.a, self.PATH)
        self.assertIn("== stalls by site", out)
        self.assertIn("attribution            1", out)
        self.assertIn("released:idle          1", out)
        self.assertIn("released:non-arena     0", out)

    def test_report_accepts_a_file_and_a_directory(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(ht.report(self.PATH), 0)
        self.assertIn("released:idle", buf.getvalue())
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "hold_trace.jsonl"), "w") as f:
            f.write(open(self.PATH).read())
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(ht.report(d), 0)
        self.assertIn("attribution", buf.getvalue())

    def test_unparseable_lines_are_counted_not_swallowed(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "t.jsonl")
        with open(p, "w") as f:
            f.write('{"ev": "sample", "tag": "x", "ts": 1.0, "keys": [], "me_x": 1.0}\n')
            f.write("not json\n")
        a = ht.analyse(ht.read(p))
        self.assertEqual(a["bad_lines"], 1)


class Contact(unittest.TestCase):
    """`blocked-contact` exists because a frozen record with keys down has two causes the old labels mixed:
    the game ignoring a held key, and our fighter being in contact and unable to walk."""

    def test_two_sprites_touching_is_contact_not_a_key_fault(self):
        ss = samples(25)
        for s in ss:
            s["drawn_xc"], s["drawn_orange_xc"] = 1000.0, 1030.0     # 30 px apart: touching
        self.assertEqual(ht.classify(ss, []), "blocked-contact")

    def test_sprites_apart_keeps_the_key_fault_label(self):
        ss = samples(25)
        for s in ss:
            s["drawn_xc"], s["drawn_orange_xc"] = 1000.0, 1500.0     # 500 px apart
        self.assertEqual(ht.classify(ss, []), "never-applied")

    def test_no_orange_measurement_falls_back_to_the_old_labels(self):
        self.assertEqual(ht.classify(samples(25), []), "never-applied")

    def test_the_fixture_has_no_orange_so_no_contact_label(self):
        a = ht.analyse(ht.read(Fixture.PATH))
        self.assertNotIn("blocked-contact", a["sites"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
