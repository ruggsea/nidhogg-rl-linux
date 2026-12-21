"""Offline passive observer protocol. No live source, game access or control API."""
from collections import deque
import json
from math import ceil, isfinite
import struct

NS = 1_000_000_000
HZ = 60
RGB_SIZE = 320 * 200 * 3


class Stop(Exception):
    pass


def calibrate(survey, room, marks):
    """Native pixels, no zoom: three separately surveyed, noncollinear landmarks.

    Order is by landmark identity, never distance from either candidate fighter.
    Any missing landmark, disagreement or unregistered room means unknown.
    """
    world = survey.get(room)
    if not world or not marks or len(world) != 3 or len(marks) != 3:
        return None
    if any(p is None or len(p) != 2 or not (0 <= p[0] < 320 and 0 <= p[1] < 200) for p in marks):
        return None
    (a, b), (c, d), (e, f) = marks
    if (c-a)*(f-b) == (e-a)*(d-b):
        return None
    offsets = {(x-u, y-v) for (x, y), (u, v) in zip(world, marks)}
    if len(offsets) == 1:
        origin = offsets.pop()
        if all(map(isfinite, origin)):
            return origin
    return None


def verify(origin, boxes, predictions):
    """Score only after blind sprite bounds have been locked. Unknown is not a hit."""
    def inside(box, point):
        if origin is None or box is None or point is None:
            return None
        x, y = point[0]-origin[0], point[1]-origin[1]
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]
    return tuple(inside(boxes[i], predictions[i]) for i in (0, 1))


def window(rows, center):
    """Inclusive +/-2 s for either slot, after blind event/control annotation."""
    if center < 0 or center >= len(rows):
        return None
    at = rows[center]['times']['frame'][0]
    left = right = center
    while left and rows[left]['times']['frame'][0] > at-2*NS:
        left -= 1
    while right+1 < len(rows) and rows[right]['times']['frame'][0] < at+2*NS:
        right += 1
    if rows[left]['times']['frame'][0] > at-2*NS or rows[right]['times']['frame'][0] < at+2*NS:
        return None
    if any(r['seq'] != i or r['match'] != rows[center]['match'] or r['drops']
           for i, r in enumerate(rows[left:right+1], left)):
        return None
    return left, right


def _record(item):
    address, raw = item
    if not address or len(raw) != 512:
        raise Stop('incomplete_record')
    rid, kind = struct.unpack_from('<II', raw, 0xB4)
    return dict(address=address, id=rid, type=kind, raw=raw.hex())


class Observer:
    """Single producer. Source clock, acquisition brackets and delay units are ns.

    read returns (source sequence, data). Sequence must come from the source;
    relabelling a cached observation with the requested index defeats sync checks.
    """
    def __init__(self, source, survey, recorder_p95_ns, write):
        if not isfinite(recorder_p95_ns) or recorder_p95_ns <= 0:
            raise ValueError('missing matched recorder timing')
        self.source, self.survey, self.write = source, survey, write
        self.reference = recorder_p95_ns
        self.start = self.last = source.clock()
        self.cpu_start = source.cpu()
        self.cpu_wall = self.start
        self.ticks = deque(maxlen=150)
        self.seq = self.drops = self.match = 0
        self.stopped = None

    def _time(self):
        now = self.source.clock()
        if now < self.last:
            raise Stop('clock_reversed')
        if now-self.start >= 300*NS:
            raise Stop('time_limit')
        self.last = now
        return now

    def sample(self):
        if self.stopped:
            raise Stop(self.stopped)
        try:
            self._capture()
        except Stop as exc:
            self.stopped = str(exc)
            raise
        except Exception as exc:
            self.stopped = 'source_failure'
            raise Stop(self.stopped) from exc

    def _capture(self):
        n = self.seq
        due = self.start + n*NS//HZ
        end = self.start + (n+1)*NS//HZ
        now = self._time()
        if now < due or now >= end:
            self.drops += 1
            raise Stop('frame_drop')
        times = {}

        def read(name):
            a = self._time()
            stamp, value = self.source.read(name, n)
            b = self._time()
            times[name] = (a, b)
            if stamp != n or b >= end:
                self.drops += 1
                raise Stop('deadline' if b >= end else 'lost_sync:'+name)
            return value

        state = read('state')
        if state[0] == 2 and state[3:] == ('complete',):
            raise Stop('match_limit')
        match, room, safe = state
        if match > 2:
            raise Stop('match_limit')
        if safe is not True or room not in range(26, 34) or match not in (self.match, self.match+1) or match < 1:
            raise Stop('unsafe')
        self.match = match
        rgb = read('frame')
        if len(rgb) != RGB_SIZE:
            self.drops += 1
            raise Stop('short_frame')
        a = self._time()
        marks = self.source.locate(rgb, room)
        origin = calibrate(self.survey, room, marks)
        times['calibration'] = (a, self._time())
        # An intact black wipe has time but no visible camera reference.
        if origin is None and (room not in self.survey or max(rgb) > 5):
            raise Stop('uncalibrated')
        row = dict(seq=n, match=match, room=room, times=times, lag_ns=now-due,
                   marks=marks, origin=origin, drops=self.drops)
        for name in ('pin1', 'pin2'):
            value = read(name)
            row[name] = None if value is None else _record(value)
        row['inputs'] = read('inputs')
        if len(row['inputs']) != 2:
            raise Stop('missing_inputs')
        row['candidates'] = [_record(z) for z in read('candidates')]
        if n % 4 == 0:
            index, elapsed, actions = read('decision')
            if index != n//4 or not isfinite(elapsed) or elapsed <= 0 or len(actions) != 2:
                raise Stop('decision_sync')
            row['decision'] = dict(index=index, tick_ns=elapsed, actions=actions)
            self.ticks.append(elapsed)
        if read('state_end') != (match, room, True):
            raise Stop('state_changed')
        row['sample_ns'] = self._time()-now
        try:
            self.write(row, rgb)
        except OSError as exc:
            raise Stop('write') from exc
        self.seq += 1
        after = self._time()
        if after >= end:
            self.drops += 1
            raise Stop('write_deadline')
        if after-self.cpu_wall >= NS:
            cpu = self.source.cpu()
            if cpu-self.cpu_start > after-self.cpu_wall:
                raise Stop('cpu')
            self.cpu_start, self.cpu_wall = cpu, after
        if after-self.start >= 10*NS and len(self.ticks) == 150:
            p95 = sorted(self.ticks)[ceil(.95*len(self.ticks))-1]
            if 10*p95 > 11*self.reference:
                raise Stop('p95')


def observe(out, source, survey, recorder_p95_ns, *, fixture=False):
    """Only a short synthetic dry run is wired. There is no live mode."""
    if not fixture:
        raise ValueError('fixture only')
    out.mkdir(mode=0o700, exist_ok=False)
    obs = None
    reason = 'fixture_end'
    try:
        with (out/'blind.rgb').open('xb') as video, (out/'trace.jsonl').open('x') as trace:
            def write(row, rgb):
                video.write(rgb)
                trace.write(json.dumps(row, allow_nan=False)+'\n')
            obs = Observer(source, survey, recorder_p95_ns, write)
            for i in range(241):
                source.now = obs.start + i*NS//HZ
                obs.sample()
    except Stop as exc:
        reason = str(exc)
    except OSError:
        reason = 'write'
    result = dict(fixture=True, reason=reason, rows=obs.seq if obs else 0,
                  drops=obs.drops if obs else 0, recorder_p95_ns=recorder_p95_ns)
    with (out/'stop.json').open('x') as handle:
        json.dump(result, handle)
    if reason != 'fixture_end':
        raise Stop(reason)
    return result
