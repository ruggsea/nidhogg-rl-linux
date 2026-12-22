import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np
import runs
import server


class View(unittest.TestCase):
    def setUp(self):
        isolate = patch('runs.HISTORY', None)
        isolate.start()
        self.addCleanup(isolate.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / 's3_v11'
        self.clips = self.root / 's3_v11_clips'
        self.clips.mkdir()
        (self.run / 'transitions').mkdir(parents=True)
        self.record = dict(global_match=1, config_hash='abc', outcome='win', room_transitions=3,
                           steps=5, reportable=True)
        self.save('run_config.json', dict(kind='s3_training', config_hash='abc', seed=0, obs_dim=10, actions=9, T_max=90, matches_target=1000))
        self.save('matches.jsonl', self.record)
        self.tr = self.run / 'transitions/m00001.npz'
        obs = np.zeros((5, 10))
        obs[:, 7] = [1, 1, -1, 1, 1]
        after = obs.copy()
        after[:, 2] = [.1, 0, .1, .2, .3]
        after[3, 6] = 1/3
        np.savez(self.tr, obs=obs, next_obs=after, action=[1, 7, 8, 3, 1], done=[0, 0, 0, 0, 1])
        self.state = dict(commit_seq=1, config_hash='abc', valid_n=1, global_match=1,
                          finished_at='2026-12-20T01:46:04Z', started_at='2026-12-20T01:43:04Z',
                          transitions=[dict(global_match=1, frames=5, sha256=hashlib.sha256(self.tr.read_bytes()).hexdigest())])
        self.save('runner_state.json', self.state)
        self.movie = self.clips / '000001.mp4'
        self.movie.write_bytes(b'0123456789')
        self.movie.with_suffix('.json').write_text(json.dumps(dict(self.record, window_name='Nidhogg (game)', crop_box=[1,2,320,200])))

    def save(self, name, obj):
        (self.run / name).write_text(json.dumps(obj) + '\n')

    def test_live_requires_trainer_and_same_destination(self):
        proc = self.root / 'proc' / '99'
        proc.mkdir(parents=True)
        self.save('resume.jsonl', dict(pid=99, validation='ok'))
        args = ['python', '-u', '-m', 'league.train', 'run', '--out', str(self.run)]
        for command, expected in [(args, 11), (args[:3]+['tools.v11_watch']+args[5:], 11),
                                  (args[:-1]+['wrong'], None), (['python','other.py'], None)]:
            (proc / 'cmdline').write_text('\0'.join(command))
            self.assertEqual(runs.active(self.root, proc.parent), expected)

    def test_zero_matches(self):
        self.save('runner_state.json', dict(self.state, global_match=0, valid_n=0, transitions=[]))
        (self.run / 'matches.jsonl').unlink()
        self.start()
        self.assertIn(b'Waiting', self.get('/', 200))
        self.assertIn(b'visibilitychange', self.get('/view.js', 200))

    def test_go_columns_use_the_same_steps(self):
        self.start()
        html = self.get('/', 200).decode()
        head, body = html.split('<tbody>')
        self.assertIn('Moved<br>forward', head)
        self.assertIn('Chose<br>forward', head)
        self.assertIn('tabindex="0"', head)
        row = body.split('</tr>')[0]
        # Two eligible steps: both commanded forward, only one changed position.
        self.assertRegex(row, r'50\.0%.*?value="1" max="2".*?100\.0%.*?value="2" max="2"')

    def test_hosted_page_has_only_recordings(self):
        import view
        html = view.page(runs.read(self.root), 11, False, hosted=True)
        self.assertIn('Training v11', html)
        self.assertIn('What you are watching', html)
        self.assertIn('/clip/11/1.mp4', html)
        for private in ('Watch live', 'id="live"', '/frame', '127.0.0.1', 'ssh'):
            self.assertNotIn(private, html)

    def test_short_run_does_not_replace_headline(self):
        import view
        from dataclasses import replace
        row, = runs.read(self.root)
        short = replace(row, n=2, crashed=True, outcomes=('timeout',)*2, wins=0, timeouts=2)
        for n in (20, 100, 107):
            previous = replace(row, version=10, n=n, wins=0, timeouts=n, outcomes=('timeout',)*n)
            html = view.page([short, previous], None, False)
            self.assertIn('stopped after 2 matches (crash)', html)
            self.assertIn('These are separate training runs, not a test against a fixed opponent.', html)
            self.assertIn('v10</b>', html.split('class="strip"')[0])
            self.assertEqual(html.count('<i class="timeout"'), min(n,100))
        self.assertNotIn('(crash)', view.page([short], 11, False))

    def test_monitor_on_same_server(self):
        self.start(True)
        with patch('runs.active', return_value=11):
            html = self.get('/b', 200)
            self.assertIn(b'Watch live', html)
            self.assertIn(b'Stale', html)
            self.assertIn(b'/clip/11/1', html)
            self.assertNotIn(b'Last result', self.get('/', 200))
        self.get('/b.css', 200)

    def test_status_changes_without_replacing_results(self):
        import monitor
        from datetime import datetime, timezone
        row, = runs.read(self.root)
        now = datetime(2026, 12, 20, 1, 47, tzinfo=timezone.utc)
        self.assertIn('Running', monitor.state_of(self.root, 11, row, 11, now))
        self.assertIn('Unknown', monitor.state_of(self.root, 11, row, None, now))
        report = dict(commit_seq=1, config_hash='abc', valid_training_matches=1)
        self.save('s3_summary.json', report)
        self.assertIn('Stopped', monitor.state_of(self.root, 11, row, None, now))
        self.save('s3_summary.json', dict(report, error={'type':'ResetError'}))
        crashed, = runs.read(self.root)
        self.assertIn('Crashed', monitor.state_of(self.root, 11, crashed, None, now))
        self.assertIn('Running', monitor.state_of(self.root, 11, crashed, 11, now))
        self.assertIn('50.0%', monitor.compare(row, None))
        self.assertIn('100.0%', monitor.compare(row, None))

    def test_committed_only(self):
        with (self.run / 'matches.jsonl').open('a') as f:
            f.write('{"global_match":2')
        row, = runs.read(self.root)
        self.assertEqual((row.n, row.rooms, row.wins, row.moves, row.go, row.keys), (1, 3, 1, 1, 2, 2))
        self.assertEqual(row.clips, {1: 'win'})
        self.assertIsNone(runs.active(self.root))

    def test_wrong_report_and_corrupt_transition(self):
        self.save('s3_summary.json', dict(config_hash='abc', commit_seq=1, valid_training_matches=4))
        with self.assertRaises(ValueError):
            runs.read(self.root)
        (self.run / 's3_summary.json').unlink()
        self.tr.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            runs.read(self.root)

    def test_private_or_unmatched_clips(self):
        self.movie.with_suffix('.json').write_text(json.dumps(dict(self.record, window_name='root', crop_box=[0,0,640,480])))
        self.assertFalse(runs.read(self.root)[0].clips)
        self.movie.unlink()
        self.movie.symlink_to(self.tr)
        self.assertFalse(runs.read(self.root)[0].clips)

    def start(self, live=False):
        app = server.make(self.root, 0, live)
        self.addCleanup(app.server_close)
        threading.Thread(target=app.serve_forever, kwargs={'poll_interval': .02}, daemon=True).start()
        self.addCleanup(app.shutdown)
        self.client = http.client.HTTPConnection(*app.server_address, timeout=3)
        self.addCleanup(self.client.close)

    def get(self, url, code, **headers):
        self.client.request('GET', url, headers=headers)
        res = self.client.getresponse()
        data = res.read()
        self.assertEqual(res.status, code, url)
        return data

    def test_off_means_off_and_seeking(self):
        self.start()
        with patch('server.capture', side_effect=AssertionError), patch('runs.active', return_value=11):
            page = self.get('/', 200)
            self.assertIn(b'Match 1', page)
            self.assertNotIn(b'Watch live', page)
            self.get('/frame', 404, **{'X-Viewer':'1'})
        self.get('/', 403, Host='elsewhere')
        self.get('/frame', 403, **{'Sec-Fetch-Site':'cross-site'})
        self.get('/../server.py', 404)
        self.get('/clip/11/2', 404)
        with patch('server.poster', return_value=b'png'):
            self.assertEqual(self.get('/poster/11/1', 200), b'png')
        self.assertEqual(self.get('/clip/11/1', 200), self.movie.read_bytes())
        for query, answer in [('bytes=1-3', b'123'), ('bytes=-2', b'89'), ('bytes=5-', b'56789')]:
            self.assertEqual(self.get('/clip/11/1', 206, Range=query), answer)
        for query in ('bytes=11-', 'bytes=3-1', 'bytes=-0', 'bytes=0-1,4-5'):
            self.get('/clip/11/1', 416, Range=query)

    def test_capture_is_pull_only(self):
        self.start(True)
        with patch('server.capture', return_value=b'jpeg') as capture, patch('runs.active', return_value=11) as active:
            self.assertIn(b'Watch live', self.get('/', 200))
            self.get('/frame', 404)
            capture.assert_not_called()
            self.assertEqual(self.get('/frame', 200, **{'X-Viewer':'1'}), b'jpeg')
            self.get('/frame', 429, **{'X-Viewer':'1'})
            active.return_value = None
            self.get('/frame', 404, **{'X-Viewer':'1'})
            capture.assert_called_once()
