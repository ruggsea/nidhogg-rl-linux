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
    success: bool                # sender report only; failure does not prove a drop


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
    tick: int                    # independent game counter, not transport sequence


class Comparison(NamedTuple):
    actions: object
    dispatch: object
    sampled: object
    delivery: object             # in batch order; None means no batch record
    issues: tuple                # history conflicts; never rewrite sampled evidence


def _nat(*values):
    return all(type(x) is int and x >= 0 for x in values)


def timeline(events, clocks, cutoff_ns):
    """Replay arrival order, retaining the original stamp and outward-rounded bounds."""
    if not _nat(cutoff_ns):
        raise ValueError('cutoff')
    result, previous = {}, {}
    last_tick = -1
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
        if e.feed == 'game':
            p = e.payload
            if (not isinstance(p, Sample) or not _nat(p.tick) or p.tick <= last_tick
                    or not all(map(_keys, p[:3])) or not isinstance(p.receipts, tuple)):
                raise ValueError('invalid game state or tick')
            last_tick = p.tick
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


def _dispatch_order(records):
    pending = {}
    for (feed, seq), reading in records.items():
        if feed != 'dispatch':
            continue
        data = reading.event.payload
        if (not isinstance(data, Batch) or not _keys(data.held) or not isinstance(data.edges, tuple)
                or not _nat(data.request) or type(data.success) is not bool
                or not all(map(_edge, data.edges)) or len(set(data.edges)) != len(data.edges)):
            raise ValueError('invalid dispatch')
        for i, (key, _) in enumerate(data.edges):
            pending.setdefault(key, {})[seq, i] = None
    return pending


def _history(records, tick):
    """Check every batch up to this poll. Each physical key has its own history."""
    pending = _dispatch_order(records)
    seen, issues, blocked = set(), set(), set()
    prior = None
    for (feed, _), reading in records.items():
        if feed != 'game':
            continue
        sample = reading.event.payload
        if sample.tick > tick:
            break
        if prior and sample.tick != prior.tick+1:
            issues.add('tick_gap')
        if prior:
            expected = (set(prior.held) - set(sample.released)) | set(sample.pressed)
            conflict = ((expected ^ set(sample.held)) | (set(prior.held) & set(sample.pressed))
                        | (set(sample.released) - set(prior.held)))
            for key in conflict:
                issues.add('state:'+key)
                blocked.add(key)
        claims, results = {}, {}
        for r in sample.receipts:
            if (not isinstance(r, Receipt) or not _nat(r.batch, r.index) or not _edge(r.key)
                    or r.result not in ('consumed', 'dropped')):
                raise ValueError('invalid receipt')
            edge = (r.batch, r.index)
            sent = records.get(('dispatch', r.batch))
            key = r.key[0]
            if edge in seen or (sent and (edge not in pending.get(key, {})
                                         or sent.event.payload.edges[r.index] != r.key)):
                raise ValueError('duplicate or conflicting receipt')
            seen.add(edge)
            if r.result == 'consumed':
                if sent and not sent.event.payload.success:
                    issues.add('dispatch_conflict:'+key)
                    blocked.add(key)
                if key in claims:
                    issues.add('duplicate:'+key)
                    blocked.add(key)
                claims[key] = edge
            if not sent or sent.high >= reading.low:
                issues.add('uncertain:'+key)
                blocked.add(key)
            elif r.result == 'dropped':
                results[edge] = 'dropped'
                del pending[key][edge]
        for key, edge in claims.items():
            if edge not in pending.get(key, {}):
                continue
            # A drop clears only its own edge, never an older unconfirmed dispatch.
            if edge != next(iter(pending[key])):
                issues.add('order:'+key)
                blocked.add(key)
            action = records['dispatch', edge[0]].event.payload.edges[edge[1]]
            if not _consistent(sample, action):
                issues.add('state:'+key)
                blocked.add(key)
            if key not in blocked and 'tick_gap' not in issues:
                results[edge] = 'consumed'
                del pending[key][edge]
        if sample.tick == tick:
            return sample, results, tuple(sorted(issues))
        prior = sample
    issues.add('missing_tick')
    return None, {}, tuple(sorted(issues))


def compare(records, batch, tick):
    """Query a dispatch sequence and an independent game tick in a timeline."""
    if not _nat(batch, tick):
        raise ValueError('sequence')
    sampled, results, issues = _history(records, tick)
    sent = records.get(('dispatch', batch))
    if not sent:
        return Comparison(None, None, sampled, None, issues)
    data = sent.event.payload
    request = records.get(('request', data.request))
    actions = request.event.payload if request else None
    if request and (not isinstance(actions, tuple) or len(actions) != 2 or not _nat(*actions)
                    or max(actions) > 8):
        raise ValueError('action pair')
    if request and request.high >= sent.low:
        actions = None
    outcomes = tuple(results.get((batch, i), 'unknown') for i in range(len(data.edges)))
    return Comparison(actions, data, sampled, outcomes, issues)
