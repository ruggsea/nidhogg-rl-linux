"""Offline only. Set S1_TRIALS, S3_CLIPS and S3_RUN to the saved directories."""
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


def released(row):
    z = change(row, marker=0)
    z[28] = 0xffffffff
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
        observed, missing, simulated, withheld = [], [], [], []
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
            j = int(np.flatnonzero(raw[:, s, 1] == 0)[0])
            lost = all(raw[j, s, k] != raw[0, s, k] for k in (sa.ID, sa.TYP))
            changed += int(lost)
            expected = [int(not lost and s == i) for i in range(2)]
            self.assertEqual(r.deaths, expected, tag)
            self.assertEqual(r.uncertain[s], lost)
            deaths += r.deaths[s]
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
                    self.assertEqual(r.xy[s], None if n == 1 or lost else xy(ret[s]))
                if lost:
                    withheld.append(tag)
                    self.assertEqual(r.ids[s], raw[0, s, sa.ID])
                    self.assertTrue(r.uncertain[s])
                    continue
                self.assertEqual(r.xy, list(map(xy, ret)))
                self.assertEqual(r.ids, [z[sa.ID] for z in ret])
                simulated.append(tag)
        print('victims', deaths, 'overwritten', changed, 'controls', controls,
              'death unknown', unknown, 'position unknown', len(missing), 'simulated', len(simulated))
        print('simulated but withheld', withheld)
        self.assertEqual((deaths, changed, controls, unknown), (8, 12, 10, 12))
        self.assertEqual(observed, ['k00_p2', 'k13_p1'])
        self.assertEqual(len(missing), 18)
        self.assertEqual(len(simulated), 6)
        self.assertCountEqual(simulated + withheld, missing)

    def test_return_after_injected_gap(self):
        # Same missing interval in all 30 traces. Score against the original
        # bytes after the gap, never against a position from before it.
        recovered = unresolved = 0
        for path in self.trials:
            r = Reader()
            with np.load(path) as z:
                raw, times = z['raw'], z['t']
            for k, pair in enumerate(raw):
                feed(r, times[k], (None, None) if 111 <= k < 116 else pair)
                if 111 <= k < 116:
                    self.assertEqual(r.xy, [None, None])
            label = json.loads(path.with_suffix('.json').read_text())
            if label.get('kind') == 'free' or label['tag'] in ('k00_p2', 'k13_p1'):
                self.assertEqual(r.xy, list(map(xy, raw[-1])))
                self.assertEqual(r.ids, raw[-1, :, sa.ID].tolist())
                self.assertEqual(sum(r.deaths), int(bool(label.get('killed'))))
                recovered += 1
            else:
                self.assertIsNone(r.xy[label['vic']-1])
                unresolved += 1
        self.assertEqual((recovered, unresolved), (12, 18))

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
            for t, z in enumerate([released(a), b, b, a, b], 2):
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

    def test_overwrites_and_expiry(self):
        with np.load(self.trials[0].with_name('k09_p1.npz')) as z:
            bad = z['raw'][99, 1]
        with np.load(self.trials[0].with_name('k13_p1.npz')) as z:
            other = z['raw'][99, 1]
        for s in (0, 1):
            b = change(self.moved[s], delta=1000000)
            dead = released(self.a[s])
            cases = {'repeat': [bad, bad], 'distinct': [bad, other],
                     'gap': [bad] + [None]*90 + [bad], 'reuse': [bad, b, b],
                     'expired': [dead] + [None]*90 + [bad], 'source': [dead, other, bad],
                     'alias': [dead, self.a[1-s], bad],
                     'marker_only': [change(self.a[s], marker=0), bad]}
            for name, seq in cases.items():
                with self.subTest(slot=s+1, case=name):
                    r = self.start()
                    for n, z in enumerate(seq):
                        p, src = list(self.a), [0, 1]
                        p[s] = z
                        if name == 'source' and n == 1:
                            src[s] = 9
                        feed(r, n+2, p, src)
                        self.assertIsNone(r.xy[s])
                        self.assertTrue(r.uncertain[s])
                    feed(r, len(seq)+2, self.moved)
                    self.assertEqual((r.deaths, r.xy, r.ids, r.retired),
                                     ([0, 0], list(map(xy, self.moved)), self.a[:, sa.ID].tolist(), set()))

    def test_delayed_duplicate(self):
        with np.load(self.trials[0].with_name('k13_p1.npz')) as z:
            raw = z['raw']
        r = Reader()
        for t, pair in enumerate(raw[:102]):
            feed(r, t, pair)
        self.assertEqual(r.deaths, [0, 1])
        for t, n in enumerate([99, 99, 102, 103], 102):
            feed(r, t, raw[n])
        self.assertEqual((r.deaths, r.ids, r.xy),
                         ([0, 1], raw[103, :, sa.ID].tolist(), list(map(xy, raw[103]))))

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
        dead = np.array([released(a) for a in self.a])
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


# Labels for scoring only, from cdc4085. Same view for both fighters at 1065.
MOTION = [(60, 2, 839, 853, 'stale'), (100, 1, 1065, 1083, 'still'),
          (100, 2, 1065, 1083, 'moving'), (100, 2, 1129, 1137, 'still'),
          (80, 1, 350, 370, 'still'), (80, 1, 370, 392, 'moving'),
          (100, 2, 931, 951, 'moving'), (60, 1, 815, 820, None),
          (70, 1, 782, 788, None), (90, 2, 1240, 1246, None), (80, 2, 1276, 1290, None)]


class Pixels(unittest.TestCase):
    def test_insufficient_scene_evidence(self):
        from tools.offline_reader import scene_motion
        frame = np.zeros((200, 320, 3), dtype=np.uint8)
        frame[100:120, :, :2] = 255  # Colour, but no horizontal reference.
        for xs in ([1], [1, np.nan], [1, 1]):
            self.assertEqual(scene_motion([frame, frame], 1, xs), (None, None))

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
            self.check_motion(ep, frames, meta)
            if ep == 60:
                self.check_conflicts(frames)
                self.check_conflicts(frames[:, :, ::-1], -1)

    def check_motion(self, ep, frames, meta):
        from tools.offline_reader import scene_motion
        run = Path(os.environ.get('S3_RUN', Path(os.environ['S3_CLIPS']) / 's3_v10'))
        entry = json.loads((run / 'runner_state.json').read_text())['transitions'][ep-1]
        path = run / entry['path']
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry['sha256'])
        with np.load(path) as z:
            obs, rooms = z['obs'].astype(float), z['room_id']
            self.assertTrue((z['episode_id'] == ep).all())
        slot = meta['learner_slot']
        d = meta['dir_of'][str(slot)]
        x = 1943 * (obs[:, 2] if d > 0 else 1 - obs[:, 2])
        tracks = {slot: x, 3-slot: x + d * 400 * obs[:, 0]}
        times = 90 * (1 - obs[:, 8])
        self.assertTrue((np.diff(times) >= 0).all())
        y = 260 * obs[:, 3]
        ys = {slot: y, 3-slot: y + 200 * obs[:, 1]}
        coords = np.stack([np.column_stack((tracks[s], ys[s])) for s in (1, 2)], axis=1)
        self.check_recovery(ep, frames, meta, rooms, times, coords)
        for match, player, start, end, expected in MOTION:
            if match != ep:
                continue
            # Only observations at or before each capture; no future wipe alignment.
            indices = np.searchsorted(times, meta['frame_rel_t_s'][start:end+1], side='right') - 1
            self.assertGreaterEqual(indices.min(), 0)
            self.assertEqual(len(np.unique(rooms[indices])), 1)
            xs = tracks[player][indices]
            clip = frames[start:end+1]
            actual, delta = scene_motion(clip, player, xs)
            frozen, _ = scene_motion(clip, player, np.full_like(xs, xs[0]))
            print('scene', ep, player, start, end, delta, actual, frozen)
            self.assertEqual(actual, expected)
            if expected is None:
                self.assertIsNone(delta)
            elif expected == 'still':
                self.assertLessEqual(abs(delta), 1)
            elif expected == 'stale':
                self.assertAlmostEqual(delta, -88, delta=2)
            self.assertEqual(frozen, 'stale' if expected == 'moving' else expected)

    def check_recovery(self, ep, frames, meta, rooms, times, coords):
        from tools.offline_reader import Reacquire
        # No raw v10 IDs survived. Use S1 envelopes, real v10 coordinates and
        # synthetic addresses. This checks transport, not absolute ground truth.
        with np.load(Path(os.environ['S1_TRIALS']) / 'free00.npz') as z:
            base = z['raw'][0]

        def records(j):
            pair = base.copy()
            pair.view('<f4')[:, sa.X:sa.Y+1] = coords[j]
            return [z.tobytes() for z in pair]

        for w, before, after in CROSSINGS[ep]:
            r, positions, arrow = Reader(), Reacquire(), Arrow(frames[4])
            for i in (0, 1):
                feed(r, i, base)
            ids = r.ids.copy()
            capture = meta['frame_rel_t_s']
            samples = np.searchsorted(times, capture, side='right') - 1
            stale = records(samples[w-12])
            accepted = []
            for k in range(w-12, w+55):
                j = samples[k]
                self.assertGreaterEqual(j, 0)
                r.step(capture[k], stale)
                go = arrow.step(capture[k], frames[k])
                candidates = list(enumerate(records(j), 10))
                got = positions.step(r, rooms[j], frames[k], candidates, times[j])
                if got is not None and k >= w:
                    np.testing.assert_allclose(got, coords[j], atol=0.001, rtol=0)
                    accepted.append(k)
                self.assertEqual((r.ids, r.deaths), (ids, [0, 0]))
                if k in (w-11, w+54):
                    label = before if k < w else after
                    self.assertEqual(go, (abs(label), np.sign(label)))
            print('candidate replay', ep, w, 'accepted', len(accepted), 'first', accepted[:1])
            from tools.offline_roll_test import check_policy
            check_policy(self, base, frames, capture, times, rooms, coords, w, ep)
            if ep == 100:
                self.assertIn(1065, accepted)
                self.assertNotIn(w, accepted)
                self.assertEqual(len(accepted), 27)
                self.check_faults(frames, records, samples, coords, times)
                # Identifiability control: shifting both world x values equally
                # leaves the inferred separation and the scroll unchanged.
                offset, control = Reacquire(), Reader()
                for t in (0, 1):
                    feed(control, t, base)
                for k in (1064, 1065):
                    j = samples[k]
                    control.step(capture[k], [None, None])
                    shifted = np.array([np.frombuffer(z, '<f4') for z in records(j)])
                    shifted[:, sa.X] += 100
                    alternate = [(i+10, z.tobytes()) for i, z in enumerate(shifted)]
                    out = offset.step(control, rooms[j], frames[k], alternate, times[j])
                np.testing.assert_allclose(out, coords[j] + [100, 0], atol=0.001, rtol=0)
            else:
                self.assertEqual(accepted, [])

    def check_faults(self, frames, records, samples, coords, times):
        from tools.offline_reader import Reacquire
        # Repeat a real post-wipe sequence as independent fault injections.
        for fault in ('missing', 'hidden', 'wrong_id', 'duplicate', 'old', 'reuse',
                      'source', 'bad_y', 'no_frame', 'ambiguous', 'repeated_time', 'pin_conflict',
                      'dead', 'future'):
            with self.subTest(fault=fault):
                positions = Reacquire()
                r = Reader()
                for t in (0, 1):
                    r.step(t, records(samples[1019]))
                arrow = Arrow(frames[4])
                for n, k in enumerate(range(1059, 1066)):
                    j = samples[k]
                    pair = records(j)
                    pinned = pair[::-1] if fault == 'pin_conflict' and n == 4 else [None, None]
                    r.step(times[j], pinned)
                    frame, tick, room = frames[k], times[j], 29 if n < 2 else 28
                    candidates = list(enumerate(pair, 10))
                    if n == 4:
                        if fault == 'missing': candidates.pop()
                        if fault == 'dead': candidates[1] = (11, change(np.frombuffer(pair[1], '<u4'), marker=0).tobytes())
                        if fault == 'future': tick += 1
                        if fault == 'hidden': frame = frames[1043]
                        if fault == 'wrong_id': candidates[1] = (11, change(np.frombuffer(pair[1], '<u4'), delta=1).tobytes())
                        if fault == 'duplicate': candidates[1] = (11, pair[0])
                        if fault == 'old': candidates = list(enumerate(records(samples[1019]), 10))
                        if fault == 'reuse': candidates[1] = (10, pair[1])
                        if fault == 'source': candidates[1] = (12, pair[1])
                        if fault == 'bad_y':
                            z = np.frombuffer(pair[1], '<f4').copy()
                            z[sa.Y] = 82
                            candidates[1] = (11, z.tobytes())
                        if fault == 'no_frame': frame = None
                        if fault == 'ambiguous': candidates.append((12, pair[1]))
                        if fault == 'repeated_time': tick = times[samples[k-1]]
                    got = positions.step(r, room, frame, candidates, tick)
                    if n in (1, 3, 6):
                        np.testing.assert_allclose(got, coords[j], atol=0.001, rtol=0)
                    else:
                        self.assertIsNone(got)
                    self.assertIn(arrow.step(n, frame), ((0, 0), (2, -1)))
                    self.assertEqual(r.deaths, [0, 0])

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
