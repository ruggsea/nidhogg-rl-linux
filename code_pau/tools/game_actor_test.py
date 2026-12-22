"""Offline actor tests. No real display, process inspection, game input or encoder."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from league import agent, league, reset, roll
from league.roll_test import MockMatchEnv, _StubResetSess
from tools import death_detector, p1_impact_probe


class Isolation(unittest.TestCase):
    def test_reset_dumps_scoped_by_game_pid(self):
        for module, call in ((death_detector, lambda pid: death_detector.find_player_candidates(pid)),
                             (p1_impact_probe, lambda pid: p1_impact_probe.fields(pid, 4096))):
            with self.subTest(module=module.__name__), patch.object(module.n, 'memory', return_value=None) as mem, \
                    patch.object(death_detector.s, '_cached_heaps', return_value=[(4096, 8192)]):
                call(101)
                call(102)
                self.assertNotEqual(mem.call_args_list[0].args[-1], mem.call_args_list[1].args[-1])


class Actor(unittest.TestCase):
    def setUp(self):
        from tools import game_actor as actor
        self.actor = actor
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / 'game-7'
        self.cfg = dict(actor.baseline_runs.settings('base-death-free', 1), pbrs='cont_trunc', gamma=.999)
        self.birth = self.stub(actor.n, '_proc_starttime', 456)
        self.prefix = self.stub(actor.n, '_env_of', f'WINEPREFIX={actor.n.FARM}/inst/7/pfx/\0DISPLAY=:95\0')
        self.learner = agent.DoubleDQN(seed=1)
        self.opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
        self.fs = Mock(frame=object(), gx=160, gy=149)
        self.env = MockMatchEnv([{'room':30}, {'room':31}, {'room':32}, {'room':20}])
        self.env.pid = 123
        self.env.reset_env = Mock(pid=123)
        self.env.dispatcher = Mock()
        self.stub(roll.slots, 'SlotDispatcher', self.env.dispatcher)
        self.session = _StubResetSess(self.env)
        self.grab = Mock(x=160, y=149, w=320, h=200, window_name='Nidhogg', display_name=':95')
        self.grab.grab_rgb.return_value = bytes(320*200*3)
        self.stream = self.stub(actor, 'TimedFrameStream', self.fs)
        self.live = self.stub(roll, 'LiveMatchEnv', self.env)
        self.stub(reset, 'ResetSession', self.session)
        self.stub(actor.n, '_display_of', ':95')
        self.scan = self.stub(actor.n, '_scan_games', [(123, ':95')])
        self.x11 = self.stub(actor.clips, 'X11Grabber', self.grab)
        self.encode = self.stub(actor.clips, 'encode_mp4', .01)
        self.encode.side_effect = self.encode_fake
        self.stub(self.learner, 'train_step', None).side_effect = AssertionError('actor updated learner')

    def stub(self, obj, name, value):
        p = patch.object(obj, name, return_value=value)
        self.addCleanup(p.stop)
        return p.start()

    @staticmethod
    def encode_fake(frames, width, height, fps, path, **kw):
        assert frames and (width, height, fps) == (320, 200, 15)
        Path(path).write_bytes(b'new')
        return .01

    def play(self, ep=11, training=True):
        return self.actor.play(self.cfg, 7, ep, self.learner, self.opp, None, .2, 1, str(self.root), training)

    def test_rollout_forwards_options_and_uses_local_replay(self):
        run = roll.run_match
        def simulated(env, *args, **kw):
            self.assertEqual(Path(env.position_dir), self.game/'positions')
            self.assertTrue(self.session.load_tolerant)
            self.assertEqual((kw['eps'], kw['gamma'], kw['r_death'], kw['r_kill']), (.2, .999, 0, .05))
            self.assertIsNotNone(kw['tick_fn'])
            self.assertIsInstance(kw['replay'], agent.ReplayProxy)
            del env.position_dir  # only the test uses the scripted environment
            return run(env, *args, **kw)
        with patch.object(roll, 'run_match', side_effect=simulated):
            rec, trs = self.play()
        self.assertEqual((rec['outcome'], len(trs)), ('win', 4))
        self.assertEqual(self.learner.train_steps, 0)
        self.stream.assert_called_once_with(7)
        self.assertTrue(self.env.dispatcher.release_all.called)
        self.fs.close.assert_called_once()
        self.grab.close.assert_called_once()
        self.assertFalse((self.game/'clips/000011.json').exists())
        with self.assertRaisesRegex(RuntimeError, 'clip identity'):
            self.actor.publish(self.root, dict(rec, game_instance=7, config_hash='different'))
        self.actor.publish(self.root, rec)
        self.actor.publish(self.root, rec)
        meta = json.loads((self.game/'clips/000011.json').read_text())
        for k, v in dict(run_name=self.cfg['run_name'], option=self.cfg['option'], random_start=1,
                         game_instance=7, match_number=11, display=':95').items():
            self.assertEqual(meta[k], v)
            if k != 'display': self.assertEqual(rec[k], v)

    def fake_match(self, outcome):
        def run(env, session, dispatcher, episode_id, learner, opp, **kw):
            kw['tick_fn'](self.actor.time.monotonic(), 0, 0, kw['replay'])
            return dict(episode_id=episode_id, outcome=outcome, duration_s=.1)
        return run

    def test_four_game_assignment_and_last_display(self):
        def play(iid, ids):
            return self.actor.play(dict(self.cfg, instances=ids), iid, 11, self.learner,
                                   self.opp, None, .2, 1, str(self.root))
        for iid, ids in [(8, [6, 7, 8, 16]), (16, [6, 7]), (15, [6, 7, 16, 15]),
                         (6, [6, 7, 15]), (6, [6, 7, 15, 17]), (9, [6, 7, 15, 16])]:
            with self.subTest(iid=iid, ids=ids), self.assertRaises(ValueError):
                play(iid, ids)
        self.stream.assert_not_called()
        self.prefix.return_value = f'WINEPREFIX={self.actor.n.FARM}/inst/16/pfx/\0DISPLAY=:104\0'
        self.scan.return_value = [(123, ':104')]
        with patch.object(self.actor.n, '_display_of', return_value=':104'), \
             patch.object(roll, 'run_match', side_effect=self.fake_match('timeout')):
            row, _ = play(16, [6, 7, 15, 16])
        self.assertEqual(row['game_instance'], 16)
        self.stream.assert_called_once_with(16)
        self.x11.assert_called_once_with(display_name=':104')

    def test_tenth_and_stale_retry(self):
        with patch.object(roll, 'run_match', side_effect=self.fake_match('timeout')):
            self.play(10)
            self.play(11)
        self.assertEqual(self.encode.call_count, 1)
        path = self.game/'.pending/000010.mp4'
        self.assertEqual(path.read_bytes(), b'new')
        with patch.object(roll, 'run_match', side_effect=self.fake_match('aborted')):
            self.play(10)
        self.assertFalse(path.exists())
        self.assertFalse(path.with_suffix('.json').exists())

    def test_retry_resets_rng_replay_and_resources(self):
        seen = []
        def run(*args, **kw):
            seen.append((kw['rng'].random(), len(kw['replay'].trs)))
            if len(seen) == 1:
                kw['replay'].trs.append('old')
                raise reset.ResetError("reset_round unverified: ['no_progress_4s']")
            return self.fake_match('loss')(*args, **kw)
        retry = self.actor.v11_watch.retry
        with patch.object(roll, 'run_match', side_effect=run), \
                patch.object(self.actor.v11_watch, 'retry', side_effect=lambda f: retry(f, pause=lambda _: None)):
            self.assertEqual(self.play()[1], [])
        self.assertEqual(seen, [seen[0]]*2)
        self.assertEqual(self.fs.close.call_count, 2)
        self.assertEqual(self.env.dispatcher.release_all.call_count, 2)

    def test_no_retry_on_hard_stop_or_unsafe_reset(self):
        for failure in (RuntimeError('position unavailable for 90 consecutive reads'), reset.ResetError('unsafe')):
            with patch.object(roll, 'run_match', side_effect=failure) as run, self.assertRaises(type(failure)):
                self.play()
            self.assertEqual(run.call_count, 1)
        self.assertEqual(self.fs.close.call_count, 2)
        self.assertEqual(self.env.dispatcher.release_all.call_count, 2)

    def test_lost_game_never_falls_back_to_another_pid(self):
        for wrong in (None, 457):
            self.birth.return_value = 456
            def lost(*args, **kwargs):
                self.birth.return_value = wrong
                roll.fsm._PID_CACHE[7] = (0, 123)
                roll.fsm.which_room(7)
            with patch.object(roll, 'run_match', side_effect=lost), patch.object(roll.fsm.s, 'pid_of', return_value=222) as lookup, patch.object(roll.fsm.n, 'memory') as read:
                with self.assertRaisesRegex(RuntimeError, 'game disappeared'):
                    self.play()
                lookup.assert_not_called()
                read.assert_not_called()
                self.assertNotIn(7, roll.fsm._PINNED)

    def test_replacement_after_room_check_prevents_input(self):
        def lost(*args, **kwargs):
            self.assertEqual(roll.fsm._pid_cached(7), 123)
            self.birth.return_value = 457
            reset.LiveResetEnv.press_key(self.env.reset_env, 'Return')
        with patch.object(roll, 'run_match', side_effect=lost), patch.object(roll.fsm.n, '_wait_idle'), patch.object(roll.fsm.n, '_send') as send:
            with self.assertRaisesRegex(RuntimeError, 'game disappeared'):
                self.play()
            send.assert_not_called()

    def test_wrong_prefix_and_option_refused_before_archiving(self):
        self.prefix.return_value = 'WINEPREFIX=/other/pfx/\0DISPLAY=:95\0'
        with patch.object(self.actor, '_archive_previous') as archive:
            with self.assertRaises(RuntimeError): self.play()
            self.cfg['option'] = 'base-death-cost'
            with self.assertRaises(ValueError): self.play()
            archive.assert_not_called()
        self.env.dispatcher.release_all.assert_not_called()

    def test_wrong_game_refused_before_input(self):
        self.scan.return_value = [(124, ':95'), (123, ':88')]
        with self.assertRaises(RuntimeError): self.play()
        self.env.dispatcher.release_all.assert_not_called()
        self.fs.close.assert_called_once()

    def test_recorder_skips_missed_deadlines_and_rejects_bad_frames(self):
        capture = self.actor._Capture(self.grab)
        waits = []
        now = [0.]
        def wait(delay):
            waits.append(delay)
            now[0] += delay + (1. if len(waits) == 1 else 0.)
            return len(waits) == 3
        capture.stop = Mock(wait=wait)
        with patch.object(self.actor.time, 'monotonic', side_effect=lambda: now[0]):
            capture._grab()
            capture._record()
        for delay in waits:
            self.assertAlmostEqual(delay, 1/15)
        self.assertEqual(len(capture.frames), 3)
        self.grab.grab_rgb.return_value = b''
        with patch.object(roll, 'run_match', side_effect=self.fake_match('win')), self.assertRaises(RuntimeError):
            self.play()
        self.env.dispatcher.release_all.assert_called_once()
        self.grab.close.assert_called_once()
        self.fs.close.assert_called_once()
        self.encode.assert_not_called()

    def test_bad_geometry_refused_before_input(self):
        self.fs.gx = 0
        with patch.object(roll, 'run_match') as run, self.assertRaises(RuntimeError):
            self.play()
        run.assert_not_called()
        self.fs.close.assert_called_once()
        self.grab.close.assert_called_once()

    def test_eval_is_greedy_and_empty(self):
        with patch.object(roll, 'run_match', side_effect=self.fake_match('loss')) as run:
            self.assertEqual(self.play(training=False)[1], [])
        with patch.object(roll, 'run_match', side_effect=self.fake_match('win')):
            rec, _ = self.play(ep=900001, training=False)
        self.actor.publish(self.root, dict(rec, eval_type='candidate'))
        self.assertTrue((self.game/'eval_clips/900001.json').is_file())
        self.assertFalse((self.game/'clips/900001.json').exists())
        kw = run.call_args.kwargs
        self.assertEqual((kw['train'], kw['eps'], kw['replay']), (False, 0, None))
