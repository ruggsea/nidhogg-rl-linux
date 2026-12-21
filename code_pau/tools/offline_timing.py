"""Synthetic asynchronous trace contract, one match/clock epoch per timeline.

Each feed starts at sequence zero. Arrival is host monotonic ns, never a
replacement for acquisition. Clock coefficients must come from an external
calibration valid over [source0, end]; error includes drift and stamping jitter.
No I/O, interpolation, deadline changes, or inferred game receipts.
"""
from typing import NamedTuple


class Clock(NamedTuple):
    name: str
    source0: int
    mono0: int
    end: int
    numerator: int
    denominator: int
    error_ns: int


class Event(NamedTuple):
    feed: str
    seq: int
    clock: str
    acquired_ns: int
    arrival_ns: int
    payload: object


class Reading(NamedTuple):
    event: Event
    low: int
    high: int

    @property
    def delay(self):
        return self.event.arrival_ns-self.high, self.event.arrival_ns-self.low


class Batch(NamedTuple):
    request: int                 # explicit request sequence, not the batch ID
    edges: tuple                 # ordered (keysym, down) pairs across both slots
    held: tuple                  # dispatcher's own post-batch key set
    success: bool


class Receipt(NamedTuple):
    batch: int                   # dispatch sequence
    index: int                   # zero-based position within that batch
    key: tuple                   # echo both keysym and press/release
    result: str                  # explicit game-side 'consumed' or 'dropped'


class Sample(NamedTuple):
    held: tuple                  # complete two-slot snapshot at game input poll
    pressed: tuple
    released: tuple
    receipts: tuple              # only dispositions observed at this poll


class Comparison(NamedTuple):
    actions: object
    dispatch: object
    sampled: object
    delivery: object             # in batch order; None means no batch record


def _nat(*values):
    return all(type(x) is int and x >= 0 for x in values)


def timeline(events, clocks, cutoff_ns):
    """Replay arrival order, retaining the original stamp and outward-rounded bounds."""
    if not _nat(cutoff_ns):
        raise ValueError('cutoff')
    result, previous = {}, {}
    for e in events:
        if not _nat(e.arrival_ns):
            raise ValueError('arrival')
        if e.arrival_ns > cutoff_ns:
            continue
        c = clocks.get(e.feed)
        if (not c or not c.name or e.clock != c.name or not _nat(*c[1:], e.seq, e.acquired_ns)
                or not c.numerator or not c.denominator or not c.source0 <= e.acquired_ns <= c.end):
            raise ValueError('unmapped acquisition')
        seq, stamp, arrival = previous.get(e.feed, (-1, -1, -1))
        if e.seq != seq+1 or e.acquired_ns <= stamp or e.arrival_ns < arrival:
            raise ValueError('gap, duplicate or reordered feed')
        delta, remainder = divmod((e.acquired_ns-c.source0)*c.numerator, c.denominator)
        low = c.mono0+delta-c.error_ns
        high = c.mono0+delta+bool(remainder)+c.error_ns
        if low < 0 or high > e.arrival_ns:
            raise ValueError('acquisition not bounded before arrival')
        result[e.feed, e.seq] = Reading(e, low, high)
        previous[e.feed] = e.seq, e.acquired_ns, e.arrival_ns
    return result


def _edge(key):
    return (isinstance(key, tuple) and len(key) == 2 and isinstance(key[0], str)
            and bool(key[0]) and type(key[1]) is bool)


def _keys(keys):
    return (isinstance(keys, tuple) and all(isinstance(k, str) and k for k in keys)
            and len(set(keys)) == len(keys))


def _consistent(sample, edge):
    key, down = edge
    changed, opposite = (sample.pressed, sample.released) if down else (sample.released, sample.pressed)
    return (key in changed and key not in opposite and (key in sample.held) == down)


def compare(records, batch, tick):
    """Report one explicit batch and one exact game tick, not latest-known state."""
    if not _nat(batch, tick):
        raise ValueError('sequence')
    sent = records.get(('dispatch', batch))
    poll = records.get(('game', tick))
    sampled = poll.event.payload if poll else None
    if poll and (not isinstance(sampled, Sample) or not all(map(_keys, sampled[:3]))):
        raise ValueError('invalid game state')
    if not sent:
        return Comparison(None, None, sampled, None)
    data = sent.event.payload
    if (not isinstance(data, Batch) or not _keys(data.held) or not isinstance(data.edges, tuple)
            or not _nat(data.request) or type(data.success) is not bool
            or not all(map(_edge, data.edges)) or len(set(data.edges)) != len(data.edges)):
        raise ValueError('invalid dispatch')
    request = records.get(('request', data.request))
    actions = request.event.payload if request else None
    if request and (not isinstance(actions, tuple) or len(actions) != 2 or not _nat(*actions)
                    or max(actions) > 8):
        raise ValueError('action pair')
    if request and request.high >= sent.low:
        actions = None
    outcomes = ['unknown']*len(data.edges)
    seen = set()
    for (feed, seq), reading in records.items():
        if feed != 'game' or seq > tick:
            continue
        sample = reading.event.payload
        if not isinstance(sample, Sample) or not isinstance(sample.receipts, tuple):
            raise ValueError('invalid poll')
        for receipt in sample.receipts:
            if not isinstance(receipt, Receipt) or not _nat(receipt.batch, receipt.index):
                raise ValueError('edge id')
            if receipt.batch != batch:
                continue
            i = receipt.index
            if (i in seen or i >= len(data.edges) or not _edge(receipt.key) or data.edges[i] != receipt.key
                    or receipt.result not in ('consumed', 'dropped')):
                raise ValueError('duplicate or conflicting receipt')
            seen.add(i)
            if seq == tick and sent.high < poll.low:
                if receipt.result == 'dropped' or _consistent(sampled, receipt.key):
                    outcomes[i] = receipt.result
    return Comparison(actions, data, sampled, tuple(outcomes))
