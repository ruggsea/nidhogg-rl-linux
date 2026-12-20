"""Offline only. Set S1_TRIALS and S3_CLIPS to the two saved data directories."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import unittest

import numpy as np

from league import fsm, s1_analyze as sa
from tools.offline_reader import Reader, Arrow


def change(row, *, delta=0, marker=None):
    z = row.copy()
    z[sa.ID] += delta
    if marker is not None:
        z[1] = marker
    return z


def xy(row):
    return tuple(row.view('<f4')[sa.X:sa.Y+1])


def feed(reader, t, pair, sources=(0, 1)):
    return reader.step(t, tuple(None if z is None else z.tobytes() for z in pair), sources)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = sorted(Path(os.environ['S1_TRIALS']).glob('*.npz'))
        with np.load(cls.trials[0]) as z:
            cls.a, cls.moved = z['raw'][[0, 10]]

    def start(self):
        r = Reader()
        for t in (0, 1):
            feed(r, t, self.a)
        self.assertEqual(r.xy, list(map(xy, self.a)))
        return r

    def test_saved_first_then_simulated(self):
        observed, missing, simulated = [], [], []
        controls = deaths = unknown = changed = 0
        self.assertEqual(len(self.trials), 30)
        for path in self.trials:
            r = Reader()
            with np.load(path) as z:
                self.assertTrue(z['valid'].all())
                raw, times = z['raw'], z['t']
            self.assertEqual(len(raw), len(times))
            history = []
            for t, pair in zip(times, raw):
                feed(r, t, pair)
                history.append((tuple(r.deaths), tuple(r.xy)))
            # Score only after the entire unmodified stream has been consumed.
            trial = json.loads(path.with_suffix('.json').read_text())
            tag = trial['tag']
            unknown += sum(r.uncertain)
            if trial.get('kind') == 'free':
                controls += 1
                self.assertFalse(trial['kill_seen_on_screen'])
                self.assertEqual(r.deaths, [0, 0])
                for (_, got), pair in zip(history[1:], raw[1:]):
                    self.assertEqual(got, tuple(map(xy, pair)))
                continue
            self.assertTrue(trial['killed'])
            s = trial['vic'] - 1
            expected = [int(s == j) for j in range(2)]
            self.assertEqual(r.deaths, expected, tag)
            deaths += 1
            j = int(np.flatnonzero(raw[:, s, 1] == 0)[0])
            changed += int(all(raw[j, s, k] != raw[0, s, k] for k in (sa.ID, sa.TYP)))
            self.assertEqual(history[j][0], (0, 0))
            self.assertEqual(history[j+1][0], tuple(expected))
            self.assertEqual(r.xy[1-s], xy(raw[-1, 1-s]))
            if r.xy[s] is not None:
                observed.append(tag)
                k = next(i for i in range(j, len(raw)) if history[i][1][s] is not None)
                self.assertEqual(r.xy[s], xy(raw[-1, s]))
                self.assertEqual(history[k][1], tuple(map(xy, raw[k])))
                self.assertEqual(r.ids[s], raw[k, s, sa.ID])
                self.assertNotEqual(r.ids[s], raw[0, s, sa.ID])
                self.assertEqual(raw[k-1, s, sa.ID], raw[k, s, sa.ID])
                self.assertTrue((raw[k-1:k+1, s, 1] == fsm.LIVE_DW1).all())
                print('observed', tag, 'death', j+1, 'accepted', k)
            else:
                missing.append(tag)
                self.assertFalse((raw[j:, s, 1] == fsm.LIVE_DW1).any())
            # Build the extension only from missing positions and read bytes.
            if None in r.xy:
                for n in (1, 2):
                    ret = [change(raw[n-1, i], delta=1000000) if p is None else raw[-1, i]
                           for i, p in enumerate(r.xy)]
                    feed(r, times[-1]+n, ret, (2, 3))
                    self.assertEqual(r.deaths, expected)
                    self.assertEqual(r.xy[s], None if n == 1 else xy(ret[s]))
                self.assertEqual(r.xy, list(map(xy, ret)))
                self.assertEqual(r.ids, [z[sa.ID] for z in ret])
                simulated.append(tag)
        print('victims', deaths, 'overwritten', changed, 'controls', controls,
              'death unknown', unknown, 'position unknown', len(missing), 'simulated', len(simulated))
        self.assertEqual((deaths, changed, controls, unknown), (20, 12, 10, 0))
        self.assertEqual(observed, ['k00_p2', 'k13_p1'])
        self.assertEqual(len(missing), 18)
        self.assertEqual(simulated, missing)

    def test_dead_decoy_and_unexplained_live_change(self):
        for s in (0, 1):
            a = self.a[s]
            b = change(a, delta=1000000)
            for gap in ([], [None]):
                r = self.start()
                seq = gap + [change(b, marker=0), a, b, b, a]
                for t, z in enumerate(seq, 2):
                    pair = list(self.a)
                    pair[s] = z
                    feed(r, t, pair)
                    self.assertEqual(r.deaths, [0, 0])
                    self.assertEqual(r.ids[s], a[sa.ID])
                    self.assertEqual(r.xy[s], xy(a) if z is a else None)
                    self.assertEqual(r.uncertain[s], z is not a)

    def test_retired_id_and_fresh_reads(self):
        for s in (0, 1):
            r = self.start()
            a = self.a[s]
            b = change(self.moved[s], delta=1000000)
            for t, z in enumerate([change(a, marker=0), b, b, a, b], 2):
                pair = list(self.a)
                pair[s] = z
                feed(r, t, pair)
                self.assertEqual(r.deaths[s], int(t >= 3))
                self.assertEqual(r.xy[s], xy(b) if t in (4, 6) else None)
                self.assertEqual(r.ids[s], (a if t < 4 else b)[sa.ID])
                if t == 3:
                    with self.assertRaises(ValueError):
                        feed(r, t, pair)
                    self.assertIsNone(r.xy[s])

    def test_gaps_and_stationary(self):
        for length in (1, 19, 90):
            r = self.start()
            calls = []
            for n in range(1, length+1):
                feed(r, n+1, (None, self.a[1]))
                if r.retry[0]:
                    calls.append(n)
                self.assertEqual(r.xy, [None, xy(self.a[1])])
                self.assertEqual(r.uncertain, [True, False])
                self.assertEqual(r.ids, self.a[:, sa.ID].tolist())
            self.assertEqual(calls, [20, 45, 75] if length == 90 else [])
            feed(r, length+2, self.a, (2, 3))
            self.assertEqual(r.xy, list(map(xy, self.a)))
            self.assertEqual(r.deaths, [0, 0])

    def test_no_corroboration(self):
        for suspect in (np.zeros_like(self.a[0]), change(self.a[0], marker=0)):
            r = self.start()
            for t in (2, 3):
                feed(r, t, (suspect, self.a[1]))
                self.assertEqual(r.deaths, [0, 0])
                self.assertTrue(r.uncertain[0])
            feed(r, 4, self.a)
            self.assertEqual(r.xy, list(map(xy, self.a)))

    def destroy_both(self, r, t):
        dead = np.array([change(a, marker=0) for a in self.a])
        feed(r, t, dead)
        dead[:, sa.ID] += 100000
        dead[:, sa.TYP] = 0
        feed(r, t+1, dead)
        self.assertEqual(r.deaths, [1, 1])
        self.assertEqual(r.uncertain, [False, False])
        self.assertEqual(r.xy, [None, None])

    def test_mutual_stagger_and_duplicate_ids(self):
        for delay in (0, 1, 19):
            r = self.start()
            self.destroy_both(r, 2)
            b = [change(a, delta=1000000) for a in self.moved]
            duplicate = b[1].copy()
            duplicate[sa.ID] = b[0][sa.ID]
            for t in (4, 5):
                feed(r, t, (b[0], duplicate))
                self.assertEqual(r.xy, [None, None])
            for n in range(delay+2):
                feed(r, 6+n, (b[0], None if n < delay else b[1]))
                self.assertEqual(r.xy, [xy(b[0]) if n else None, xy(b[1]) if n > delay else None])
                self.assertEqual(r.deaths, [1, 1])
            feed(r, 9+delay, b[::-1])
            self.assertEqual(r.xy, [None, None])
            self.assertEqual(r.ids, [z[sa.ID] for z in b])

    def test_gaps_break_candidate_streak_and_lookup_cannot_kill(self):
        r = self.start()
        dead = [change(a, marker=0) for a in self.a]
        b = [change(a, delta=1000000) for a in self.a]
        for t in (2, 3):
            feed(r, t, dead, (8, 9))
            self.assertEqual(r.deaths, [0, 0])
        feed(r, 4, self.a)
        self.destroy_both(r, 5)
        bad = np.array(b)
        bad.view('<f4')[:, sa.X] = 2001
        for t, pair in enumerate([b, (None, None), b, bad, b, b[::-1], b, b], 7):
            feed(r, t, pair)
            self.assertEqual(r.deaths, [1, 1])
            self.assertEqual(r.xy, list(map(xy, b)) if t == 14 else [None, None])


# Manual scoring points from cdc4085. Sign = screen direction, magnitude = owner slot.
CROSSINGS = {60: [(805, 1, -2)], 70: [(772, 2, 2)],
             80: [(431, -1, -1), (1164, -1, -1), (1265, -1, -1)],
             90: [(1230, 2, -1)], 100: [(1031, -2, -2)]}


class Pixels(unittest.TestCase):
    def test_saved_and_mirrored(self):
        root = Path(os.environ['S3_CLIPS'])
        for ep, crossings in CROSSINGS.items():
            path = root / f'{ep:06d}.mp4'
            meta = json.loads(path.with_suffix('.json').read_text())
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), meta['video_sha256'])
            data = subprocess.check_output(['ffmpeg', '-v', 'error', '-threads', '1', '-i', str(path),
                                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
            frames = np.frombuffer(data, np.uint8).reshape(-1, 200, 320, 3)
            self.assertEqual(len(frames), len(meta['frame_rel_t_s']))
            for sign in (1, -1):
                video = frames[:, :, ::sign]
                arrow = Arrow(video[4])
                outputs = [arrow.step(t, frame) for t, frame in zip(meta['frame_rel_t_s'][5:], video[5:])]
                self.assertEqual(arrow.yellow_dir, sign * meta['dir_of']['1'])
                for w, before, after in crossings:
                    for i, label in ((w-12, before), (w+54, after)):
                        self.assertEqual(outputs[i-5], (abs(label), sign * np.sign(label)), (ep, i, sign))
            if ep == 60:
                self.check_conflicts(frames)
                self.check_conflicts(frames[:, :, ::-1], -1)

    def check_conflicts(self, frames, sign=1):
        arrow = Arrow(frames[4])
        y, o = frames[793], frames[859]
        left, right = (o, y) if sign == 1 else (y, o)
        conflict = np.concatenate((left[:, :160], right[:, 160:]), axis=1)
        unknown = (0, 0)
        for t, f in enumerate([y, y, None, o, o, y, conflict, conflict, y[:, ::-1], y[:, ::-1]]):
            self.assertEqual(arrow.step(t, f), {1: (1, sign), 4: (2, -sign)}.get(t, unknown))
        with self.assertRaises(ValueError):
            arrow.step(t, y)
        blank = np.zeros_like(y)
        no_spawn = Arrow(blank)
        for k in (0, 1):
            self.assertEqual(no_spawn.step(k, y), unknown)
        for k in (11, 12):
            self.assertEqual(arrow.step(k, blank), unknown)


if __name__ == '__main__':
    unittest.main()
