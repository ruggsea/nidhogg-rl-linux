"""Synthetic dry run only. No game, display, input devices, or process memory."""
import argparse
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools import passive_observer as po


# Fixture map coordinates are fixed before generating either fighter track.
MAP = {28: ((600, 48), (800, 48), (600, 176))}
ORIGIN = (580, 32)
MARKS = ((20, 16), (220, 16), (20, 144))


def record(addr, rid, kind):
    raw = bytearray(512)
    struct.pack_into('<II', raw, 180, rid, kind)
    return addr, bytes(raw)


class Fixture:
    def __init__(self):
        self.now = 0
        self.cost = 100_000
        self.cores = 0.25
        self.tick = 10_000_000
        self.fault = None
        image = bytearray(320 * 200 * 3)
        for (x, y), colour in zip(MARKS, (b'\xff\0\0', b'\0\xff\0', b'\0\0\xff')):
            pixel = 3*(320*y+x)
            image[pixel:pixel+3] = colour
        self.rgb = bytes(image)
        self.one, self.two = record(4096, 125001, 155), record(8192, 125002, 244)

    def clock(self):
        return self.now

    def cpu(self):
        return int(self.now * self.cores)

    def locate(self, rgb, room):
        # Synthetic colour fiducials only. No detector for the real castle.
        self.now += self.cost
        marks = []
        for colour in (b'\xff\0\0', b'\0\xff\0', b'\0\0\xff'):
            start = rgb.find(colour)
            while start >= 0 and start % 3:
                start = rgb.find(colour, start+1)
            if start < 0:
                return None
            y, x = divmod(start//3, 320)
            marks.append((x, y))
        return marks

    def read(self, key, seq):
        self.now += self.cost
        values = {'state': (1, 28, True), 'state_end': (1, 28, True), 'frame': self.rgb,
                  'pin1': self.one, 'pin2': self.two, 'inputs': [0, 0],
                  'candidates': [self.two, record(12288, 125003, 244), self.one],
                  'decision': (seq//4, self.tick, [0, 0])}
        stamp, item = seq, values[key]
        if self.fault == key:
            stamp -= 1
        if self.fault == 'unsafe' and key == 'state':
            item = (1, 28, False)
        if self.fault == 'short' and key == 'frame':
            item = self.rgb[:-1]
        if self.fault == 'uncalibrated' and key == 'frame':
            item = self.rgb.replace(b'\xff\0\0', b'\0\0\0', 1)
        if self.fault == 'wipe' and key == 'frame':
            item = bytes(len(self.rgb))
        if self.fault == 'changed' and key == 'state_end':
            item = (1, 29, True)
        if self.fault == 'done' and key == 'state':
            item = (2, 28, False, 'complete')
        return stamp, item


def dry_run(out):
    f = Fixture()
    return po.observe(out, f, MAP, 10_000_000, fixture=True)


class Calibration(unittest.TestCase):
    def test_survey_and_blind_positions(self):
        source = Fixture()
        origin = po.calibrate(MAP, 28, source.locate(source.rgb, 28))
        self.assertEqual(origin, ORIGIN)
        # Blind boxes in pixels; neither calibration nor boxes use predictions.
        boxes = ((30, 114, 43, 128), (278, 102, 291, 128))
        self.assertEqual(po.verify(origin, boxes, ((616, 160), (863, 160))), (True, True))
        self.assertEqual(po.verify(origin, boxes, ((716, 160), (963, 160))), (False, False))
        self.assertEqual(po.verify(origin, (None, boxes[1]), ((716, 160), (863, 160))), (None, True))
        self.assertEqual(po.verify(None, boxes, ((616, 160), (863, 160))), (None, None))

    def test_missing_moved_or_misregistered_landmarks(self):
        self.assertIsNone(po.calibrate(MAP, 29, MARKS))
        for marks in ((), MARKS[:2], MARKS[:2]+((21, 144),), MARKS[::-1]):
            self.assertIsNone(po.calibrate(MAP, 28, marks))
        self.assertEqual(po.calibrate(MAP, 28, [(x+10, y) for x, y in MARKS]), (570, 32))


class Observer(unittest.TestCase):
    def setUp(self):
        self.source = Fixture()
        self.rows = []
        self.obs = po.Observer(self.source, MAP, 10_000_000, lambda row, rgb: self.rows.append(row))

    def tick(self, seq):
        self.source.now = seq*10**9//60
        self.obs.sample()

    def test_brackets_candidates_decisions_and_windows(self):
        for i in range(241):
            self.tick(i)
        self.assertEqual(sum('decision' in r for r in self.rows), 61)
        for row in self.rows:
            pairs = list(row['times'].values())
            self.assertTrue(all(b-a == self.source.cost for a, b in pairs))
            self.assertEqual(pairs, sorted(pairs))
            self.assertEqual(row['origin'], ORIGIN)
            self.assertEqual([c['id'] for c in row['candidates']], [125002, 125003, 125001])
            self.assertEqual(bytes.fromhex(row['pin2']['raw']), self.source.two[1])
        self.assertEqual(po.window(self.rows, 120), (0, 240))
        self.assertIsNone(po.window(self.rows, 119))
        self.assertIsNone(po.window(self.rows, 121))
        self.assertIsNone(po.window(self.rows[:33]+self.rows[34:], 120))

    def test_wipe_keeps_timing_but_never_carries_camera(self):
        for i in range(241):
            self.source.fault = 'wipe' if i == 120 else None
            self.tick(i)
        self.assertEqual(po.window(self.rows, 120), (0, 240))
        self.assertIsNone(self.rows[120]['origin'])
        self.assertEqual(self.rows[121]['origin'], ORIGIN)

    def test_loss_unsafe_and_skew_stop(self):
        for fault in ('frame', 'pin1', 'candidates', 'decision', 'short', 'unsafe', 'uncalibrated', 'changed'):
            with self.subTest(fault=fault):
                self.setUp()
                self.source.fault = fault
                with self.assertRaises(po.Stop):
                    self.tick(0)
                self.assertFalse(self.rows)
        self.setUp()
        self.source.cost = 3_000_000
        with self.assertRaisesRegex(po.Stop, 'deadline'):
            self.tick(0)
        self.setUp()
        self.tick(0)
        with self.assertRaisesRegex(po.Stop, 'drop'):
            self.tick(2)

    def test_overload_and_matched_boundary(self):
        with self.assertRaises(ValueError):
            po.Observer(self.source, MAP, 0, None)
        for i in range(601):
            self.source.tick = 11_000_000
            self.tick(i)
        self.setUp()
        self.source.tick = 11_000_001
        with self.assertRaisesRegex(po.Stop, 'p95'):
            for i in range(601):
                self.tick(i)
        self.assertGreaterEqual(len(self.rows), 599)
        self.setUp()
        self.source.cores = 1.01
        with self.assertRaisesRegex(po.Stop, 'cpu'):
            for i in range(62):
                self.tick(i)

    def test_bounds_and_write_stop(self):
        self.source.now = 300*10**9
        with self.assertRaisesRegex(po.Stop, 'time_limit'):
            self.obs.sample()
        self.setUp()
        self.obs.match = 2
        self.source.fault = 'done'
        with self.assertRaisesRegex(po.Stop, 'match_limit'):
            self.tick(0)
        self.setUp()
        self.source.read = lambda *a: (0, (3, 28, True))
        with self.assertRaisesRegex(po.Stop, 'match_limit'):
            self.obs.sample()
        self.setUp()
        with patch.object(self.obs, 'write', side_effect=OSError('full')):
            with self.assertRaisesRegex(po.Stop, 'write'):
                self.tick(0)

    def test_stop_latches_and_preserves_partial_evidence(self):
        self.source.fault = 'frame'
        with self.assertRaisesRegex(po.Stop, 'lost_sync'):
            self.tick(0)
        self.source.fault = None
        with self.assertRaisesRegex(po.Stop, 'lost_sync'):
            self.tick(0)
        self.assertEqual(self.obs.drops, 1)
        self.assertFalse(self.rows)
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'lost'
            self.source.fault = 'short'
            with self.assertRaisesRegex(po.Stop, 'short_frame'):
                po.observe(out, self.source, MAP, 10_000_000, fixture=True)
            self.assertEqual(json.loads((out/'stop.json').read_text())['drops'], 1)

    def test_fixture_files_and_fresh_only(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'new'
            dry_run(out)
            with self.assertRaises(FileExistsError):
                dry_run(out)
            self.assertEqual((out/'blind.rgb').stat().st_size, 241*320*200*3)
            rows = list(map(json.loads, (out/'trace.jsonl').read_text().splitlines()))
            self.assertEqual(po.window(rows, 120), (0, 240))
            self.assertEqual(json.loads((out/'stop.json').read_text())['reason'], 'fixture_end')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture-out', type=Path, required=True)
    print(dry_run(parser.parse_args().fixture_out))
