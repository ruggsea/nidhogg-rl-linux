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
