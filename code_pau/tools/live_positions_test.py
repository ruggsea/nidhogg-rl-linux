"""CPU-only regression tests for the S3-v11 position reader."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from league import fsm
from tools.live_positions import Positions


def rec(rid, kind, x=100, live=True):
    return dict(addr=rid * 512, id=rid, type=kind, x=x, y=120, facing=1,
                dw1=fsm.LIVE_DW1 if live else 0)


class PositionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.env = SimpleNamespace(position_dir=tmp.name, repin=Mock(), rebind=Mock(return_value=None))
        self.env.repin.side_effect = lambda sl, r: r
        self.a, self.b = rec(100001, 155), rec(100003, 244)
        self.last = {1: self.a, 2: self.b}
        self.reader = Positions(self.env, 56, self.last, {'type_of': {1: 155, 2: 244}})
        self.addCleanup(self.reader.close)

    def tick(self, a, b=None, room=29):
        return self.reader.update(room, {1: {'rec': a}, 2: {'rec': b or self.b}})

    def test_real_death_before_long_gap_and_same_owner_second_kill(self):
        self.reader.update(29, {1:{'rec':self.a}, 2:{'rec':self.b}}, hud=2)
        dead = dict(self.b, body_spr=297)
        hits = []
        for b in [self.b, dead, dead, dead] + [None]*19 + [dict(self.b, id=100008)] + [dict(dead, id=100008)]*3:
            hits.append(self.reader.update(29, {1:{'rec':self.a}, 2:{'rec':b}}, hud=1)[2])
        self.assertEqual(self.reader.events.owner, 1)
        self.assertEqual(sum(hits), 2)
        self.assertEqual(self.reader.causes[2], {'combat': 2})

    def test_dead_decoy_and_missing_never_score(self):
        for a in [None, rec(100005, 155, live=False), self.a]:
            self.assertFalse(any(self.tick(a).values()))
            self.assertEqual(self.last[1]['id'], self.a['id'])
        self.assertEqual(self.reader.drops, 2)

    def test_transition_refreshes_both_without_kill(self):
        fresh = [rec(100005, 155, 650), rec(100007, 244, 820)]
        self.env.rebind.side_effect = fresh
        self.assertFalse(any(self.tick(self.a, room=28).values()))
        self.assertEqual([self.last[i]['x'] for i in (1, 2)], [650, 820])
        self.assertEqual(self.env.rebind.call_count, 2)
        self.reader.log(0, 1, [0.0, 1.0], 1)
        row = json.loads(next(self.path.glob('*.jsonl')).read_text())
        self.assertEqual(row['room'], 28)
        self.assertEqual(row['obs'], [0.0, 1.0])
        self.assertEqual(row['players'][0]['reason'], 'room')

    def test_destroyed_then_return_and_delayed_duplicate(self):
        old = dict(self.a, dw1=0)
        new = rec(100009, 155)
        kills = [self.tick(r)[1] for r in (old, None, new, new, self.a, new)]
        self.assertEqual(sum(kills), 1)
        self.assertEqual(self.last[1]['id'], new['id'])

    def test_rebind_after_gap_is_not_a_kill(self):
        self.env.rebind.return_value = rec(100012, 155)
        for _ in range(20):
            self.assertFalse(any(self.tick(None).values()))
        self.assertEqual(self.last[1]['id'], 100012)

    def test_stationary_rescan_preserves_identity(self):
        for _ in range(46):
            self.assertFalse(any(self.tick(self.a).values()))
        self.assertEqual(self.last[1]['id'], self.a['id'])
        self.assertGreaterEqual(self.env.rebind.call_count, 2)

    def test_run_match_uses_recovered_positions(self):
        from league import agent, league, roll, slots
        from league.roll_test import MockMatchEnv, _StubResetSess
        env = MockMatchEnv(script=[{'room': 30}, {'room': 31}, {'room': 32}, {'room': 20}])
        env.position_dir = str(self.path)
        env.read_fighters = lambda bindings: {1: {'rec': self.a}, 2: {'rec': self.b}}
        env.rebind = lambda sl, bindings, **kw: rec(100010 + sl, bindings['type_of'][sl], 200 * sl)
        dispatch = slots.SlotDispatcher(pid=1, send_fn=lambda cmds: None)
        opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
        result = roll.run_match(env, _StubResetSess(env), dispatch, 1, agent.DoubleDQN(seed=1),
                                opp, mirror=True, train=False)
        rows = [json.loads(line) for line in next(self.path.glob('m00001-*')).read_text().splitlines()]
        self.assertAlmostEqual(rows[1]['obs'][2], 200/1943, places=6)
        self.assertEqual(result['kills_ours'] + result['kills_theirs'], 0)
        self.assertEqual(result['outcome'], 'win')

    def play_end(self, end, flip=False, delay=180, following=20, jump=0., late_read=0.):
        from league import agent, league, roll, slots
        from league.roll_test import MockMatchEnv, _StubResetSess
        from tools.paired_eval import check_positions
        from tools.baseline_runs import settings
        self.cfg = dict(settings('base-death-free', 0), gamma=.999, T_max=90., obs_dim=agent.OBS_DIM)
        script = [{'room': end, 'dt_extra': jump}] + [{'room': end}]*delay + [{'room': following}]
        env = MockMatchEnv(script, flip_spawn=flip)
        root = self.path / f'case-{len(list(self.path.iterdir()))}'
        self.out = root
        self.logfile = root/'game-0/positions/m00001-test.jsonl'
        self.logfile.parent.mkdir(parents=True)
        env.position_dir, env.position_attempt = str(self.logfile.parent), 'test'
        disp = Mock()
        reads = []
        def fighters(bindings):
            reads.append(env.room)
            if env.room != 29:
                raise AssertionError('fighter read during end sequence')
            return {1: {'rec': self.a}, 2: {'rec': self.b}}
        def room(prev=None):
            if env.room == 20:
                env.t += late_read
            if env.step >= 2:
                self.assertTrue(disp.release_all.called)
            return env.room
        env.read_fighters, env.read_room = fighters, room
        env.rebind = Mock(side_effect=AssertionError('unexpected lookup'))
        env.read_arrow_owner = Mock(return_value=0)
        opp = league.Opponent(opp_id='scripted_anchor', kind='scripted', is_anchor=True)
        self.proxy = agent.ReplayProxy(agent.ReplayBuffer(capacity=16))
        self.disp = disp
        tick = Mock()
        row = roll.run_match(env, _StubResetSess(env), disp, 1, agent.DoubleDQN(seed=1), opp,
                             replay=self.proxy, mirror=True, gamma=.999, tick_fn=tick, r_kill=.05, r_death=0.)
        row['game_instance'] = 0
        self.assertEqual((reads, disp.apply.call_count, tick.call_count, env.read_arrow_owner.call_count),
                         ([29, 29], 1, 1, 1))
        self.assertEqual((row['steps'], row['kills_ours'], row['kills_theirs']), (1, 0, 0))
        self.assertEqual(len(self.proxy.trs), 1)
        self.assertTrue(self.proxy.trs[-1][7])
        self.assertFalse(any(self.proxy.trs[-1][6]))
        self.assertAlmostEqual(row['disc_room_err'], 0.)
        event = json.loads(self.logfile.read_text().splitlines()[-1])
        self.assertEqual(event['event'], 'terminal')
        self.assertNotIn('players', event)
        self.assertNotIn('obs', event)
        check_positions(root, 'test', self.cfg, row, self.proxy.trs)
        check_positions(root, 'test', self.cfg, row)
        return row

    def test_slow_verified_stats_and_unresolved_end(self):
        for end in (26, 32):
            with self.subTest(end=end):
                row = self.play_end(end, delay=375)
                self.assertEqual(row['outcome'], 'win' if end == 32 else 'loss')
                self.assertGreaterEqual(row['duration_s'], 25.)
        self.assertEqual(self.play_end(32, delay=0, late_read=29.9)['outcome'], 'win')
        with self.assertRaisesRegex(RuntimeError, 'end room without match stats'):
            self.play_end(32, delay=480)
        self.assertFalse(self.proxy.trs)
        self.assertTrue(self.disp.release_all.called)
        # A blocked read must not turn a missed evidence cutoff into a scored timeout.
        with self.assertRaisesRegex(RuntimeError, 'end room without match stats'):
            self.play_end(32, delay=0, late_read=91.)
        self.assertFalse(self.proxy.trs)
        self.assertEqual(self.play_end(32, delay=375, jump=68.)['outcome'], 'timeout')

    def test_delayed_poll_cannot_hide_missing_stats_in_timeout(self):
        from league import train
        from tools.paired_eval import check_positions
        row = self.play_end(32, delay=180, jump=89.)
        initial, last = self.logfile.read_text().splitlines()
        event = json.loads(last)
        event['polls'] = [[32, 1.], [32, event['polls'][-1][1]]]
        row['room_events'][-1]['elapsed_s'] = 1.
        self.logfile.write_text(initial+'\n'+json.dumps(event)+'\n')
        with self.assertRaisesRegex(train.IntegrityError, 'unverified match stats'):
            check_positions(self.out, 'test', self.cfg, row, self.proxy.trs)

    def test_end_without_fighters_for_twelve_seconds(self):
        for end in (26, 32):
            for flip in (False, True):
                with self.subTest(end=end, flip=flip):
                    row = self.play_end(end, flip)
                    self.assertEqual(row['outcome'], 'win' if (end == 32) != flip else 'loss')
                    self.assertGreaterEqual(row['duration_s'], 12.)

    def test_room_20_without_playable_history_is_a_bad_end_message(self):
        # Room 20 (rMatchStats) must raise the exact message the stream layer
        # drops as a bad end, so a match that jumps to the end screen cannot
        # kill a run. No playable history: the first read is room 20.
        for following in (20, None):
            with self.subTest(following=following):
                with self.assertRaisesRegex(RuntimeError, 'unexpected room 20 without playable history'):
                    self.play_end(20, delay=0, following=following)
                self.assertFalse(self.proxy.trs)
                self.assertTrue(self.disp.release_all.called)
        # Same raise from finish() with a stepped match and with no step.
        self.env.now = lambda: 1.5
        for step in (0, 3):
            dispatcher = Mock()
            with self.assertRaisesRegex(RuntimeError, 'unexpected room 20 without playable history'):
                self.reader.finish(20, dispatcher, step, 1, 1.0, 180.0)
            dispatcher.release_all.assert_called_once_with()

    def test_unresolved_end_and_wrong_room_fail_closed(self):
        for end, following in ((32, 32), (32, 26), (26, 29), (26, None), (20, 20)):
            with self.subTest(end=end, following=following):
                with self.assertRaises(RuntimeError): self.play_end(end, delay=0, following=following)
                self.assertFalse(self.proxy.trs)
                self.assertTrue(self.disp.release_all.called)

    def test_stats_read_must_finish_before_deadline(self):
        self.assertEqual(self.play_end(32, delay=0, jump=89., late_read=.85)['outcome'], 'win')
        self.assertEqual(self.play_end(32, delay=0, jump=89., late_read=1.-2/15)['outcome'], 'timeout')
        self.assertEqual(self.play_end(32, delay=0, jump=89., late_read=1.)['outcome'], 'timeout')
        self.assertEqual(self.play_end(26, delay=180, jump=89.)['outcome'], 'timeout')

    def test_tampered_terminal_evidence_never_scores(self):
        from league import train
        from tools.paired_eval import check_positions
        row = self.play_end(32, delay=1)
        lines = self.logfile.read_text().splitlines()
        for change in (dict(winner=2), dict(room=26), dict(obs=[0.]*10), dict(players=[]),
                       dict(masked=False), dict(polls=[[32, .1]]), dict(polls=[[32, .1],[20, 90.]]),
                       dict(polls=[[32, .1],[29, .2],[20, .3]])):
            event = dict(json.loads(lines[-1]), **change)
            self.logfile.write_text(lines[0]+'\n'+json.dumps(event)+'\n')
            with self.subTest(change=change), self.assertRaises(train.IntegrityError):
                check_positions(self.out, 'test', self.cfg, row, self.proxy.trs)
        initial = dict(json.loads(lines[0]), spawn_x={'1': 1023., '2': 897.})
        self.logfile.write_text(json.dumps(initial)+'\n'+lines[-1]+'\n')
        with self.assertRaises(train.IntegrityError):
            check_positions(self.out, 'test', self.cfg, row)
        self.logfile.write_text('\n'.join(lines)+'\n')
        self.proxy.trs[-1][6][0] = 1.
        with self.assertRaises(train.IntegrityError):
            check_positions(self.out, 'test', self.cfg, row, self.proxy.trs)

    def test_skip_destroyed_lookup_candidate(self):
        from unittest.mock import patch
        from tools.live_positions import find_live
        env = self.env
        env.pid = 1
        env.ft = SimpleNamespace(pinned={1: self.a, 2: self.b})
        fresh, dead = rec(100005, 155), rec(100007, 155, live=False)
        with patch('tools.identity.find_type_near', return_value=[fresh, dead]), \
             patch('league.fsm.read_record', side_effect=[dead, fresh]):
            self.assertEqual(find_live(env, 1, self.reader.bindings), fresh)
        env.repin.assert_called_once_with(1, fresh)

    def test_crossing_search_skips_stale_pin_and_rechecks_candidates(self):
        from league.roll import LiveMatchEnv
        from unittest.mock import patch
        env = self.env
        self.a.update(id=210729, x=356, y=160)
        env.pid = 1
        env.ft = SimpleNamespace(pinned={1: self.a, 2: self.b}, read=lambda: {1: {'rec': self.a}})
        env.rebind.side_effect = lambda *a, **kw: LiveMatchEnv.rebind(env, *a, **kw)
        stale_copy = dict(self.a, addr=4096)
        dead = rec(210742, 155, live=False)
        racing = rec(210740, 155, 501)
        fresh = rec(210735, 155, 710)
        candidates = [dead, racing, fresh]
        records = {r['addr']: r for r in [self.a, stale_copy, *candidates]}
        def repin(slot, r):
            self.assertIs(env.ft.pinned[slot], self.a)
            env.ft.pinned[slot] = r
            return dict(r, dw1=0) if r is racing else r
        env.repin.side_effect = repin
        def near(pid, addr, kind):
            return [self.a, stale_copy] if kind == 155 else []
        with patch('tools.identity.find_type_near', side_effect=near), \
             patch('tools.identity.find_type_anywhere', return_value=candidates) as full, \
             patch('league.fsm.read_record', side_effect=lambda pid, addr: records[addr]):
            for i in range(20):
                self.assertFalse(any(self.tick(self.a, dict(self.b, x=813), room=28).values()))
                if i < 19:
                    self.assertFalse(self.reader.players[0]['valid'])
                    full.assert_not_called()
            full.assert_called_once_with(1, 155)
        self.assertEqual([call.args[1] for call in env.repin.call_args_list], [racing, fresh])
        self.assertIs(self.last[1], fresh)
        self.assertEqual(self.reader.gaps[1], 0)
        self.assertEqual(self.reader.causes, {1: {}, 2: {}})

    def test_crossing_reread_reverts_to_stale_then_destroyed_at_gap_75(self):
        from league.roll import LiveMatchEnv
        from unittest.mock import patch
        env = self.env
        env.pid = 1
        env.ft = SimpleNamespace(pinned={1: self.a, 2: self.b}, read=lambda: {1: {'rec': self.a}})
        env.rebind.side_effect = lambda *a, **kw: LiveMatchEnv.rebind(env, *a, **kw)
        moved = dict(self.a, x=600)
        fresh = rec(100018, 155, 715)
        def read(pid, addr):
            if addr == fresh['addr']:
                return fresh
            return moved if i < 75 else dict(self.a, dw1=0)
        with patch('tools.identity.find_type_near', side_effect=lambda p,a,k: [moved] if k == 155 else []), \
             patch('tools.identity.find_type_anywhere', side_effect=[[], [], [fresh]]) as full, \
             patch('league.fsm.read_record', side_effect=read):
            for i in range(1, 76):
                raw = self.a if i < 75 else dict(self.a, dw1=0)
                self.assertFalse(any(self.tick(raw, dict(self.b, x=813), room=28).values()))
                self.assertEqual(full.call_count, sum(i >= j for j in (20, 45, 75)))
        self.assertIs(self.last[1], fresh)
        self.assertFalse(self.reader.awaiting[1])

    def test_free_s0_left_crossing_stale_then_destroyed_stops_at_90(self):
        # Game 4 m163: use the reported slot 1 values. No replacement in either scan.
        from league.roll import LiveMatchEnv
        from unittest.mock import patch
        self.a.update(id=222444, x=147, y=160)
        dead = dict(self.a, dw1=0)
        env = self.env
        env.pid = 1
        env.ft = SimpleNamespace(pinned={1: self.a, 2: self.b}, read=lambda: {1: {'rec': raw}})
        env.rebind.side_effect = lambda *a, **kw: LiveMatchEnv.rebind(env, *a, **kw)
        searches = []
        def anywhere(pid, kind):
            searches.append(gap)
            return [raw]
        with patch('tools.identity.find_type_near', side_effect=lambda p,a,k: [raw] if k == 155 else []), \
             patch('tools.identity.find_type_anywhere', side_effect=anywhere), \
             patch('league.fsm.read_record', side_effect=lambda pid, addr: raw):
            for gap in range(1, 90):
                raw = self.a if gap < 45 else dead
                self.assertFalse(any(self.tick(raw, dict(self.b, x=800), room=28).values()))
                self.assertEqual(self.reader.gaps, {1: gap, 2: 0})
            with self.assertRaisesRegex(RuntimeError, '90 consecutive reads'):
                self.tick(dead, dict(self.b, x=800), room=28)
        self.assertEqual(searches, [20, 45, 75])
        self.assertEqual(self.reader.causes, {1: {}, 2: {}})

    def test_free_s1_destroyed_after_initial_right_crossing_recovery(self):
        # Game 6 m139: step 711 -> 778. A stale live-looking duplicate in the
        # local scan and a later replacement are synthetic, not log evidence.
        from league.roll import LiveMatchEnv
        from unittest.mock import patch
        old = dict(self.a, id=220528, x=1921, y=158)
        self.a.update(id=old['id'])
        dead = dict(old, dw1=0)
        stale_copy = dict(old, addr=4096, x=1920)
        fresh = rec(220548, 155, 115)
        env = self.env
        env.pid = 1
        env.ft = SimpleNamespace(pinned={1: old, 2: self.b})
        env.rebind.side_effect = lambda *a, **kw: LiveMatchEnv.rebind(env, *a, **kw)
        b = dict(self.b, x=320)
        with patch('tools.identity.find_type_near', return_value=[]) as near, \
             patch('tools.identity.find_type_anywhere', return_value=[fresh]) as full, \
             patch('league.fsm.read_record', side_effect=lambda p,a: fresh if a == fresh['addr'] else stale_copy):
            for _ in range(711, 778):
                self.assertFalse(any(self.tick(old, b, room=30).values()))
            self.assertFalse(self.reader.awaiting[1])
            near.side_effect = lambda p,a,k: [stale_copy] if k == 155 else []
            for i in range(20):
                self.assertFalse(any(self.tick(dead, b, room=30).values()))
            full.assert_called_once_with(1, 155)
        self.assertIs(self.last[1], fresh)
        env.repin.assert_called_once_with(1, fresh)
        self.assertEqual(self.reader.causes, {1: {}, 2: {}})

    def test_retired_ids_block_moved_raw_and_rebind_in_both_slots_until_90(self):
        moved = [dict(self.a, x=200), dict(self.b, y=180, addr=4096)]
        self.env.rebind.side_effect = lambda sl, *a, **kw: moved[sl-1]
        self.tick(dict(self.a, dw1=0), dict(self.b, dw1=0))
        for gap in range(2, 90):
            self.assertFalse(any(self.tick(*moved, room=28 if gap >= 12 else 29).values()))
            self.assertEqual(self.reader.gaps, {1: gap, 2: gap})
        with self.assertRaisesRegex(RuntimeError, '90 consecutive reads'):
            self.tick(*moved, room=28)
        self.env.repin.assert_not_called()
        self.assertEqual(self.reader.causes, {1: {}, 2: {}})

    def test_retirement_direct_replacement_once_and_new_episode(self):
        a, b = rec(100015, 155), rec(100017, 244)
        self.tick(dict(self.a, dw1=0), dict(self.b, dw1=0))
        self.tick(dict(self.a, x=200), dict(self.b, x=310))
        self.assertEqual(self.tick(a, b), {1: True, 2: True})
        self.assertEqual(self.reader.causes, {1: {'destroyed': 1}, 2: {'destroyed': 1}})
        self.assertFalse(any(self.tick(a, b).values()))
        self.tick(dict(a, dw1=0), dict(b, dw1=0))
        self.tick(dict(a, x=501), dict(b, y=181))
        self.assertEqual(self.reader.gaps, {1: 2, 2: 2})
        other = Positions(self.env, 57, {1: a, 2: b}, self.reader.bindings)
        self.addCleanup(other.close)
        other.update(29, {1: {'rec': a}, 2: {'rec': b}})
        self.assertEqual(other.gaps, {1: 0, 2: 0})

    def test_retired_repin_race_restores_pin_until_new_identity_verified(self):
        env = self.env
        env.ft = SimpleNamespace(pinned={1: self.a, 2: self.b})
        self.tick(dict(self.a, dw1=0))
        fresh = rec(100018, 155)
        def race(slot, r):
            env.ft.pinned[slot] = r
            return dict(self.a, x=777, addr=r['addr'])
        env.repin.side_effect = race
        self.assertFalse(any(self.tick(fresh).values()))
        self.assertIs(env.ft.pinned[1], self.a)
        self.assertTrue(self.reader.awaiting[1])
        env.repin.side_effect = lambda slot, r: r
        self.assertTrue(self.tick(fresh)[1])
        self.assertIs(self.last[1], fresh)

    def test_unrelated_zero_marker_does_not_retire_trusted_records(self):
        self.tick(dict(self.a, type=244, dw1=0), dict(self.b, id=100008, dw1=0))
        self.assertFalse(any(self.tick(self.a, self.b).values()))
        self.assertEqual(self.reader.gaps, {1: 0, 2: 0})

    def test_crossing_masks_old_coordinates_in_both_policies_and_replay(self):
        from league import agent, league, roll, slots, train
        from league.roll_test import MockMatchEnv, _StubResetSess
        from tools.baseline_runs import settings
        from tools.paired_eval import check_positions
        env = MockMatchEnv([{'room': 28}, {}, {}, {}, {'room': 26}, {'room': 20}])
        log = self.path / 'game-0/positions/m00001-test.jsonl'
        log.parent.mkdir(parents=True)
        env.position_dir, env.position_attempt = str(log.parent), 'test'
        env.rebind = Mock(return_value=None)
        # Slot 2 recovers immediately by moving on the crossing tick.
        def fighters(_):
            a = self.a if env.step < 2 else dict(self.a, x=740)
            if env.step == 3:
                a = dict(a, dw1=0)
            return {1: {'rec': a}, 2: {'rec': dict(self.b, x=820+env.step)}}
        env.read_fighters = fighters
        learner = Mock(k=4, obs_dim=10, act=Mock(return_value=0))
        other = Mock(k=4, obs_dim=10, act=Mock(return_value=0))
        opp = league.Opponent(opp_id='s2_anchor', kind='snapshot', is_anchor=True)
        replay = agent.ReplayProxy(agent.ReplayBuffer(capacity=16))
        row = roll.run_match(env, _StubResetSess(env), Mock(), 1, learner, opp, opp_policy=other,
                             replay=replay, mirror=True, tick_fn=Mock(), r_kill=.05, r_death=0.)
        row['game_instance'] = 0
        cfg = dict(settings('base-death-free', 0), gamma=.999, T_max=90., obs_dim=10)
        lines = log.read_text().splitlines()
        crossing = json.loads(lines[1])
        b = dict(self.b, x=821)
        for policy, slot, me, them in [(learner, 1, None, b), (other, 2, b, None)]:
            expected = slots.canonical_obs(slot, row['dir_of'][str(slot)], me, them, 28, t_remaining=90-1/15)
            self.assertEqual(list(policy.act.call_args_list[1].args[0][-10:]), list(expected))
        self.assertEqual(list(replay.trs[0][6]), crossing['obs'])
        self.assertEqual(crossing['obs'][2], .5)
        self.assertAlmostEqual(replay.trs[1][6][2], 740/1943, places=6)
        # A destroyed pin and a stale duplicate after initial recovery must both be masked.
        for step in (3, 4):
            self.assertEqual(replay.trs[step-1][6][2], .5)
            self.assertEqual(other.act.call_args_list[step].args[0][-10], 0.)
        self.assertEqual(row['deaths_by_slot'], {1: {}, 2: {}})
        check_positions(self.path, 'test', cfg, row, replay.trs)
        for fault, reason in [('stale', 'stale fighter'), ('cause', 'death event'),
                              ('mask', 'crossing observation'), ('recovery', 'crossing observation')]:
            index = 2 if fault == 'recovery' else 1
            bad = json.loads(lines[index])
            if fault == 'stale': bad['players'][0]['valid'] = True
            if fault == 'cause': bad['players'][0].update(death=True, cause='combat')
            if fault == 'mask': bad['obs'][4] = 1.
            if fault == 'recovery': bad['obs'][4] = 0.
            log.write_text('\n'.join([*lines[:index], json.dumps(bad), *lines[index+1:]])+'\n')
            with self.subTest(fault=fault), self.assertRaisesRegex(train.IntegrityError, reason):
                check_positions(self.path, 'test', cfg, row)

    def test_failed_repins_expire(self):
        self.env.repin.side_effect = lambda *args: None
        with self.assertRaisesRegex(RuntimeError, 'position'):
            for _ in range(90):
                self.tick(rec(100009, 155))
        self.assertEqual(self.reader.gaps[1], 90)

    def test_stale_crossing_expires(self):
        self.tick(self.a, room=28)
        self.assertFalse(self.reader.players[0]['valid'])
        with self.assertRaisesRegex(RuntimeError, 'position'):
            for _ in range(89):
                self.tick(self.a, room=28)

    def test_old_marker_then_lookup_never_scores(self):
        self.env.rebind.return_value = rec(100009, 155)
        self.tick(dict(self.a, dw1=0))
        for _ in range(19):
            self.assertFalse(any(self.tick(None).values()))
        self.assertEqual(self.last[1]['id'], 100009)

    def test_bounded_unresolved_read(self):
        with self.assertRaisesRegex(RuntimeError, 'position'):
            for _ in range(92):
                self.tick(None)
