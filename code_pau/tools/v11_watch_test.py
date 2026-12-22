import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from league import reset
from league.reset_test import MockResetEnv
from tools import v11_watch as w


class WatchTest(unittest.TestCase):
    def test_only_ordinary_reset_retries(self):
        for exc in (reset.ResetViolation('unsafe'), reset.ResetFailStop('stop'),
                    RuntimeError('position unavailable'), reset.ResetError("reset_round unverified: ['missing_fighter_record']")):
            self.assertFalse(w.retryable(exc))
        self.assertTrue(w.retryable(reset.ResetError("reset_round unverified: ['no_progress_20s']")))

    def test_retry_30_seconds_without_limit(self):
        calls = []
        def attempt():
            calls.append(1)
            if len(calls) <= 23:
                raise reset.ResetError("reset_round unverified: ['no_progress_20s']")
            return 0
        delays = []
        with patch('builtins.print'):
            self.assertEqual(w.retry(attempt, delays.append), 0)
        self.assertEqual(delays, [30] * 23)

    def test_reenter_after_every_second_failure(self):
        calls, entries = [], []
        def attempt():
            calls.append(1)
            if len(calls) <= 5:
                raise reset.ResetError("reset_round unverified: ['no_progress_20s']")
            return 0
        with patch('builtins.print'):
            self.assertEqual(w.retry(attempt, lambda s: None, recover=lambda: entries.append(len(calls))), 0)
        self.assertEqual(entries, [2, 4])

    def test_stop_on_bad_position(self):
        with self.assertRaises(RuntimeError):
            w.retry(lambda: self.fail_position(), self.fail)

    @staticmethod
    def fail_position():
        raise RuntimeError('position unavailable')

    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'lock'
            with w.exclusive(path):
                with self.assertRaises(BlockingIOError), w.exclusive(path):
                    self.fail('double start')
            with w.exclusive(path):
                pass

    def test_late_stats(self):
        class LateStats(MockResetEnv):
            def press_key(self, key, hold_s=0.12):
                if self.screen == 'pause_box' and self.pause_stage and key == 'Return':
                    self.screen = 'arena'
                    self.stats_at = self.t + 12
                    return
                super().press_key(key, hold_s)

            def read_room(self):
                if self.t >= getattr(self, 'stats_at', float('inf')):
                    del self.stats_at
                    self.room, self.screen = 20, 'stats'
                    self._emit_log('rMatchStats')
                return self.room

        for slow in (False, True):
            env = LateStats('off_center')
            sess = reset.ResetSession(env, {1: 155, 2: 244})
            if slow:
                sess.load_tolerant = True
                self.assertTrue(sess.reset_round()['ok'])
            else:
                with self.assertRaisesRegex(reset.ResetError, 'no_progress_4s'):
                    sess.reset_round()
