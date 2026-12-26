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
        self.run = self.root / 's3_v9'
        self.clips = self.root / 's3_v9_clips'
        self.clips.mkdir()
        (self.run / 'transitions').mkdir(parents=True)
        self.record = dict(global_match=1, config_hash='abc', outcome='win', room_transitions=3,
                           steps=5, reportable=True, kills_ours=2, kills_theirs=1, return_total=-.8)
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

    def test_freshness_boundary(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        for age, expected in ((299, 'Running'), (300, 'Stalled'), (600, 'Stalled'), (-999, 'Unknown')):
            self.assertEqual(runs.freshness(now-timedelta(seconds=age), now), expected)

    def test_zero_matches(self):
        self.save('runner_state.json', dict(self.state, global_match=0, valid_n=0, transitions=[]))
        (self.run / 'matches.jsonl').unlink()
        self.start()
        self.assertIn(b'Baseline restarting after a counting fix', self.get('/', 200))
        self.assertIn(b'visibilitychange', self.get('/view.js', 200))

    def test_go_columns_use_the_same_steps(self):
        self.start()
        html = self.get('/', 200).decode()
        head, body = html.split('<tbody>', 1)
        self.assertIn('Moved<br>forward', head)
        self.assertIn('Chose<br>forward', head)
        self.assertIn('tabindex="0"', head)
        row = body.split('</tr>')[0]
        # Two eligible steps: both commanded forward, only one changed position.
        self.assertRegex(row, r'50\.0%.*?value="1" max="2".*?100\.0%.*?value="2" max="2"')

    def test_hosted_page_has_only_recordings(self):
        import view
        html = view.page(runs.read(self.root), None, False, hosted=True, selected='9')
        self.assertIn('Training stopped', html)
        self.assertIn('href="/runs/9"', html)
        self.assertIn('What you are watching', html)
        self.assertIn('Live viewing is available on artemis.', html)
        self.assertNotIn('?run=', html)
        self.assertIn('/clip/9/1.mp4', html)
        for private in ('Watch live', 'id="live"', '/frame', '127.0.0.1', 'ssh'):
            self.assertNotIn(private, html)

    def test_short_run_does_not_replace_headline(self):
        import view
        from dataclasses import replace
        row, = runs.read(self.root)
        short = replace(row, n=2, crashed=True, outcomes=('timeout',)*2, wins=0, timeouts=2)
        for n in (20, 100, 107):
            previous = replace(row, version=10, n=n, wins=0, timeouts=n, outcomes=('timeout',)*n)
            html = view.page([short, previous], None, False, selected='10')
            self.assertIn('stopped after 2 matches (crash)', html)
            self.assertIn('These are separate training runs, not a test against a fixed opponent.', html)
            self.assertIn('Earlier run v10 · start 0', html.split('class="strip"')[0])
            self.assertEqual(html.count('<i class="timeout"'), n)
        self.assertNotIn('(crash)', view.page([short], 9, False, selected='9'))

    def test_no_live_for_archived_games(self):
        self.start(True)
        html = self.get('/b?run=9', 200)
        self.assertNotIn(b'Watch live', html)
        self.assertIn(b'/clip/9/1', html)
        self.get('/b.css', 200)

    def test_rewards_change_on_restart_before_first_match(self):
        self.start()
        cfg = json.loads((self.run / 'run_config.json').read_text())
        for path in ('/?run=9', '/b?run=9'):
            self.assertIn(b'Reward settings unavailable', self.get(path, 200))
        for loss in (-10, -1):
            cfg.update(terminal=dict(win=10, loss=loss, timeout=-1), r_kill=.1)
            if loss == -1:
                self.save('runner_state.json', dict(self.state, global_match=0, valid_n=0,
                                                   transitions=[], config_hash='restart'))
                cfg['config_hash'] = 'restart'
            self.save('run_config.json', cfg)
            for path in ('/?run=9', '/b?run=9'):
                html = self.get(path, 200).decode()
                self.assertIn(f'<td>+10</td><td>{loss}</td><td>-1</td>', html)
                self.assertIn('<td>+0.1</td><td>-0.1</td>', html)

    def test_full_strips_keep_other_runs_and_wrap_at_100(self):
        import view, monitor, re
        from dataclasses import replace
        row, = runs.read(self.root)
        rows = [replace(row, version=f'{opt}-s{start}', seed=start, n=n, wins=1,
                        timeouts=n-1, outcomes=('win',)+('timeout',)*(n-1), returns=(0.,)*n)
                for (opt,start),n in zip(((o,s) for o in runs.OPTIONS for s in (0,1)), (10,100,380,1000))]
        for page in [view.page([rows[2]],None,False,selected=rows[2].version,catalog=rows),
                     monitor.page(self.root,[rows[2]],None,False,selected=rows[2].version,catalog=rows)]:
            strips = re.findall(r'data-strip="(.*?)".*?class="strip"[^>]*>(.*?)</div>', page, re.S)
            self.assertEqual([k for k,_ in strips], [r.version for r in rows])
            self.assertEqual([marks.count('<i ') for _,marks in strips], [10,100,380,1000])
            self.assertEqual(page.count('class="match-line chosen"'),1)
            self.assertEqual(page.count('class="reward"'),0)

    def test_a_keeps_the_four_stopped_games_below_the_player(self):
        import view
        from dataclasses import replace
        from datetime import datetime, timedelta, timezone
        row, = runs.read(self.root)
        last = datetime.now(timezone.utc) - timedelta(seconds=37766)
        rows = [replace(row, version=f'{opt}-s{start}', seed=start, games=(2*i,2*i+1), saved=last)
                for i,(opt,start) in enumerate((o,s) for o in runs.OPTIONS for s in (0,1))]
        html = view.page(rows, None, True)
        self.assertIn('last match 10 h ago', html)
        self.assertIn('Live &amp; recorded', html)
        self.assertEqual(html.count('class="camera"'), 4)
        self.assertEqual(html.count('class="watch" disabled'), 4)
        self.assertEqual(html.count('not running'), 4)
        self.assertLess(html.index('<video'), html.index('class="cameras"'))
        self.assertLess(html.index('class="groups"'), html.index('What you are watching'))
        rows[0] = replace(rows[0], saved=datetime.now(timezone.utc)-timedelta(seconds=125))
        html = view.page(rows, None, True)
        self.assertIn('last match 2 min ago', html)
        self.assertEqual(html.count('class="watch" disabled'), 3)
        self.assertEqual(html.count('class="camera"'), 4)
        self.assertNotIn('Watch live', view.page(rows, None, False, hosted=True))

    def test_fixed_rolling_windows(self):
        import charts
        self.assertEqual(charts.rolling(range(9), 50), [])
        self.assertEqual(charts.rolling(range(11), 50), [4.5, 5])
        self.assertEqual(charts.rolling(range(51), 50)[-2:], [24.5, 25.5])
        self.assertEqual(charts.rolling([1]+[0]*100, 100, 100)[-2:], [1, 0])

    def test_options_have_separate_lines_and_shared_scales(self):
        import charts
        from dataclasses import replace
        row, = runs.read(self.root)
        rows = [replace(row, version=f'{opt}-s{seed}', seed=seed, n=101, outcomes=('timeout',)*101,
                        returns=tuple((idx%7 - 3) * .1 for idx in range(101)))
                for opt in runs.OPTIONS for seed in range(2)]
        html = charts.plots(rows, paired=True)
        for r in rows:
            self.assertEqual(html.count(f'data-series="{r.version}"'), 2)
        self.assertEqual(html.count('<figure>'), 2)
        self.assertEqual(html.count('<polyline'), 8)
        self.assertNotIn('v12', html)

    def test_scoring_note_and_crowded_timeout_labels(self):
        import charts, re
        from dataclasses import replace
        row, = runs.read(self.root)
        rows = [replace(row, version=f'{opt}-s{start}', seed=start, reward=(1,-1,-1,.05,death),
                        n=20, returns=(-1.,)*20, outcomes=('timeout',)*20)
                for opt,death in zip(runs.OPTIONS,(-.05,0)) for start in range(2)]
        html = charts.plots(rows)
        self.assertIn('0.05 more per death', html)
        self.assertIn('0.08 more per death', charts.plots([replace(rows[0],reward=(1,-1,-1,.05,-.08)), rows[-1]]))
        self.assertNotIn('more per death', charts.plots(rows[:2]))
        for y in (309, 365, 417):
            labels = charts.direct_labels([(y,406,str(i),'c0') for i in range(4)],309,108)
            pos = [float(v) for v in re.findall(r'<text x="442" y="([0-9.]+)"',labels)]
            self.assertEqual(len(pos),4)
            self.assertTrue(all(b-a >= 30 for a,b in zip(pos,pos[1:])))
            self.assertTrue(309 <= min(pos) <= max(pos) <= 422)

    def test_filter_changes_both_pages(self):
        from shutil import copytree
        dest = self.root / 'base-death-free-s1'
        copytree(self.run, dest)
        cfg = json.loads((dest/'run_config.json').read_text())
        cfg.update(valid=True, seed=1, random_start=1, option='base-death-free', run_name='Baseline: death free', instances=[6,7],
                   r_kill=.05, r_death=0, terminal=dict(win=1, loss=-1, timeout=-1))
        data = dict(run_name=cfg['run_name'], option=cfg['option'], random_start=1, game_instance=6,
                    outcome='win', match_number=1, kills=2, deaths=1, finished_at='2026-12-20T01:46:04Z', **{'return': .08})
        raw = (json.dumps(data)+'\n').encode()
        (dest/'matches.jsonl').write_bytes(raw+raw+b'{')
        state = dict(self.state, valid=True, transitions=[], offsets={'matches.jsonl': {'bytes':len(raw),'lines':1}})
        (dest/'runner_state.json').write_text(json.dumps(state))
        (dest/'run_config.json').write_text(json.dumps(cfg))
        self.start()
        for path in ('/', '/b'):
            page = self.get(path, 200).decode()
            self.assertIn('Baseline: death free', page)
            self.assertIn('Earlier runs (before the position fix)', page)
            self.assertNotIn('/clip/9/1', page)
            page = self.get(path+'?run=base-death-free-s1', 200).decode()
            self.assertIn('start 1', page)
            self.assertNotIn('/clip/9/1', page)
            self.assertIn('No recordings', page)
            self.assertIn('<td>+0.05</td><td>0</td>', page)
            self.get(path+'?run=../../', 404)
        row = runs.read(self.root)[0]
        self.assertEqual((row.n, row.returns, row.kills, row.deaths), (1, (.08,), 2, 1))
        folder = dest/'game-6/clips'
        folder.mkdir(parents=True)
        (folder/'000001.mp4').write_bytes(b'clip')
        meta = folder/'000001.json'
        data.update(crop_box=[0,0,320,200], window_name='Nidhogg', video_sha256=hashlib.sha256(b'clip').hexdigest())
        meta.write_text(json.dumps(dict(data, game_instance=7)))
        self.assertEqual(runs.read(self.root)[0].clips, {})
        meta.write_text(json.dumps(data))
        page = self.get('/?run=base-death-free-s1', 200).decode()
        self.assertIn('Game 6', page)
        self.assertEqual(self.get('/clip/base-death-free-s1/6-1', 200), b'clip')
        self.get('/clip/base-death-free-s1/7-1', 404)

        # Revoke while URLs are still cached. A page refresh must not be required.
        (dest/'runner_state.json').write_text(json.dumps(dict(state, valid=False)))
        self.get('/clip/base-death-free-s1/6-1', 404)
        self.get('/poster/base-death-free-s1/6-1', 404)
        self.assertIn(b'Baseline restarting after a counting fix', self.get('/', 200))

    def test_validity_is_explicit_and_never_read_from_an_archive(self):
        from shutil import copytree
        for name in ('s3_v11', 's3_v11_try1', 'archive-kill-count-e0a6885/base-death-free-s1'):
            copytree(self.run, self.root/name)
        dest = self.root/'base-death-free-s1'
        copytree(self.run, dest)
        # Unapproved data must not even be parsed as a match.
        (dest/'matches.jsonl').write_text('not a match')
        self.start(True)
        for flag in (None, False, 'true', 1, {'valid': True}):
            record = self.state if flag is None else dict(self.state, valid=flag)
            (dest/'run_config.json').write_text(json.dumps(record))
            for path in ('/', '/b', '/?run=base-death-free-s1', '/b?run=base-death-free-s1'):
                html = self.get(path, 200).decode()
                self.assertIn('Baseline restarting after a counting fix', html)
                self.assertIn('UTC', html)
                self.assertIn('<details class="earlier"><summary>Earlier runs (before the position fix)', html)
                for token in ('v11', 'base-death-', 'Watch live', 'data-strip=', '<svg', '<video', 'class="reward"'):
                    self.assertNotIn(token, html)
        for bad in ('{', '{"valid": true, "config_hash":"another-run"}'):
            (dest/'run_config.json').write_text(bad)
            self.assertFalse(runs.approved(dest))
        self.get('/?run=11', 404)
        self.get('/clip/11/1', 404)
        self.get('/frame', 404, **{'X-Viewer':'6'})

    def test_committed_only(self):
        with (self.run / 'matches.jsonl').open('a') as f:
            f.write('{"global_match":2')
        row, = runs.read(self.root)
        self.assertEqual((row.n, row.rooms, row.wins, row.moves, row.go, row.keys), (1, 3, 1, 1, 2, 2))
        self.assertEqual(row.clips, {1: 'win'})
        self.assertFalse(row.running)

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
        with patch('server.capture', side_effect=AssertionError):
            page = self.get('/?run=9', 200)
            self.assertIn(b'Match 1', page)
            self.assertNotIn(b'Watch live', page)
            self.get('/frame', 404, **{'X-Viewer':'1'})
        self.get('/', 403, Host='elsewhere')
        self.get('/frame', 403, **{'Sec-Fetch-Site':'cross-site'})
        self.get('/../server.py', 404)
        self.get('/clip/9/2', 404)
        with patch('server.poster', return_value=b'png'):
            self.assertEqual(self.get('/poster/9/1', 200), b'png')
        self.assertEqual(self.get('/clip/9/1', 200), self.movie.read_bytes())
        for query, answer in [('bytes=1-3', b'123'), ('bytes=-2', b'89'), ('bytes=5-', b'56789')]:
            self.assertEqual(self.get('/clip/9/1', 206, Range=query), answer)
        for query in ('bytes=11-', 'bytes=3-1', 'bytes=-0', 'bytes=0-1,4-5'):
            self.get('/clip/9/1', 416, Range=query)

    def test_capture_is_pull_only(self):
        self.start(True)
        from datetime import datetime, timezone, timedelta
        from dataclasses import replace
        row, = runs.read(self.root)
        folder = self.root / 'base-death-free-s1'
        folder.mkdir()
        (folder/'runner_state.json').write_text('{"config_hash":"test"}')
        decision = folder/'run_config.json'
        decision.write_text('{"valid":true,"config_hash":"test"}')
        new = replace(row, version=folder.name, folder=folder, config_hash='test', seed=1, games=(6,7), saved=datetime.now(timezone.utc))
        with patch('server.capture', return_value=b'jpeg') as capture, patch('runs.read', return_value=[new]):
            self.assertIn(b'Watch live', self.get('/', 200))
            self.get('/frame', 404)
            self.get('/frame', 404, **{'X-Viewer':'5'})
            capture.assert_not_called()
            self.assertEqual(self.get('/frame', 200, **{'X-Viewer':'6'}), b'jpeg')
            # Two viewers on the same display share a capture, not a 429 loop.
            self.assertEqual(self.get('/frame', 200, **{'X-Viewer':'6'}), b'jpeg')
            capture.assert_called_once_with(6)
            # Another display waits for its turn and never gets game 6's picture.
            capture.return_value = b'seven'
            self.assertEqual(self.get('/frame', 200, **{'X-Viewer':'7'}), b'seven')
            self.assertEqual(capture.call_count, 2)
            capture.assert_called_with(7)
            decision.write_text('{"valid":false}')
            self.get('/frame', 404, **{'X-Viewer':'6'})
            decision.write_text('{"valid":true,"config_hash":"test"}')
            new.saved -= timedelta(minutes=5)
            self.get('/frame', 404, **{'X-Viewer':'6'})
            self.assertEqual(capture.call_count, 2)
