"""Synthetic dry run only. No game, display, input devices, or process memory."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import struct
import tempfile
import time
import unittest
from unittest.mock import patch

from tools import passive_observer as po


# Fixture map coordinates are fixed before generating either fighter track.
MAP = po.FIXTURE_MAP
ORIGIN = (580, 32)
MARKS = ((20, 16), (220, 16), (20, 144))
# Separate test-only sighting at a known map edge. Not a castle measurement.
BOUNDARY = po.FIXTURE_EDGE


def record(addr, rid, kind):
    raw = bytearray(512)
    struct.pack_into('<II', raw, 180, rid, kind)
    return addr, bytes(raw)


class Fixture:
    def __init__(self):
        self.now = 0
        self.sequences = {}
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
        return po.fixture_marks(rgb)

    def read(self, key):
        seq = self.sequences.get(key, 0)
        self.sequences[key] = seq + 1
        self.now += self.cost
        values = {'state': (1, 28, True), 'state_end': (1, 28, True), 'frame': self.rgb,
                  'pin1': self.one, 'pin2': self.two, 'inputs': [0, 0],
                  'candidates': [self.two, record(12288, 125003, 244), self.one],
                  'decision': (seq, self.tick, [0, 0])}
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
        return po.Acquisition(stamp, self.now, 'monotonic_ns', item)


def dry_run(out):
    f = Fixture()
    return po.observe(out, f, MAP, 10_000_000, fixture=True, boundary=BOUNDARY)


class Calibration(unittest.TestCase):
    def test_survey_and_blind_positions(self):
        source = Fixture()
        origin = po.calibrate(MAP, 28, source.locate(source.rgb, 28), BOUNDARY)
        self.assertEqual(origin, ORIGIN)
        # Blind boxes in pixels; neither calibration nor boxes use predictions.
        boxes = ((30, 114, 43, 128), (278, 102, 291, 128))
        rows = []
        obs = po.Observer(source, MAP, 10_000_000, lambda r, rgb: rows.append(r),
                          boundary=BOUNDARY, clock=source.clock, cpu=source.cpu)
        for i in range(241):
            source.now = obs.start + i*po.NS//po.HZ
            obs.sample()
        self.assertEqual(po.verify(rows, boxes, ((616, 160), (863, 160)), center=120), (True, True))
        self.assertEqual(po.verify(rows, boxes, ((716, 160), (963, 160)), center=120), (False, False))
        self.assertEqual(po.verify(rows, (None, boxes[1]), ((716, 160), (863, 160)), center=120), (None, True))
        self.assertEqual(po.verify(origin, boxes, ((616, 160), (863, 160))), (None, None))
        self.assertEqual(po.verify(None, boxes, ((616, 160), (863, 160))), (None, None))

    def test_missing_moved_or_misregistered_landmarks(self):
        displaced = {28: tuple((x+100, y) for x, y in MAP[28])}
        self.assertIsNone(po.calibrate(displaced, 28, MARKS, BOUNDARY))
        self.assertIsNone(po.calibrate(MAP, 28, MARKS))
        self.assertIsNone(po.calibrate(MAP, 29, MARKS, BOUNDARY))
        self.assertIsNone(po.calibrate(MAP, 28, MARKS, {28: ((560, 0), 2, BOUNDARY[28][2])}))
        for marks in ((), MARKS[:2], MARKS[:2]+((21, 144),), MARKS[::-1]):
            self.assertIsNone(po.calibrate(MAP, 28, marks, BOUNDARY))
        self.assertEqual(po.calibrate(MAP, 28, [(x+10, y) for x, y in MARKS], BOUNDARY), (570, 32))


@unittest.skipUnless(os.environ.get('S3_CLIPS'), 'set S3_CLIPS for the real scenery check')
class Castle(unittest.TestCase):
    def test_floor_motion_is_relative_only(self):
        import numpy as np
        video = Path(os.environ['S3_CLIPS']) / '000100.mp4'
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        self.assertEqual(digest, json.loads(video.with_suffix('.json').read_text())['video_sha256'])
        # Only pixels below the platform. No memory, fighter tracks or game labels.
        buf = subprocess.check_output(['ffmpeg', '-v', 'error', '-threads', '1', '-i', str(video),
                                       '-vf', 'crop=320:20:0:170', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                      timeout=15)
        floor = np.frombuffer(buf, np.uint8).reshape(-1, 20, 320, 3).mean(axis=(1, 3))
        edges = [np.flatnonzero(np.diff(floor[k] >= 128)) for k in (1076, 1077, 1079, 1081)]
        print('relative floor edges only:', [x.tolist() for x in edges])
        for item in edges:
            self.assertEqual(len(item), 4)
            self.assertLessEqual(np.ptp(item-edges[0]), 1)
        self.assertTrue(np.all(edges[-1] > edges[0]))

    def test_pit_and_step_are_not_exact_ledge_anchors(self):
        import numpy as np
        video = Path(os.environ['S3_CLIPS']) / '000100.mp4'
        buf = subprocess.check_output(['ffmpeg', '-v', 'error', '-threads', '1', '-i', str(video),
                                       '-vf', "select='eq(n,1136)+eq(n,1143)+eq(n,1150)'",
                                       '-fps_mode', 'passthrough', '-f', 'rawvideo',
                                       '-pix_fmt', 'rgb24', '-'], timeout=15)
        frames = np.frombuffer(buf, np.uint8).reshape(3, 200, 320, 3).mean(axis=-1)

        def edges(profile):
            return (np.flatnonzero(np.diff(profile >= 128))+1).tolist()

        for frame in frames:
            _, left, right = edges(frame[170:190].mean(0))
            step, = edges(np.median(frame[100:124, 250:], axis=0))
            top, = edges(np.median(frame[:, 314:], axis=1))
            floor, = edges(np.median(frame[:, 153:175], axis=1))
            # Compare displacements, never fit an origin to these points.
            measured = (right-left, step+250-left, floor-top)
            self.assertEqual(measured, (28, 194, 32))
            self.assertNotEqual(measured, (728-704, 896-704, 160-128))


class Observer(unittest.TestCase):
    def setUp(self):
        self.source = Fixture()
        self.rows = []
        self.obs = po.Observer(self.source, MAP, 10_000_000, lambda row, rgb: self.rows.append(row),
                               boundary=BOUNDARY, clock=self.source.clock, cpu=self.source.cpu)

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

    def test_frame_rollback_and_each_source(self):
        for i in range(241):
            self.tick(i)
        rows = self.rows.copy()
        rows[124] = copy.deepcopy(rows[124])
        rows[124]['times'] = rows[120]['times']
        rows[124]['source'] = {name: (seq, rows[120]['source'][name][1])
                               for name, (seq, _) in rows[124]['source'].items()}
        self.assertEqual(rows[124]['source']['frame'][1] - rows[123]['source']['frame'][1], -50_000_000)
        self.assertIsNone(po.window(rows, 120))
        for name in po._schedule(124):
            with self.subTest(feed=name):
                row = self.rows[124]
                stamp = row['source'][name][1]
                for delta in (0, 1):
                    self.assertFalse(po._complete(row, 124, {name: stamp+delta}, self.obs.start))
                self.assertTrue(po._complete(row, 124, {name: stamp-1}, self.obs.start))

    def test_shifted_suffix_against_fixed_start(self):
        self.source.now = 17*po.NS
        obs = po.Observer(self.source, MAP, 10_000_000, lambda row, rgb: self.rows.append(row),
                          boundary=BOUNDARY, clock=self.source.clock, cpu=self.source.cpu)
        for i in range(241):
            self.source.now = obs.start + i*po.NS//po.HZ
            obs.sample()
        self.assertEqual(po.window(self.rows, 120), (0, 240))
        for row in self.rows[124:]:
            for key in ('deadline_ns', 'accepted_ns'):
                row[key] += po.NS
            row['times'] = {k: (a+po.NS, b+po.NS) for k, (a, b) in row['times'].items()}
            row['source'] = {k: (n, t+po.NS) for k, (n, t) in row['source'].items()}
        self.assertIsNone(po.window(self.rows, 120))
        for row in self.rows[124:]:
            row['start_ns'] += po.NS
        self.assertIsNone(po.window(self.rows, 120))

    def test_calibration_order_and_visible_landmarks(self):
        for i in range(241):
            self.tick(i)
        for fault in ('reversed', 'before', 'after', 'missing', 'none', 'empty', 'partial', 'origin'):
            with self.subTest(fault=fault):
                rows = self.rows.copy()
                r = rows[120] = copy.deepcopy(rows[120])
                times = r['times']
                if fault == 'reversed': times['calibration'] = times['calibration'][::-1]
                if fault == 'before': times['calibration'] = times['frame']
                if fault == 'after': times['calibration'] = times['pin1']
                if fault == 'missing': del r['marks']
                if fault == 'none': r['marks'] = None
                if fault == 'empty': r['marks'] = []
                if fault == 'partial': r['marks'] = MARKS[:2]
                if fault == 'origin': r['origin'] = None
                self.assertIsNone(po.window(rows, 120))

    def test_pairs_at_capture_and_scoring(self):
        for i in range(241):
            self.tick(i)
        for name in ('inputs', 'decision'):
            for pair in ([None, None], [0, None], [None, 0], [False, 0], [0, 0], [1, 0], [0, 2],
                         [0, 8], [9, 0], [0, 99], [99, 99], [-1, 0]):
                with self.subTest(feed=name, pair=pair):
                    valid = all(type(x) is int and 0 <= x <= 8 for x in pair)
                    rows = self.rows.copy()
                    row = rows[124] = copy.deepcopy(rows[124])
                    if name == 'inputs':
                        row[name] = pair
                    else:
                        row[name]['actions'] = pair
                    self.assertEqual(po.window(rows, 120), (0, 240) if valid else None)
                    src = Fixture()
                    read = src.read

                    def inject(key):
                        item = read(key)
                        if key != name:
                            return item
                        value = pair if key == 'inputs' else (0, src.tick, pair)
                        return item._replace(value=value)

                    src.read = inject
                    obs = po.Observer(src, MAP, 10_000_000, lambda *_: None,
                                      boundary=BOUNDARY, clock=src.clock, cpu=src.cpu)
                    if valid:
                        obs.sample()
                    else:
                        with self.assertRaises(po.Stop):
                            obs.sample()
                        self.assertEqual(obs.seq, 0)

    def test_schedule_not_inferred_from_received_fields(self):
        for i in range(241):
            self.tick(i)
        for name in ('pin1', 'decision', 'pin2', 'frame', 'state', 'state_end', 'inputs', 'candidates'):
            for where in ('all', 'times', 'source', 'payload'):
                with self.subTest(feed=name, missing=where):
                    rows = self.rows.copy()
                    row = rows[120] = copy.deepcopy(rows[120])
                    if where in ('all', 'payload'):
                        del row[name]
                    for field in ('times', 'source'):
                        if where in ('all', field):
                            del row[field][name]
                    self.assertIsNone(po.window(rows, 120))
        self.assertNotIn('decision', self.rows[121])
        self.assertEqual(po.window(self.rows, 120), (0, 240))
        self.rows[121]['decision'] = self.rows[120]['decision']
        self.assertIsNone(po.window(self.rows, 120))

    def test_omitted_and_delayed_delivery(self):
        for channel in ('pin1', 'pin2', 'inputs', 'decision', 'state', 'state_end', 'frame', 'candidates'):
            for mode in ('absent', 'late', 'within'):
                with self.subTest(feed=channel, mode=mode):
                    self.setUp()
                    read = self.source.read

                    def inject(name):
                        item = read(name)
                        if name == channel:
                            if mode == 'absent':
                                return None
                            self.source.now += 25_000_000 if mode == 'late' else 500_000
                        return item

                    self.source.read = inject
                    if mode == 'within':
                        self.tick(0)
                        row = self.rows[0]
                        self.assertEqual(row['times'][channel][1] - row['source'][channel][1], 500_000)
                    else:
                        with self.assertRaisesRegex(po.Stop, 'missing_feed|deadline'):
                            self.tick(0)
                        self.assertFalse(self.rows)

    def test_wipe_keeps_timing_but_never_carries_camera(self):
        for i in range(241):
            self.source.fault = 'wipe' if i == 120 else None
            self.tick(i)
        self.assertEqual(po.window(self.rows, 120), (0, 240))
        self.assertIsNone(self.rows[120]['origin'])
        self.assertEqual(self.rows[121]['origin'], ORIGIN)
        args = (((0, 0, 319, 199),)*2, ((616, 160), (863, 160)))
        self.assertEqual(po.verify(self.rows, *args, center=120), (None, None))
        self.assertEqual(po.verify(self.rows, *args, center=120, index=121), (True, True))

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

    def test_expired_source_with_new_sequence_and_skew(self):
        for channel in ('state', 'state_end', 'frame', 'pin1', 'pin2', 'inputs', 'decision', 'candidates'):
            for fault in ('cached', 'future', 'wall_clock'):
                with self.subTest(channel=channel, fault=fault):
                    self.setUp()
                    first = {}
                    original = self.source.read

                    def inject(name):
                        item = original(name)
                        first.setdefault(name, item)
                        if name != channel or not item.seq:
                            return item
                        if fault == 'cached':
                            return first[name]._replace(seq=item.seq)
                        if fault == 'future':
                            return item._replace(acquired_ns=item.acquired_ns+po.NS)
                        return item._replace(clock='realtime')

                    self.source.read = inject
                    with self.assertRaisesRegex(po.Stop, 'source_time'):
                        for n in range(5):
                            self.tick(n)

    def test_late_final_write_in_memory_and_serialized(self):
        saved = []

        def late(row, rgb):
            saved.append(json.dumps(row))
            self.rows.append(row)
            if row['seq'] == 240:
                self.source.now += 25_000_000

        self.obs.write = late
        with self.assertRaisesRegex(po.Stop, 'write_deadline'):
            for n in range(241):
                self.tick(n)
        self.assertEqual(self.obs.seq, 240)
        self.assertIsNone(po.window(self.rows, 120))
        self.assertIsNone(po.window(list(map(json.loads, saved)), 120))

    def test_interrupt_stalled_calls(self):
        for obj, method in (('source', 'read'), ('source', 'locate'), ('obs', 'write')):
            with self.subTest(method=method):
                self.setUp()
                start = time.monotonic()
                with patch.object(getattr(self, obj), method, side_effect=lambda *a: time.sleep(1)):
                    with self.assertRaisesRegex(po.Stop, 'wall_deadline'):
                        self.tick(0)
                self.assertLess(time.monotonic()-start, .5)
                self.assertEqual(self.obs.slowest['slow_phase'],
                                 {'read': 'state', 'locate': 'calibration', 'write': 'write'}[method])
                self.assertEqual(self.obs.seq, 0)
                self.assertFalse(self.rows)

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
        self.source.read = lambda *a: po.Acquisition(0, self.source.now, 'monotonic_ns', (3, 28, True))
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
            self.source = Fixture()
            self.source.fault = 'short'
            with self.assertRaisesRegex(po.Stop, 'short_frame'):
                po.observe(out, self.source, MAP, 10_000_000, fixture=True)
            self.assertEqual(json.loads((out/'stop.json').read_text())['drops'], 1)

    def test_scoring_requires_complete_window_and_integer_receipts(self):
        for i in range(241):
            self.tick(i)
        args = (((0, 0, 319, 199),)*2, ((616, 160), (863, 160)))
        unknown = (None, None)
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'receipt'
            dry_run(out)
            status = json.loads((out/'stop.json').read_text())
            for kind, rows in [('capture', self.rows), ('reload', po.validated_rows(out))]:
                row = rows[124]
                first, end = row['times']['state_end'][1], row['deadline_ns']
                original = row['accepted_ns']
                row['accepted_ns'] = end
                self.assertIsNone(po.window(rows, 120))
                self.assertEqual(po.verify(row, *args), unknown)
                for receipt in (first-1, first, end-1, end, end+1, float(first), True, None):
                    with self.subTest(kind=kind, receipt=receipt):
                        valid = type(receipt) is int and first <= receipt < end
                        row['accepted_ns'] = receipt
                        expected = (True, True) if valid else unknown
                        self.assertEqual(po.verify(rows, *args, center=120, index=124), expected)
                        self.assertEqual(po.verify(rows, *args, center=120), expected)
                        if kind == 'reload':
                            status['receipts'][124] = receipt
                            (out/'stop.json').write_text(json.dumps(status))
                            self.assertEqual(bool(po.validated_rows(out)), valid)
                del row['accepted_ns']
                self.assertEqual(po.verify(rows, *args, center=120), unknown)
                row['accepted_ns'] = original
                self.assertEqual(po.verify(row, *args), unknown)
                self.assertEqual(po.verify(rows, *args, center=119), unknown)
                self.assertEqual(po.verify(rows, *args, center=120, index=-1), unknown)
                self.assertEqual(po.verify(rows, *args, center=120), (True, True))

    def test_saved_camera_must_match_pixels_on_reload_and_scoring(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'camera'
            dry_run(out)
            trace = out/'trace.jsonl'
            original = trace.read_text()
            rows = po.validated_rows(out)
            self.assertEqual(po.window(rows, 120), (0, 240))
            good = rows[124]
            args = (((0, 0, 319, 199),)*2, ((616, 160), (863, 160)))
            self.assertEqual(po.verify(rows, *args, center=120, index=124), (True, True))
            for fault in ('origin+100', 'mark+37', 'joint', 'absent'):
                row = rows[124] = copy.deepcopy(good)
                if fault == 'origin+100':
                    row['origin'][0] += 100
                elif fault == 'mark+37':
                    row['marks'][0][0] += 37
                elif fault == 'joint':
                    row['origin'][0] -= 10
                    for p in row['marks']:
                        p[0] += 10
                else:
                    del row['marks']
                lines = original.splitlines()
                lines[124] = json.dumps(row)
                trace.write_text('\n'.join(lines))
                with self.subTest(fault=fault, check='reload'):
                    self.assertFalse(po.validated_rows(out))
                with self.subTest(fault=fault, check='window'):
                    self.assertIsNone(po.window(rows, 120))
                    self.assertEqual(po.verify(rows, *args, center=120, index=124), (None, None))
            trace.write_text(original)
            rows[124] = good
            with (out/'blind.rgb').open('r+b') as video:
                for x, y in MARKS:
                    pos = 124*po.RGB_SIZE + 3*(320*y+x)
                    video.seek(pos)
                    colour = video.read(3)
                    video.seek(pos)
                    video.write(b'\x44'*3)
                    video.flush()
                    with self.subTest(obscured=(x, y), check='reload'):
                        self.assertFalse(po.validated_rows(out))
                    with self.subTest(obscured=(x, y), check='window'):
                        self.assertIsNone(po.window(rows, 120))
                        self.assertEqual(po.verify(rows, *args, center=120, index=124), (None, None))
                    video.seek(pos)
                    video.write(colour)
            self.assertEqual(po.window(po.validated_rows(out), 120), (0, 240))
            # A genuine shift of all three pixels and their metadata remains valid.
            row = rows[124]
            row['origin'][0] -= 10
            for mark in row['marks']:
                mark[0] += 10
            with (out/'blind.rgb').open('r+b') as video:
                video.seek(124*po.RGB_SIZE)
                video.write(bytes(30) + self.source.rgb[:-30])
            lines = original.splitlines()
            lines[124] = json.dumps(row)
            trace.write_text('\n'.join(lines))
            self.assertEqual(po.window(po.validated_rows(out), 120), (0, 240))

    def test_fixture_files_and_fresh_only(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'new'
            dry_run(out)
            with self.assertRaises(FileExistsError):
                dry_run(out)
            self.assertEqual((out/'blind.rgb').stat().st_size, 241*320*200*3)
            rows = list(map(json.loads, (out/'trace.jsonl').read_text().splitlines()))
            self.assertIsNone(po.window(rows, 120))
            valid = po.validated_rows(out)
            self.assertEqual(po.window(valid, 120), (0, 240))
            valid[240]['source']['pin2'][1] = valid[239]['source']['pin2'][1]
            self.assertIsNone(po.window(valid, 120))
            self.assertEqual(json.loads((out/'stop.json').read_text())['reason'], 'fixture_end')
            rows[120].update(black=True, marks=None, origin=None)
            (out/'trace.jsonl').write_text('\n'.join(map(json.dumps, rows)))
            self.assertEqual(po.validated_rows(out), [])
            (out/'stop.json').write_text('{')
            self.assertEqual(po.validated_rows(out), [])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture-out', type=Path, required=True)
    print(dry_run(parser.parse_args().fixture_out))
