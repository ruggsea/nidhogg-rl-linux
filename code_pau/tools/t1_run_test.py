"""Offline stress rounds with simulated actors and real replay, updates and commits."""
import json
import threading
import unittest
from unittest.mock import patch

from league import train, metrics, reset
from tools import game_actor, paired_train_test, game_actor_test, t1_run


class Stress(unittest.TestCase):
    def setUp(self):
        f = self.fixture = paired_train_test.PairTests()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.cancel = threading.Event()
        self.root = f.root/'level'
        self.slow = None
        self.wall = 95.
        def play(*args):
            row, trs = f.play(*args)
            row.update(playable_s=6. if args[2] == self.slow else 4.4, duration_s=4.4,
                       game_wall_s=self.wall, tick_overruns=1, tick_skips=0, read_drops=3)
            return row, trs
        for p in (patch.object(game_actor, 'play', play), patch.object(game_actor, 'publish'),
                  patch.multiple(train, LOCKED_BASELINE=f.base, LOCKED_BASELINE_SHA=metrics.file_sha256(f.base))):
            p.start()
            self.addCleanup(p.stop)

    def level(self, width):
        ids = list(range(width))
        workers = {i:self.fixture.workers[i] for i in ids}
        return t1_run.run_level(self.root, ids, workers, 'test', self.cancel)

    def test_rounds(self):
        result = self.level(8)
        json.dumps(result, allow_nan=False)
        self.assertEqual((result['measured'], result['completed'], result['extras']), (20,24,4))
        self.assertEqual(len(result['rounds']), 3)
        self.assertFalse(json.loads((self.root/'run_config.json').read_text())['valid'])
        rows = metrics.load_match_records(self.root/'matches.jsonl')
        self.assertEqual([r['game_instance'] for r in rows], list(range(8))*3)
        self.assertEqual([r['measured'] for r in rows], [True]*20+[False]*4)
        for n in range(0,24,8):
            self.assertEqual(len({r['policy_sha256'] for r in rows[n:n+8]}), 1)
        self.assertAlmostEqual(result['matches_per_hour'], 24*3600/result['wall_s'])
        with self.assertRaises(Exception): self.level(8)

    def test_slow_extra_rejects_whole_round(self):
        self.slow = 24
        with self.assertRaisesRegex(RuntimeError, '14 Hz'): self.level(8)
        self.assertTrue(self.cancel.is_set())
        self.assertEqual(json.loads((self.root/'runner_state.json').read_text())['valid_n'], 16)

    def test_slow_learner(self):
        self.wall = .00001
        with self.assertRaisesRegex(RuntimeError, 'learner'): self.level(2)
        self.assertEqual(json.loads((self.root/'runner_state.json').read_text())['valid_n'], 0)

    def test_cancel(self):
        self.cancel.set()
        with self.assertRaisesRegex(RuntimeError, 'cancel'): self.level(2)
        self.assertFalse(self.fixture.seen)


class Actor(unittest.TestCase):
    def test_timing(self):
        self.assertEqual(game_actor.playable_seconds(dict(duration_s=65., room_events=[
            dict(room=29,elapsed_s=0.),dict(room=32,elapsed_s=40.),dict(room=20,elapsed_s=65.)])),40.)
        self.assertEqual(game_actor.playable_seconds(dict(duration_s=90., room_events=[])),90.)

    def test_widths_and_no_retry(self):
        for w in (2,4,8,16,32,64):
            cfg = game_actor.stress_settings(w)
            self.assertEqual(cfg['instances'], list(range(w)))
            self.assertEqual(cfg['r_death'], -.05)
        f = game_actor_test.Actor()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.cfg.update(game_actor.stress_settings(16))
        with patch.object(game_actor.roll,'run_match',side_effect=reset.ResetError('reset_round unverified: timeout')), \
             patch.object(game_actor.v11_watch,'retry',side_effect=AssertionError('retried')):
            with self.assertRaises(reset.ResetError): f.play()
