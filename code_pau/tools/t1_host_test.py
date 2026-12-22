import unittest
from tools import t1_host as host


class Limits(unittest.TestCase):
    def snap(self, **kw):
        return dict(dict(load=20.,free=150e9,cores=384,idle=280.,jobs={}),**kw)

    def test_ceiling_and_reserve(self):
        self.assertEqual(host.WIDTHS,(2,4,8,16,32,64))
        host.check(self.snap(load=288,free=100e9),2)
        for kw in [dict(load=289),dict(free=99e9),dict(idle=20.)]:
            with self.assertRaises(host.Stop): host.check(self.snap(**kw),2)
        with self.assertRaises(host.Stop): host.check(self.snap(idle=100.),16)
        with self.assertRaises(host.Stop): host.check(self.snap(idle=384.),64)

    def test_half_free_only_before_a_level(self):
        busy=self.snap(load=158.,idle=347.)
        with self.assertRaisesRegex(host.Stop,'half of free'): host.check(busy,16)
        host.check(busy,16,starting=False)
        with self.assertRaisesRegex(host.Stop,'75%'): host.check(self.snap(load=289.),16,starting=False)

    def test_slowdown(self):
        host.check(self.snap(jobs={'a':19.}),2,{'a':20.})
        with self.assertRaisesRegex(host.Stop,'slowdown'):
            host.check(self.snap(jobs={'a':17.}),2,{'a':20.})
        with self.assertRaisesRegex(host.Stop,'slowdown'):
            host.check(self.snap(jobs={'a':.5,'b':.5,'c':0.}),2,{'a':1.,'b':1.,'c':1.})

    def test_noise_finished_and_new_jobs(self):
        # One-thread jitter, finished jobs and new jobs do not stop the test.
        host.check(self.snap(jobs={'small':0.}),2,{'small':.9})
        host.check(self.snap(jobs={}),2,{'gone':30.})
        host.check(self.snap(jobs={'new':.1}),2,{'old':.4})

    def test_stop_and_deadline(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as td:
            root=Path(td)
            with self.assertRaisesRegex(host.Stop,'deadline'):
                host.guard(root,0.)
            (root/'STOP').touch()
            with self.assertRaisesRegex(host.Stop,'operator'):
                host.guard(root,float('inf'))

    def test_cleanup_confirms_exit(self):
        from unittest.mock import patch
        with patch.object(host,'release',side_effect=[2,0]) as release, patch.object(host.time,'sleep'):
            host.cleanup('tag')
            self.assertEqual(release.call_count,2)
        with patch.object(host,'release',return_value=1), patch.object(host.time,'sleep'):
            with self.assertRaisesRegex(host.Stop,'survivor'):
                host.cleanup('tag')

    def test_inaccessible_process_is_not_confirmed_gone(self):
        from unittest.mock import patch, Mock
        p = Mock()
        p.name = '12345'
        p.stat.side_effect = PermissionError('cannot inspect')
        with patch.object(host.Path, 'iterdir', return_value=[p]), patch.object(host.Path,'glob',return_value=[p]), \
             patch.object(host.time,'sleep'), patch('builtins.print'):
            with self.assertRaisesRegex(host.Stop,'survivor|inspection'):
                host.cleanup('tag')

    def test_only_proven_older_process_is_excluded(self):
        from unittest.mock import patch, Mock
        p = Mock()
        p.name = '12345'
        p.stat.return_value.st_uid = host.os.getuid()
        with patch.object(host.Path,'iterdir',return_value=[p]), \
             patch.object(host.os,'pidfd_open',create=True,return_value=7), \
             patch.object(host.os,'close'),patch.object(host.launch.n,'_proc_starttime') as born, \
             patch('builtins.print'):
            p.__truediv__ = Mock(return_value=Mock())
            (p/'environ').read_bytes.side_effect = PermissionError('cannot inspect')
            for tick, unresolved in ((90,0),(100,1),(110,1),(None,1)):
                born.return_value = tick
                self.assertEqual(host.release('t1-100-42'),unresolved)

    def test_tracker_precedes_tag(self):
        from unittest.mock import patch
        seen = []
        with patch.dict(host.os.environ, clear=True), \
             patch('multiprocessing.resource_tracker.ensure_running',side_effect=lambda:seen.append(host.os.getenv('NID_T1_RUN'))):
            with host.run_tag() as token:
                self.assertEqual(host.os.getenv('NID_T1_RUN'),token)
            self.assertEqual(seen,[None])
            self.assertIsNone(host.os.getenv('NID_T1_RUN'))

    def test_both_host_checks(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as td, patch.dict(host.os.environ,NID_T1_RUN='test'), \
             patch.object(host.launch.n,'FARM',Path(td)), patch.object(host.launch.n,'_scan_games',return_value=[]), \
             patch.object(host.launch.n,'_display_of',return_value=':88'),patch.object(Path,'exists',return_value=False):
            for name in ('freja','hel','artemis','mokosh','callisto','other'):
                with self.subTest(name=name),patch.object(host.os,'uname',return_value=SimpleNamespace(nodename=name)):
                    if name in ('freja','hel'):
                        host.launch.check_t1_host()
                        self.assertEqual(host.launch.fresh(0),Path(td)/'inst/0')
                    else:
                        with self.assertRaises(RuntimeError):host.launch.check_t1_host()
                        with self.assertRaises(RuntimeError):host.launch.fresh(1)

    def test_allocation(self):
        plan=host.allocate(list(range(384)),16)
        used=[cpu for group in plan for cpu in group]
        self.assertEqual(len(set(used)),len(used))
        self.assertEqual(len(used),host.budget(16))
        self.assertEqual(len(plan),17)
        self.assertEqual(host.allocate(list(range(384)),2),plan[:3])
        with self.assertRaises(host.Stop):host.allocate(list(range(8)),2)

    def test_stop_first_failure(self):
        self.assertEqual(host.last_pass([]),None)
        self.assertEqual(host.last_pass([{'width':2,'ok':True},{'width':4,'ok':False}]),2)
        self.assertEqual(host.last_pass([{'width':2,'ok':False}]),None)
        with self.assertRaises(ValueError):host.last_pass([{'width':4,'ok':True}])
