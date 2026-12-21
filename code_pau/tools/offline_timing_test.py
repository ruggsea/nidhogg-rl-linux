"""Synthetic only. No imports from the game, dispatcher or pinned observer."""
import unittest

from tools.offline_timing import Clock, Event, Batch, Sample, Receipt, timeline, compare


# Source nanoseconds start at 100; host monotonic starts at 1000. Deliberately non-unit rate.
CLOCK = Clock('device', 100, 1000, 1000, 3, 2, 2)
MAP = {name: CLOCK for name in ('request', 'dispatch', 'game', 'frame')}
PRESS = ('d', True)
RELEASE = ('d', False)
JUMP = ('n', True)


def event(feed, seq, stamp, payload, arrival=None):
    return Event(feed, seq, 'device', stamp, arrival if arrival is not None else 1005+(stamp-100)*3//2, payload)


ASK = event('request', 0, 100, (1, 0))
SENT = event('dispatch', 0, 120, Batch(0, (PRESS,), ('d',), True))
READ = event('game', 0, 140, Sample(('d',), ('d',), (), (Receipt(0, 0, PRESS, 'consumed'),), 0))


def view(*events, cutoff=3000, batch=0, tick=0):
    return compare(timeline(events, MAP, cutoff), batch, tick)


class Timing(unittest.TestCase):
    def test_acquisition_not_arrival(self):
        frame = event('frame', 0, 121, b'x', 2000)
        self.assertNotIn(('frame', 0), timeline([frame], MAP, 1999))
        reading = timeline([frame], MAP, 2000)['frame', 0]
        self.assertEqual(reading.event, frame)
        self.assertEqual((reading.low, reading.high), (1029, 1034))
        self.assertEqual(reading.delay, (966, 971))

    def test_each_feed_rejects_bad_clock_sequence_and_uncertainty(self):
        for name in MAP:
            first = event(name, 0, 150, READ.payload if name == 'game' else b'x')
            good = event(name, 1, 170, READ.payload._replace(tick=1) if name == 'game' else b'y')
            for change in (dict(seq=0), dict(seq=2), dict(acquired_ns=150), dict(acquired_ns=149),
                           dict(clock='wall'), dict(acquired_ns=None), dict(acquired_ns=1001),
                           dict(arrival_ns=1106), dict(arrival_ns=1000)):
                with self.subTest(feed=name, change=change), self.assertRaises(ValueError):
                    timeline([first, good._replace(**change)], MAP, 3000)
            with self.assertRaises(ValueError):
                timeline([good, first], MAP, 3000)
            with self.assertRaises(ValueError):
                timeline([first], {}, 3000)
            with self.assertRaises(ValueError):
                timeline([first], {name: CLOCK._replace(error_ns=None)}, 3000)

    def test_successful_send_without_delivery_and_state_coincidence(self):
        for held in ((), ('d',)):
            sample = READ._replace(payload=Sample(held, (), (), (), 0))
            row = view(ASK, SENT, sample)
            self.assertTrue(row.dispatch.success)
            self.assertEqual(row.dispatch.held, ('d',))
            self.assertEqual(row.sampled.held, held)
            self.assertEqual(row.delivery, ('unknown',))
        self.assertIsNone(view(ASK, SENT).sampled)
        self.assertEqual(view(ASK, SENT).delivery, ('unknown',))
        self.assertIsNone(view(ASK).dispatch)

    def test_failed_dispatch_conflicts_with_consumption_only(self):
        failed = SENT._replace(payload=SENT.payload._replace(success=False))
        conflict = view(ASK, failed, READ)
        self.assertEqual(conflict.sampled, READ.payload)
        self.assertEqual(conflict.dispatch, failed.payload)
        self.assertEqual(conflict.delivery, ('unknown',))
        self.assertIn('dispatch_conflict:d', conflict.issues)
        clean = view(ASK, SENT, READ)
        self.assertEqual((clean.delivery, clean.issues), (('consumed',), ()))
        self.assertEqual(view(ASK, failed).delivery, ('unknown',))
        drop = Receipt(0, 0, PRESS, 'dropped')
        rejected = view(ASK, failed, READ._replace(payload=Sample((), (), (), (drop,), 0)))
        self.assertEqual((rejected.delivery, rejected.issues), (('dropped',), ()))

    def test_dispatch_conflict_does_not_cancel_an_independent_key(self):
        failed = SENT._replace(payload=SENT.payload._replace(success=False))
        jump = event('dispatch', 1, 130, Batch(0, (JUMP,), ('n',), True))
        claims = (*READ.payload.receipts, Receipt(1, 0, JUMP, 'consumed'))
        poll = READ._replace(payload=Sample(('d', 'n'), ('d', 'n'), (), claims, 0))
        row = view(ASK, failed, jump, poll, batch=1)
        self.assertEqual(row.delivery, ('consumed',))
        self.assertEqual(row.issues, ('dispatch_conflict:d',))

    def test_dropped_press_and_release_need_explicit_evidence(self):
        for key, held, actual in ((PRESS, ('d',), ()), (RELEASE, (), ('d',))):
            batch = SENT._replace(payload=Batch(0, (key,), held, True))
            game = READ._replace(payload=Sample(actual, (), (), (Receipt(0, 0, key, 'dropped'),), 0))
            row = view(ASK, batch, game)
            self.assertEqual(row.delivery, ('dropped',))
            self.assertEqual(row.sampled.held, actual)

    def test_delayed_arrival_and_delayed_consumption(self):
        late = SENT._replace(arrival_ns=1200)
        self.assertIsNone(view(ASK, READ, late, cutoff=1199).dispatch)
        self.assertEqual(view(ASK, READ, late, cutoff=1200).delivery, ('consumed',))
        before = READ._replace(payload=Sample((), (), (), (), 0))
        after = event('game', 1, 180, READ.payload._replace(tick=1))
        self.assertEqual(view(ASK, SENT, before, after).delivery, ('unknown',))
        self.assertEqual(view(ASK, SENT, before, after, tick=1).delivery, ('consumed',))
        # No sample-and-hold substitution when a tick has no record.
        self.assertIsNone(view(ASK, SENT, before, tick=1).sampled)

    def test_overlap_or_inverted_causality_is_not_proof(self):
        for stamp in (119, 120, 121):
            ambiguous = event('game', 0, stamp, READ.payload, 1100)
            self.assertEqual(view(ASK, SENT, ambiguous).delivery, ('unknown',))

    def test_two_slots_atomic_and_no_edge_for_held_key(self):
        sent = SENT._replace(payload=Batch(0, (PRESS, JUMP), ('d', 'n'), True))
        sample = READ._replace(payload=Sample(('d', 'n'), ('d', 'n'), (), (
            Receipt(0, 1, JUMP, 'consumed'), Receipt(0, 0, PRESS, 'consumed')), 0))
        row = view(ASK._replace(payload=(1, 6)), sent, sample)
        self.assertEqual(row.actions, (1, 6))
        self.assertEqual(row.delivery, ('consumed', 'consumed'))
        ask_idle = event('request', 1, 150, (0, 0))
        hold = event('dispatch', 1, 160, Batch(1, (), ('d', 'n'), True))
        row = view(ASK, sent, sample, ask_idle, hold, batch=1, tick=1)
        self.assertEqual((row.actions, row.dispatch.held, row.delivery), ((0, 0), ('d', 'n'), ()))
        self.assertIsNone(row.sampled)

    def test_uncertain_request_order_and_invalid_edges(self):
        late_request = event('request', 0, 120, (1, 0), 1040)
        self.assertIsNone(view(late_request, SENT, READ).actions)
        self.assertIsNone(view(ASK, SENT._replace(payload=SENT.payload._replace(request=2)), READ).actions)
        for key in (('d', 1), ('', True), ('d', None)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                view(ASK, SENT._replace(payload=Batch(0, (key,), ('d',), True)), READ)

    def test_poll_cannot_be_filled_from_a_later_poll(self):
        # Same final held state as a successful press, but only slot two has a receipt.
        sent = SENT._replace(payload=Batch(0, (PRESS, JUMP), ('d', 'n'), True))
        sample = READ._replace(payload=Sample(('d', 'n'), ('n',), (), (Receipt(0, 1, JUMP, 'consumed'),), 0))
        self.assertEqual(view(ASK, sent, sample).delivery, ('unknown', 'consumed'))
        self.assertEqual(view(ASK, sent, sample, tick=1).delivery, ('unknown', 'unknown'))

    def test_delayed_release_and_cached_poll(self):
        idle = event('request', 1, 150, (0, 0))
        up = event('dispatch', 1, 160, Batch(1, (RELEASE,), (), True))
        base = (ASK, SENT, READ, idle, up)
        waiting = event('game', 1, 170, Sample(('d',), (), (), (), 1))
        receipt = Receipt(1, 0, RELEASE, 'consumed')
        released = event('game', 2, 200, Sample((), (), ('d',), (receipt,), 2))
        self.assertEqual(view(*base, waiting, batch=1, tick=1).delivery, ('unknown',))
        self.assertEqual(view(*base, waiting, released, batch=1, tick=2).delivery, ('consumed',))
        with self.assertRaises(ValueError):
            view(*base, waiting, released._replace(acquired_ns=170), batch=1, tick=2)
        for bad in (READ.payload._replace(pressed=()), READ.payload._replace(held=())):
            self.assertEqual(view(ASK, SENT, READ._replace(payload=bad)).delivery, ('unknown',))

    def test_distinct_clocks_and_invalid_snapshots(self):
        clocks = dict(MAP, game=Clock('poll', 5000, 1060, 6000, 1, 1, 1))
        other = READ._replace(clock='poll', acquired_ns=5000)
        records = timeline([ASK, SENT, other], clocks, 3000)
        self.assertEqual(compare(records, 0, 0).delivery, ('consumed',))
        for held in ('down', ('d', 'd'), None):
            with self.subTest(held=held), self.assertRaises(ValueError):
                view(ASK, SENT, READ._replace(payload=READ.payload._replace(held=held)))

    def test_one_press_cannot_satisfy_two_batches(self):
        second = event('dispatch', 1, 130, Batch(0, (PRESS, JUMP), ('d', 'n'), True))
        claims = (Receipt(1, 1, JUMP, 'consumed'), Receipt(1, 0, PRESS, 'consumed'), *READ.payload.receipts)
        poll = READ._replace(payload=Sample(('d', 'n'), ('d', 'n'), (), claims, 0))
        events = (ASK, SENT, second, poll)
        self.assertEqual(view(*events).delivery, ('unknown',))
        row = view(*events, batch=1)
        self.assertEqual(row.delivery, ('unknown', 'consumed'))
        self.assertIn('duplicate:d', row.issues)
        self.assertEqual(row.sampled, poll.payload)

    def test_release_before_press_preserves_both_observations(self):
        up = event('dispatch', 1, 130, Batch(0, (RELEASE,), (), True))
        early = event('game', 0, 140, Sample((), (), ('d',), (Receipt(1, 0, RELEASE, 'consumed'),), 0))
        late = event('game', 1, 160, READ.payload._replace(tick=1))
        for b, t, expected in ((1, 0, early), (0, 1, late)):
            row = view(ASK, SENT, up, early, late, batch=b, tick=t)
            self.assertEqual(row.delivery, ('unknown',))
            self.assertEqual(row.sampled, expected.payload)
            self.assertIn('order:d', row.issues)

    def test_game_tick_is_independent_of_feed_sequence(self):
        before = event('game', 0, 110, Sample((), (), (), (), 0))
        after = event('game', 1, 150, READ.payload._replace(tick=2))
        events = (ASK, before, SENT, after)
        self.assertIsNone(view(*events, tick=1).sampled)
        row = view(*events, tick=2)
        self.assertEqual(row.sampled, after.payload)
        self.assertIn('tick_gap', row.issues)
        self.assertEqual(row.delivery, ('unknown',))
        for t in (0, None, False):
            with self.assertRaises(ValueError):
                view(ASK, before, SENT, after._replace(payload=READ.payload._replace(tick=t)))

    def test_drop_does_not_hide_unresolved_earlier_press(self):
        up = event('dispatch', 1, 130, Batch(0, (RELEASE,), (), True))
        again = event('dispatch', 2, 140, SENT.payload)
        dropped = Receipt(1, 0, RELEASE, 'dropped')
        press = Receipt(2, 0, PRESS, 'consumed')
        for prior, outcome in (((), 'unknown'), ((Receipt(0, 0, PRESS, 'dropped'),), 'consumed')):
            poll = event('game', 0, 150, Sample(('d',), ('d',), (), (press, dropped, *prior), 0))
            events = (ASK, SENT, up, again, poll)
            self.assertEqual(view(*events, batch=1).delivery, ('dropped',))
            self.assertEqual(view(*events, batch=2).delivery, (outcome,))

    def test_repeat_requires_release_and_actual_new_press(self):
        up = event('dispatch', 1, 150, Batch(0, (RELEASE,), (), True))
        lifted = event('game', 1, 160, Sample((), (), ('d',), (Receipt(1, 0, RELEASE, 'consumed'),), 81))
        again = event('dispatch', 2, 170, SENT.payload)
        pressed = event('game', 2, 180, Sample(('d',), ('d',), (), (Receipt(2, 0, PRESS, 'consumed'),), 82))
        first = READ._replace(payload=READ.payload._replace(tick=80))
        for drop in (False, True):
            middle = lifted
            if drop:
                middle = lifted._replace(payload=Sample(('d',), (), (), (Receipt(1, 0, RELEASE, 'dropped'),), 81))
            events = (ASK, SENT, first, up, middle, again, pressed)
            self.assertEqual(view(*events, tick=80).delivery, ('consumed',))
            self.assertEqual(view(*events, batch=1, tick=81).delivery, ('dropped' if drop else 'consumed',))
            self.assertEqual(view(*events, batch=2, tick=82).delivery, ('unknown' if drop else 'consumed',))

    def test_duplicate_or_conflicting_receipts(self):
        receipt, = READ.payload.receipts
        for other in (receipt, receipt._replace(result='dropped'), receipt._replace(key=RELEASE)):
            with self.assertRaises(ValueError):
                view(ASK, SENT, READ._replace(payload=Sample((), (), (), (receipt, other), 0)))
        with self.assertRaises(ValueError):
            view(ASK, SENT, READ, event('game', 1, 160, READ.payload._replace(tick=1)), tick=1)
        with self.assertRaises(ValueError):
            view(ASK, SENT, READ._replace(payload=Sample((), (), (), (receipt._replace(key=RELEASE),), 0)))
