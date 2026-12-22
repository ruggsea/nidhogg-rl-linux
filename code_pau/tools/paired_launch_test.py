import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import paired_launch as launch


class LaunchTests(unittest.TestCase):
    def test_disjoint_cpus(self):
        groups = launch.GAMES + launch.DISPLAYS + launch.ACTORS + launch.LEARNERS
        self.assertEqual(len(groups), 28)
        self.assertTrue(all(groups))
        self.assertEqual(len(set.union(*groups)), sum(map(len, groups)))

    def test_refuse_visible_gpu(self):
        with patch.dict(os.environ, CUDA_VISIBLE_DEVICES='0'):
            with self.assertRaises(RuntimeError):
                launch.cpu_only()

    def test_locks_and_hard_stop(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with launch.reserve(root, 'base-death-cost', 0) as out:
                self.assertEqual(out.name, 'base-death-cost-s0')
                with self.assertRaises(BlockingIOError), launch.reserve(root, 'base-death-cost', 0):
                    self.fail('duplicate trainer')
                with launch.reserve(root, 'base-death-free', 1):
                    pass
                out.mkdir()
                (out/'s3_failure.json').write_text('{}')
            with self.assertRaisesRegex(RuntimeError, 'failure'), launch.reserve(root, 'base-death-cost', 0):
                self.fail('unreviewed failure')
            with self.assertRaises(ValueError), launch.reserve(root, 's3_v11', 0):
                self.fail('wrong run')

    def test_wrong_game_or_prefix(self):
        with patch.object(launch.n, '_scan_games', return_value=[(123, ':89')]) as games, \
             patch.object(launch.n, '_display_of', return_value=':89'), \
             patch.object(launch.n, '_env_of', return_value=f'WINEPREFIX={launch.n.FARM}/inst/1/pfx/\0DISPLAY=:89\0CUDA_VISIBLE_DEVICES=\0LIBGL_ALWAYS_SOFTWARE=1\0') as env, \
             patch.object(launch.n, '_proc_starttime', return_value=456), \
             patch.object(os, 'sched_getaffinity', create=True, return_value=launch.GAMES[1]):
            self.assertEqual(launch.verified(1), (123, 456))
            env.return_value = env.return_value.replace('inst/1', 'inst/0')
            with self.assertRaises(RuntimeError): launch.verified(1)
            for mismatched in ([], [(123, ':88')], [(123, ':89'), (124, ':89')]):
                games.return_value = mismatched
                with self.assertRaises(RuntimeError): launch.verified(1)

    def test_boot_refuses_existing_prefix_or_display(self):
        with tempfile.TemporaryDirectory() as td, patch.object(launch.n, 'FARM', Path(td)), \
             patch.object(launch.n, '_scan_games', return_value=[]), patch.object(launch.n, '_display_of', return_value=':89'):
            (Path(td)/'inst/1').mkdir(parents=True)
            with self.assertRaises(RuntimeError): launch.fresh(1)
            with self.assertRaises(RuntimeError): launch.fresh(0)
