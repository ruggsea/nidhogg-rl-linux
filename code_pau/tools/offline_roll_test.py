"""Saved-input diagnostics only. No dispatcher, process reads or training."""
import json
import os
from pathlib import Path
import unittest

import numpy as np

from league import fsm, league, roll, s1_analyze as sa
from league.roll_test import MockMatchEnv, _StubResetSess
from tools.offline_reader import Arrow, Reader, Reacquire


class Uncertain(Exception):
    pass


class SilentRoll(MockMatchEnv):
    """Compress a bounded lookup into the first offline decision after a wipe.

    This checks the policy input, not elapsed game time or training rewards.
    No actions are issued while searching. The primary and lookup addresses
    are simulated; no such address pairs were recorded by v10.
    """
    k, obs_dim = 4, 10

    def __init__(self, base, frames, capture, times, rooms, coords, wipe, flip, fault):
        super().__init__(flip_spawn=flip)
        self.base, self.frames, self.capture = base, frames, capture
        self.times, self.rooms, self.coords = times, rooms, coords
        self.wipe, self.fault = wipe, fault
        self.reader, self.lookup, self.arrow = Reader(), Reacquire(), Arrow(frames[4])
        self.policy_inputs, self.attempts = [], []
        self.current = None

    def records(self, j):
        pair = self.base.copy()
        pair.view('<f4')[:, sa.X:sa.Y+1] = self.coords[j]
        return [row.tobytes() for row in pair]

    def read_room(self, prev=None):
        if self.step:
            return self.room
        for n in range(1, 76):
            k = self.wipe + n - 1
            if k >= len(self.frames):
                break
            j = np.searchsorted(self.times, self.capture[k], side='right') - 1
            if j < 0:
                raise Uncertain
            pair = self.records(j)
            primary = [pair[0], self.old[1]]
            if self.fault == 'gap':
                primary[1] = None
            if self.fault == 'frozen_both':
                primary = self.old
            if self.fault == 'reuse':
                other = np.frombuffer(pair[1], '<u4').copy()
                other[sa.ID] += 1000000
                primary[1] = other.tobytes()
            self.reader.step(self.capture[k], primary)
            frame = None if self.fault == 'hidden' else self.frames[k]
            owner, direction = self.arrow.step(self.capture[k], frame)
            if n not in (19, 20, 44, 45, 74, 75):
                continue
            if n in (19, 44, 74):
                self.lookup = Reacquire()
            if self.fault == 'conflict':
                pair[1] = pair[0]
            if self.fault == 'shift':
                shifted = np.array([np.frombuffer(z, '<f4') for z in pair])
                shifted[:, sa.X] += 100
                pair = [z.tobytes() for z in shifted]
            result = self.lookup.step(self.reader, self.rooms[j], frame,
                                      list(enumerate(pair, 10)), self.times[j])
            if n not in (20, 45, 75):
                continue
            self.attempts.append(n)
            # Missing independent world evidence is a stop, never a guess.
            if not result or not direction or self.reader.xy[0] != result[0]:
                continue
            if self.reader.xy[0] == self.initial_xy or self.rooms[j] == 29:
                continue
            self.current = pair
            self.room, self.hud_arrow, self.index = int(self.rooms[j]), owner, j
            return self.room
        raise Uncertain

    def read_fighters(self, bindings):
        if self.current is None:
            for k in (self.wipe-2, self.wipe-1):
                j = np.searchsorted(self.times, self.capture[k], side='right') - 1
                self.old = self.records(j)
                self.reader.step(self.capture[k], self.old)
            self.initial_xy = self.reader.xy[0]
            self.current = self.old
        return {s: {'rec': fsm.decode_record(raw)} for s, raw in enumerate(self.current, 1)}

    def act(self, stacked, **kwargs):
        self.policy_inputs.append(stacked[-10:].copy())
        return 0

    def apply(self, *args, **kwargs):
        pass

    def release_all(self):
        pass

    def run(self):
        opponent = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
        return roll.run_match(self, _StubResetSess(self), self, 1, self, opponent,
                              train=False, mirror=True, t_max=0.05, step_hz=15.0)


def check_policy(test, base, frames, capture, times, rooms, coords, wipe, episode):
    for flip in (False, True):
        direction = -1 if flip else 1
        values = coords.copy()
        if flip:
            values[:, :, 0] = 1943 - values[:, :, 0]
        for fault in ('freeze', 'gap', 'frozen_both', 'reuse', 'hidden', 'conflict', 'shift'):
            with test.subTest(mirror=flip, fault=fault, episode=episode, wipe=wipe):
                env = SilentRoll(base, frames[:, :, ::direction], capture, times, rooms,
                                 values, wipe, flip, fault)
                if episode == 100 and fault in ('freeze', 'gap'):
                    row = env.run()
                    test.assertEqual((row['kills_ours'], row['kills_theirs']), (0, 0))
                    test.assertEqual(len(env.policy_inputs), 1)
                    obs, = env.policy_inputs
                    x = 1943 * (obs[2] if direction > 0 else 1 - obs[2])
                    y = 260 * obs[3]
                    result = [(x, y), (x + 400*direction*obs[0], y + 200*obs[1])]
                    np.testing.assert_allclose(result, values[env.index], atol=0.001, rtol=0)
                    test.assertEqual(obs[7], -1)
                    print('policy', flip, fault, env.attempts, env.index, np.round(result, 2).tolist())
                else:
                    with test.assertRaises(Uncertain):
                        env.run()
                    test.assertEqual(env.attempts, [n for n in (20, 45, 75) if wipe+n <= len(frames)])
                    test.assertFalse(env.policy_inputs)
                test.assertEqual(env.reader.deaths, [0, 0])


class Cadence(unittest.TestCase):
    def test_latest_read_per_tick(self):
        # Diagnostic regression. These counts fail the required 20/20.
        paths = sorted(Path(os.environ['S1_TRIALS']).glob('*.npz'))
        self.assertEqual(len(paths), 30)
        for phase in (0, 1, 2):
            confirmed = unknown = wrong = 0
            for path in paths:
                with np.load(path) as z:
                    t, raw = z['t'], z['raw']
                    self.assertTrue(z['valid'].all())
                ticks = np.arange(t[phase], t[-1], 1/15)
                r = Reader()
                for j in np.unique(np.searchsorted(t, ticks, side='right') - 1):
                    r.step(t[j], [z.tobytes() for z in raw[j]])
                label = json.loads(path.with_suffix('.json').read_text())
                if label.get('killed'):
                    s = label['vic'] - 1
                    self.assertLessEqual(r.deaths[s], 1)
                    confirmed += r.deaths[s]
                    unknown += r.uncertain[s]
                    wrong += r.deaths[1-s]
                else:
                    wrong += sum(r.deaths)
            print('15 Hz start', phase, 'confirmed', confirmed, 'unknown', unknown, 'false', wrong)
            self.assertEqual((confirmed, unknown, wrong), [(2, 18, 0), (2, 18, 0), (4, 16, 0)][phase])
