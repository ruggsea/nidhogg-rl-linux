#!/usr/bin/env python3
"""Tests for tools/trace_stalls.py.

The point of these tests is the distinction the reader depends on: a trace that never wrote the opponent
field must say "field absent", and a trace that wrote it and measured nothing must say "unknown". Those are
different claims and the tool must not blur them.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import trace_stalls as ts  # noqa: E402

BASE = 1796700000.0


def write(dirpath, events):
    p = os.path.join(dirpath, "hold_trace.jsonl")
    with open(p, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    return p


def stall_events(orange="absent", n=24, our=(1262.0, 1262.0), opp=None):
    """A stall: keys down, our x frozen (or moving by `our`), opponent positions per `opp`."""
    ev = []
    for i in range(n):
        e = {"ev": "sample", "ts": round(BASE + 0.18 * i, 2), "iid": 0, "tag": "g0i0r0",
             "keys": ["d", "Right"], "me_x": our[0], "drawn_xc": 168.4, "focus_ok": True, "room": 29}
        if orange != "absent":
            e["drawn_orange_xc"] = orange if orange is not None else None
        if opp is not None:
            e["drawn_orange_xc"] = opp[i]
        ev.append(e)
    return ev


class FieldPresence(unittest.TestCase):
    def test_a_trace_without_the_field_says_field_absent_not_unknown(self):
        d = tempfile.mkdtemp()
        out = ts.analyse(write(d, stall_events(orange="absent")))
        self.assertIn("ABSENT - this trace predates the field", out)
        self.assertIn("contact: n/a (field absent in this trace)", out)
        self.assertIn("opponent: n/a - no opponent sprite field in this trace", out)
        self.assertNotIn("contact: unknown", out)

    def test_a_trace_with_the_field_and_no_measurement_says_unknown(self):
        d = tempfile.mkdtemp()
        out = ts.analyse(write(d, stall_events(orange=None)))
        self.assertIn("PRESENT - contact is measurable", out)
        self.assertIn("contact: unknown - opponent not measured in this stall", out)
        self.assertIn("opponent: n/a - no opponent sprite measured during the stall", out)

    def test_a_measured_pair_gives_a_verdict_and_a_gap(self):
        d = tempfile.mkdtemp()
        out = ts.analyse(write(d, stall_events(orange=470.7)))
        self.assertIn("contact: no (closest 302.3 px)", out)
        self.assertIn("label: never-applied", out)


class Numbers(unittest.TestCase):
    def test_start_end_samples_and_duration(self):
        d = tempfile.mkdtemp()
        # 3 warm-up samples, then the stall occupies samples 4..24
        ev = [{"ev": "sample", "ts": BASE - 0.36, "tag": "g0i0r0", "keys": ["d"], "me_x": 1000.0},
              {"ev": "sample", "ts": BASE - 0.18, "tag": "g0i0r0", "keys": ["d"], "me_x": 1100.0},
              {"ev": "sample", "ts": BASE, "tag": "g0i0r0", "keys": ["d"], "me_x": 1200.0}]
        ev += stall_events(orange=470.7, n=21)
        out = ts.analyse(write(d, ev))
        self.assertIn("stall 1: samples 4..24 (21), duration 3.60 s", out)

    def test_our_movement_is_travel_and_net(self):
        d = tempfile.mkdtemp()
        # it walks 38 px, then freezes for 22 samples: the stall is the frozen part, and the travel
        # across it is our movement over the stall
        ours = [1262.0, 1262.0] + [1300.0] * 22
        ev = []
        for i, x in enumerate(ours):
            ev.append({"ev": "sample", "ts": round(BASE + 0.18 * i, 2), "tag": "g", "keys": ["d"],
                       "me_x": x, "drawn_xc": 168.4, "drawn_orange_xc": 470.7})
        out = ts.analyse(write(d, ev))
        self.assertIn("our x: travel 0.0 px, net 0.0 px (1300.0 -> 1300.0)", out)
        self.assertIn("22)", out)

    def test_opponent_movement_over_the_stall(self):
        d = tempfile.mkdtemp()
        opp = [470.7 + 10 * (i % 2) for i in range(24)]      # +-10 px, so travel is positive
        out = ts.analyse(write(d, stall_events(orange="present", opp=opp)))
        self.assertIn("opponent sprite: travel", out)
        self.assertIn("measured on 24 of 24 samples", out)

    def test_no_stall_window_says_so_and_counts_zero(self):
        d = tempfile.mkdtemp()
        ev = [{"ev": "sample", "ts": round(BASE + 0.18 * i, 2), "tag": "g", "keys": ["d"],
               "me_x": 1000.0 + i, "drawn_xc": 1.0, "drawn_orange_xc": 2.0} for i in range(25)]
        out = ts.analyse(write(d, ev))
        self.assertIn("no stall", out)
        self.assertIn("0 stall(s) in 1 window(s)", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
