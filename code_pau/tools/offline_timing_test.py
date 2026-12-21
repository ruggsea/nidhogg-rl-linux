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
READ = event('game', 0, 140, Sample(('d',), ('d',), (), (Receipt(0, 0, PRESS, 'consumed'),)))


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
            first = event(name, 0, 150, b'x')
            good = event(name, 1, 170, b'y')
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
            sample = READ._replace(payload=Sample(held, (), (), ()))
            row = view(ASK, SENT, sample)
            self.assertTrue(row.dispatch.success)
            self.assertEqual(row.dispatch.held, ('d',))
            self.assertEqual(row.sampled.held, held)
            self.assertEqual(row.delivery, ('unknown',))
        self.assertIsNone(view(ASK, SENT).sampled)
        self.assertEqual(view(ASK, SENT).delivery, ('unknown',))
        self.assertIsNone(view(ASK).dispatch)

    def test_dropped_press_and_release_need_explicit_evidence(self):
        for key, held, actual in ((PRESS, ('d',), ()), (RELEASE, (), ('d',))):
            batch = SENT._replace(payload=Batch(0, (key,), held, True))
            game = READ._replace(payload=Sample(actual, (), (), (Receipt(0, 0, key, 'dropped'),)))
            row = view(ASK, batch, game)
            self.assertEqual(row.delivery, ('dropped',))
            self.assertEqual(row.sampled.held, actual)

    def test_delayed_arrival_and_delayed_consumption(self):
        late = SENT._replace(arrival_ns=1200)
        self.assertIsNone(view(ASK, READ, late, cutoff=1199).dispatch)
        self.assertEqual(view(ASK, READ, late, cutoff=1200).delivery, ('consumed',))
        before = READ._replace(payload=Sample((), (), (), ()))
        after = event('game', 1, 180, READ.payload)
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
            Receipt(0, 1, JUMP, 'consumed'), Receipt(0, 0, PRESS, 'consumed'))))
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
        sample = READ._replace(payload=Sample(('d', 'n'), ('n',), (), (Receipt(0, 1, JUMP, 'consumed'),)))
        self.assertEqual(view(ASK, sent, sample).delivery, ('unknown', 'consumed'))
        self.assertEqual(view(ASK, sent, sample, tick=1).delivery, ('unknown', 'unknown'))

    def test_delayed_release_and_cached_poll(self):
        idle = event('request', 1, 150, (0, 0))
        up = event('dispatch', 1, 160, Batch(1, (RELEASE,), (), True))
        base = (ASK, SENT, READ, idle, up)
        waiting = event('game', 1, 170, Sample(('d',), (), (), ()))
        receipt = Receipt(1, 0, RELEASE, 'consumed')
        released = event('game', 2, 200, Sample((), (), ('d',), (receipt,)))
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

    def test_duplicate_or_conflicting_receipts(self):
        receipt, = READ.payload.receipts
        for other in (receipt, receipt._replace(result='dropped'), receipt._replace(key=RELEASE)):
            with self.assertRaises(ValueError):
                view(ASK, SENT, READ._replace(payload=Sample((), (), (), (receipt, other))))
        with self.assertRaises(ValueError):
            view(ASK, SENT, READ, event('game', 1, 160, READ.payload), tick=1)
        with self.assertRaises(ValueError):
            view(ASK, SENT, READ._replace(payload=Sample((), (), (), (receipt._replace(key=RELEASE),))))
