import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import paired_launch as launch


class LaunchTests(unittest.TestCase):
    def test_disjoint_cpus(self):
        groups = launch.GAMES + launch.DISPLAYS + launch.ACTORS + launch.LEARNERS
        self.assertGreaterEqual(len(groups), 28)
        if not launch.FREJA:  # the live layout on Freja has empty and shared entries
            self.assertTrue(all(groups))
            self.assertEqual(len(set.union(*groups)), sum(map(len, groups)))

    def test_freja_layout(self):
        layout = launch.freja_layout(range(384))
        groups = [set(c) for k in ('games', 'displays', 'actors', 'learners') for c in layout[k]]
        self.assertEqual(len(groups), 28)
        self.assertEqual([len(g) for g in groups[:8]], [6]*8)
        self.assertTrue(all(c < 64 for g in groups[:8] for c in g))
        self.assertEqual(len(set.union(*groups)), sum(map(len, groups)))
        with self.assertRaises(RuntimeError): launch.freja_layout(range(64, 384))
        with self.assertRaises(RuntimeError): launch.freja_layout(range(50))
        with self.assertRaises(RuntimeError): launch.freja_layout([1]*200)

    def test_freja_extend_keeps_existing_entries(self):
        base = launch.freja_layout(range(384))
        out = launch.freja_extend(base, range(384), range(8, 32), range(4, 16))
        for k in ('games', 'displays', 'actors', 'learners'):
            self.assertEqual(out[k][:len(base[k])], base[k])
        groups = [set(g) for k in out for g in out[k] if g]
        self.assertEqual(len(set.union(*groups)), sum(map(len, groups)))
        self.assertEqual(len(out['games']), 272)
        self.assertEqual(len(out['games'][31]), launch.FREJA_EXTRA_GAME_CPUS)
        with self.assertRaises(RuntimeError): launch.freja_extend(out, range(384), [8], [])
        with self.assertRaises(RuntimeError): launch.freja_extend(base, range(120), range(8, 64), range(4, 32))

    def test_bound_game_never_falls_back(self):
        n = launch.n
        with patch.dict(n._game_pid.__globals__, _bound_game=None, _proc_starttime=lambda pid: 456,
                        _scan_games=lambda: [(777, ':88')]):
            n.bind_game(1, 123, 456)
            self.assertEqual(n._game_pid(1), 123)
            with self.assertRaises(RuntimeError): n._game_pid(0)
            with self.assertRaises(RuntimeError): n._send(777, 'ku Return')
            with patch.dict(n._game_pid.__globals__, _proc_starttime=lambda pid: 457):
                with self.assertRaises(RuntimeError): n._game_pid(1)
                with self.assertRaises(RuntimeError): n._xdo(['key', 'Return'], 1)
                with self.assertRaises(RuntimeError): n._send(123, 'ku Return')

    def test_cancel_during_infinite_retry(self):
        from threading import Event
        stop = Event()
        def attempt():
            stop.set()
            raise launch.v11_watch.reset.ResetError("reset_round unverified: ['timeout']")
        with patch.object(launch.v11_watch, 'cancel', stop), self.assertRaisesRegex(RuntimeError, 'cancelled'):
            launch.v11_watch.retry(attempt)

    def test_entry_pins_both_module_copies(self):
        import nidstate
        with patch.dict(launch.n._game_pid.__globals__, _bound_game=None, _proc_starttime=lambda pid: 456), \
             patch.dict(nidstate.n._game_pid.__globals__, _bound_game=None, _proc_starttime=lambda pid: 456):
            launch.bind(1, (123, 456))
            self.assertEqual(nidstate.pid_of(1), 123)
            with self.assertRaises(RuntimeError): nidstate.pid_of(0)
            with self.assertRaises(RuntimeError): launch.n._game_pid(0)

    def test_dashboard_only_accepts_checked_sources(self):
        from league import metrics
        from tools import baseline_runs, paired_train
        from unittest.mock import patch
        baseline = {'anchors': {'scripted_anchor': {'slots_sha256': 'x'},
                                's2_anchor': {'path': 'x', 'sha256': 'x'}}}
        from tools import stream_train
        for option in (*baseline_runs.OPTIONS, *baseline_runs.STREAM):
            kind = stream_train.Stream if option in baseline_runs.STREAM else paired_train.Paired
            obj = kind.__new__(kind)
            for start in range(2):
                obj.settings = baseline_runs.settings(option, start)
                # Exactly what __init__ sets for the default 25-D path; the geometry
                # path is deliberately outside the pinned five-clip gate.
                obj.geometry_obs = False
                with patch('league.train.make_learner'), patch('league.agent.learner_hash', return_value='test'):
                    cfg = obj._config('out', 'base', 'sha', baseline, 'launch', start, 1000, True)
                marked = launch.checked_config(cfg)
                self.assertIs(marked['valid'], True)
                # The fork tree with the UTD=1.0 -> 0.25 + stratified replay sampling fix
                # (237643f...) is re-pinned at 10cfcdf against a fresh green
                # five-clip check, after the agent.py ReplayProxy stratify fix. Both paired
                # and stream options change hash at this tree (league/agent.py is hashed by
                # the paired family too).
                expected = '10cfcdf7f4fe702f0cca637b347cec1e09e85fa3'
                self.assertEqual(marked['check_commit'], expected)
                self.assertEqual(marked.pop('config_hash'), metrics.canonical_hash(marked))
                cfg['code_sha256']['../tools/combat.py'] = 'changed'
                with self.assertRaisesRegex(RuntimeError, 'five-clip'):
                    launch.checked_config(cfg)
        self.assertEqual((launch.STREAM_TARGETS['selfplay-forward'], launch.STREAM_TARGETS['selfplay-recent-forward'], launch.STREAM_TARGETS['selfplay-recent-progress'], launch.STREAM_TARGETS['selfplay-recent-progress-anc25'], launch.STREAM_TARGETS['selfplay-recent-progress-hold4'], launch.STREAM_TARGETS['selfplay-recent-apex'], launch.STREAM_TARGETS['selfplay-recent-decay'], launch.STREAM_TARGETS['selfplay-best-long-sword-rdeath']), (5000, 5000, 5000, 5000, 5000, 5000, 3000, 1000))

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

    def test_geometry_obs_folder_gets_geom_suffix(self):
        with tempfile.TemporaryDirectory() as td, launch.reserve(Path(td), 'selfplay-forward-sword', 0, 80, True) as out:
            self.assertEqual(out.name, 'selfplay-forward-sword-w80-s0-geom')
        with tempfile.TemporaryDirectory() as td, launch.reserve(Path(td), 'selfplay-forward-sword', 0, 80) as out:
            self.assertEqual(out.name, 'selfplay-forward-sword-w80-s0')

    def test_results_tag_makes_a_distinct_dir_name(self):
        with tempfile.TemporaryDirectory() as td, launch.reserve(Path(td), 'selfplay-forward-sword', 0, 80, True, '-utd025') as out:
            self.assertEqual(out.name, 'selfplay-forward-sword-w80-s0-geom-utd025')
        for bad in ('utd025', '-', '-UTD025', '-../other', '-a b'):
            with self.assertRaises(ValueError):
                with launch.reserve(Path('/tmp'), 'selfplay-forward-sword', 0, 80, True, bad):
                    self.fail('tag must be refused')

    def test_geometry_obs_run_never_marked_valid(self):
        from league import metrics
        from tools import paired_launch
        marked = paired_launch.checked_config(dict(code_sha256={'x': 'y'}, config_hash='old', geometry_obs=True, valid=True, check_commit='abc'))
        self.assertIs(marked['valid'], False)
        self.assertNotIn('check_commit', marked)
        self.assertEqual(marked['config_hash'],
                         metrics.canonical_hash({k: v for k, v in marked.items() if k != 'config_hash'}))

    def test_geometry_obs_flag_reaches_the_runner(self):
        from pathlib import Path
        import sys
        import unittest.mock as mock
        import threading
        import tools.paired_launch as pl
        captured = {}

        class FakeRunner:
            def __init__(self, out, option, start, workers, width=2, git_commit=None,
                         geometry_obs=False, matches_target=None):
                captured['geometry_obs'] = geometry_obs
                self.cfg = {'config_hash': 'h'}
                self.valid_n = 0

            def run(self):
                return {'valid_training_matches': 0}

        fake_module = type(sys.modules['tools.stream_train'])('tools.stream_train')
        fake_module.Stream = FakeRunner

        class FakeContext:
            def Event(self):
                return threading.Event()

        with mock.patch.object(pl, 'pin'), \
             mock.patch.object(pl, 'verified', side_effect=RuntimeError('game 0: missing game')), \
             mock.patch.object(pl, 'reserve') as reserve, \
             mock.patch.object(pl.baseline_runs, 'settings', return_value={'instances': [0]}), \
             mock.patch.object(pl.baseline_runs, 'STREAM', {'selfplay-forward-sword': 'x'}), \
             mock.patch.object(pl.mp, 'get_context', return_value=FakeContext()), \
             mock.patch.dict(sys.modules, {'tools.stream_train': fake_module}):
            reserve.return_value.__enter__.return_value = Path('/tmp/geometry-launch-test')
            pl.train('selfplay-forward-sword', 0, 'deadbeef', width=2, geometry_obs=True)
        self.assertIs(captured['geometry_obs'], True)
