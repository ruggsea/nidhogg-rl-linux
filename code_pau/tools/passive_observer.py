"""Offline passive observer protocol. No live source, game access or control API."""
from collections import deque
from contextlib import ExitStack, contextmanager
import json
from math import ceil, isfinite
import signal
import struct
import time
from types import MappingProxyType
from typing import NamedTuple

NS = 1_000_000_000
HZ = 60
RGB_SIZE = 320 * 200 * 3

# Synthetic fixtures only. Neither reference is loaded from the trace.
FIXTURE_MAP = MappingProxyType({28: ((600, 48), (800, 48), (600, 176))})
FIXTURE_EDGE = MappingProxyType({28: ((560, 0), 1, ((40, 48), (240, 48), (40, 176)))})


class Stop(Exception):
    pass


class Acquisition(NamedTuple):
    seq: int
    acquired_ns: int
    clock: str
    value: object


@contextmanager
def _bounded(seconds):
    """Fixture only: POSIX main thread, interruptible I/O. Never steal an existing timer."""
    def timeout(*_):
        raise Stop('wall_deadline')

    if any(signal.getitimer(signal.ITIMER_REAL)):
        raise Stop('timer_busy')
    prior = signal.signal(signal.SIGALRM, timeout)
    started = time.monotonic()
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
        if time.monotonic() - started >= seconds:
            raise Stop('wall_deadline')
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, prior)


def _visible_marks(marks):
    if not marks or len(marks) != 3:
        return False
    if any(p is None or len(p) != 2 or not (0 <= p[0] < 320 and 0 <= p[1] < 200) for p in marks):
        return False
    (a, b), (c, d), (e, f) = marks
    return (c-a)*(f-b) != (e-a)*(d-b)


def calibrate(survey, room, marks, boundary=None):
    """Native pixels, no zoom: three separately surveyed, noncollinear landmarks.

    Order is by landmark identity, never distance from either candidate fighter.
    Any missing landmark, disagreement or unregistered room means unknown.
    """
    world = survey.get(room)
    if not world or len(world) != 3 or not _visible_marks(marks) or not boundary:
        return None
    # An external boundary observation must fix the origin and scale independently.
    if room not in boundary:
        return None
    (ox, oy), scale, pixels = boundary[room]
    if scale != 1 or tuple((x+ox, y+oy) for x, y in pixels) != tuple(world):
        return None
    offsets = {(x-u, y-v) for (x, y), (u, v) in zip(world, marks)}
    if len(offsets) == 1:
        origin = offsets.pop()
        if all(map(isfinite, origin)):
            return origin
    return None


def fixture_marks(rgb):
    """Require one pure red, green and blue pixel each, in identity order."""
    points = [None]*3
    i = rgb.find(b'\xff')
    while i >= 0:
        pixel, channel = divmod(i, 3)
        colour = rgb[3*pixel:3*pixel+3]
        if points[channel] is not None or colour.count(0) != 2:
            return None
        points[channel] = (pixel % 320, pixel // 320)
        i = rgb.find(b'\xff', i+1)
    return None if None in points else points


class _Frame(dict):
    """Keep the pixel source outside JSON. Reopen saved frames even after reload."""
    def camera(self):
        rgb = self.pixels
        if not isinstance(rgb, bytes):
            path, index = rgb
            if self['seq'] != index or self['frame'] != [index*RGB_SIZE, RGB_SIZE]:
                raise ValueError('frame mismatch')
            with path.open('rb') as video:
                video.seek(index*RGB_SIZE)
                rgb = video.read(RGB_SIZE)
        if len(rgb) != RGB_SIZE or self['room'] not in FIXTURE_MAP:
            raise ValueError('missing reference')
        marks = fixture_marks(rgb)
        if self['black'] is True:
            if self['marks'] is not None or self['origin'] is not None or max(rgb) > 5:
                raise ValueError('false wipe')
            return None
        origin = calibrate(FIXTURE_MAP, self['room'], marks, FIXTURE_EDGE)
        if (self['black'] is not False or origin is None or tuple(self['origin']) != origin
                or list(map(tuple, self['marks'])) != marks):
            raise ValueError('camera mismatch')
        return origin


def verify(rows, boxes, predictions, *, center=None, index=None):
    """Score only inside a freshly checked event window. Detached rows are unknown."""
    index = center if index is None else index
    if type(center) is not int or type(index) is not int:
        return None, None
    bounds = window(rows, center)
    if bounds is None or not bounds[0] <= index <= bounds[1]:
        return None, None
    try:
        origin = rows[index].camera()
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return None, None

    def inside(box, point):
        if origin is None or box is None or point is None:
            return None
        x, y = point[0]-origin[0], point[1]-origin[1]
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]
    return tuple(inside(boxes[i], predictions[i]) for i in (0, 1))


def _schedule(i):
    feeds = ('state', 'frame', 'pin1', 'pin2', 'inputs', 'candidates')
    return feeds + (('decision',) if i % 4 == 0 else ()) + ('state_end',)


def _pair(values):
    # The offline format encodes the nine action IDs in league/slots.py.
    return (isinstance(values, (list, tuple)) and len(values) == 2
            and all(type(value) is int and 0 <= value < 9 for value in values))


def _complete(row, i, last, start):
    if type(start) is not int or start < 0 or row['start_ns'] != start or row['seq'] != i:
        return False
    deadline = start + (i+1)*NS//HZ
    if type(row['deadline_ns']) is not int or row['deadline_ns'] != deadline:
        return False
    if row['black'] is True:
        if row['origin'] is not None or row['marks'] is not None:
            return False
    elif (row['black'] is not False or not _visible_marks(row['marks']) or not row['origin']
          or len(row['origin']) != 2 or not all(map(isfinite, row['origin']))):
        return False
    feeds = _schedule(i)
    if set(row['source']) != set(feeds) or set(row['times']) != set(feeds) | {'calibration'}:
        return False
    if any(row.get(name) is None for name in feeds) or ('decision' in row) != (i % 4 == 0):
        return False
    if tuple(row['state']) != (row['match'], row['room'], True) or row['state_end'] != row['state']:
        return False
    if row['frame'] != [i*RGB_SIZE, RGB_SIZE] or not _pair(row['inputs']):
        return False
    if i % 4 == 0:
        d = row['decision']
        if d['index'] != i//4 or not _pair(d['actions']) or not 0 < d['tick_ns'] < float('inf'):
            return False
    for rec in (row['pin1'], row['pin2'], *row['candidates']):
        if not rec['address'] or len(rec['raw']) != 1024:
            return False
        if struct.unpack_from('<II', bytes.fromhex(rec['raw']), 180) != (rec['id'], rec['type']):
            return False
    # Keep decision history across the three intervening frame-only rows.
    previous = start + i*NS//HZ
    for name in feeds:
        if name == 'pin1':
            begin, end = row['times']['calibration']
            if type(begin) is not int or type(end) is not int or not previous <= begin <= end:
                return False
            previous = end
        a, b = row['times'][name]
        seq, acquired = row['source'][name]
        if any(type(v) is not int for v in (a, b, seq, acquired)):
            return False
        if seq != (i//4 if name == 'decision' else i) or acquired <= last.get(name, -1):
            return False
        if not previous <= a <= acquired <= b < row['deadline_ns']:
            return False
        previous = b
    last.update((name, row['source'][name][1]) for name in feeds)
    return True


def _on_time(row, receipt):
    return type(receipt) is int and row['times']['state_end'][1] <= receipt < row['deadline_ns']


def window(rows, center):
    """Incomplete rows, including missing timing or frame indexes, cannot be scored."""
    try:
        return _window(rows, center)
    except (OSError, KeyError, IndexError, TypeError, ValueError, OverflowError, struct.error):
        return None


def _window(rows, center):
    if center < 0 or center >= len(rows):
        return None
    if 'accepted_ns' not in rows[center]:
        return None
    at = rows[center]['source']['frame'][1]
    left = right = center
    while left and rows[left]['source']['frame'][1] > at-2*NS:
        left -= 1
    while right+1 < len(rows) and rows[right]['source']['frame'][1] < at+2*NS:
        right += 1
    if rows[left]['source']['frame'][1] > at-2*NS or rows[right]['source']['frame'][1] < at+2*NS:
        return None
    last = {}
    for i, row in enumerate(rows[left:right+1], left):
        if row['seq'] != i or row['match'] != rows[center]['match'] or row['drops']:
            return None
        if not _on_time(row, row.get('accepted_ns')):
            return None
        if not isinstance(row, _Frame) or not _complete(row, i, last, rows[0]['start_ns']):
            return None
        row.camera()
    return left, right


def _record(item):
    address, raw = item
    if not address or len(raw) != 512:
        raise Stop('incomplete_record')
    rid, kind = struct.unpack_from('<II', raw, 0xB4)
    return dict(address=address, id=rid, type=kind, raw=raw.hex())


class Observer:
    """Single producer. Source clock, acquisition brackets and delay units are ns.

    read(name) returns an Acquisition stamped at production, never on dequeue.
    This synchronous prototype refuses asynchronous feeds outside the read bracket.
    """
    def __init__(self, source, survey, recorder_p95_ns, write, *, boundary=None,
                 clock=time.monotonic_ns, cpu=time.process_time_ns):
        if not isfinite(recorder_p95_ns) or recorder_p95_ns <= 0:
            raise ValueError('missing matched recorder timing')
        self.source, self.survey, self.write = source, survey, write
        self.reference = recorder_p95_ns
        self.boundary = boundary
        self.receipts = []
        self.last_acquired = {}
        self.clock, self.cpu = clock, cpu
        self.start = self.last = clock()
        self.cpu_start = cpu()
        self.cpu_wall = self.start
        self.ticks = deque(maxlen=150)
        self.seq = self.drops = self.match = 0
        self.stopped = None
        self.slowest = {}

    @property
    def phase(self):
        return self._phase

    @phase.setter
    def phase(self, name):
        now = time.monotonic_ns()
        elapsed = now - self._phase_start
        if elapsed > self._slow_ns:
            self._slow_phase, self._slow_ns = self._phase, elapsed
        self._phase, self._phase_start = name, now

    def _time(self):
        now = self.clock()
        if now < self.last:
            raise Stop('clock_reversed')
        if now-self.start >= 300*NS:
            raise Stop('time_limit')
        self.last = now
        return now

    def sample(self):
        if self.stopped:
            raise Stop(self.stopped)
        start, cpu = time.monotonic_ns(), time.thread_time_ns()
        self._phase, self._phase_start = 'capture', start
        self._slow_phase, self._slow_ns = 'capture', 0
        try:
            with _bounded(1/HZ):
                row, after = self._capture()
            row['accepted_ns'] = after
            self.receipts.append(after)
            self.seq += 1
        except Stop as exc:
            self.stopped = str(exc)
            raise
        except Exception as exc:
            self.stopped = 'source_failure'
            raise Stop(self.stopped) from exc
        finally:
            final_phase = self.phase
            self.phase = 'completed'
            elapsed = self._phase_start - start
            if elapsed > self.slowest.get('wall_ns', 0) or self.stopped:
                self.slowest = dict(seq=self.seq if self.stopped else self.seq-1,
                                    wall_ns=elapsed, thread_ns=time.thread_time_ns()-cpu,
                                    slow_phase=self._slow_phase, slow_ns=self._slow_ns,
                                    phase=final_phase if self.stopped else 'completed')
            if self.stopped == 'wall_deadline':
                print('wall_deadline', self.slowest, flush=True)

    def _capture(self):
        n = self.seq
        due = self.start + n*NS//HZ
        end = self.start + (n+1)*NS//HZ
        now = self._time()
        if now < due or now >= end:
            self.drops += 1
            raise Stop('frame_drop')
        times, stamps = {}, {}

        def read(name):
            self.phase = name
            a = self._time()
            data = self.source.read(name)
            b = self._time()
            times[name] = (a, b)
            if not isinstance(data, Acquisition) or data.value is None:
                self.drops += 1
                raise Stop('missing_feed:'+name)
            expected = n//4 if name == 'decision' else n
            if data.seq != expected or b >= end:
                self.drops += 1
                raise Stop('deadline' if b >= end else 'lost_sync:'+name)
            if (data.clock != 'monotonic_ns' or type(data.acquired_ns) is not int
                    or not a <= data.acquired_ns <= b):
                self.drops += 1
                raise Stop('source_time:'+name)
            stamps[name] = (data.seq, data.acquired_ns)
            return data.value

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
        self.phase = 'calibration'
        marks = self.source.locate(rgb, room)
        origin = calibrate(self.survey, room, marks, self.boundary)
        times['calibration'] = (a, self._time())
        # An intact black wipe has time but no visible camera reference.
        if origin is None and (room not in self.survey or max(rgb) > 5):
            raise Stop('uncalibrated')
        row = _Frame(seq=n, start_ns=self.start, black=origin is None,
                     match=match, room=room, times=times, lag_ns=now-due,
                     state=state, frame=[n*RGB_SIZE, RGB_SIZE],
                     marks=marks, origin=origin, drops=self.drops, source=stamps, deadline_ns=end)
        row.pixels = bytes(rgb)
        for name in ('pin1', 'pin2'):
            row[name] = _record(read(name))
        row['inputs'] = read('inputs')
        if not _pair(row['inputs']):
            raise Stop('missing_inputs')
        row['candidates'] = [_record(z) for z in read('candidates')]
        if n % 4 == 0:
            index, elapsed, actions = read('decision')
            if index != n//4 or not isfinite(elapsed) or elapsed <= 0 or not _pair(actions):
                raise Stop('decision_sync')
            row['decision'] = dict(index=index, tick_ns=elapsed, actions=actions)
            self.ticks.append(elapsed)
        row['state_end'] = read('state_end')
        if row['state_end'] != (match, room, True):
            raise Stop('state_changed')
        self.phase = 'validate'
        if not _complete(row, n, self.last_acquired, self.start):
            raise Stop('incomplete_schedule')
        row['sample_ns'] = self._time()-now
        try:
            self.phase = 'write'
            self.write(row, rgb)
            self.phase = 'after_write'
        except OSError as exc:
            raise Stop('write') from exc
        after = self._time()
        if after >= end:
            self.drops += 1
            raise Stop('write_deadline')
        if after-self.cpu_wall >= NS:
            cpu = self.cpu()
            if cpu-self.cpu_start > after-self.cpu_wall:
                raise Stop('cpu')
            self.cpu_start, self.cpu_wall = cpu, after
        if after-self.start >= 10*NS and len(self.ticks) == 150:
            p95 = sorted(self.ticks)[ceil(.95*len(self.ticks))-1]
            if 10*p95 > 11*self.reference:
                raise Stop('p95')
        return row, after


def validated_rows(out):
    """The trace is provisional. No complete receipt means no usable windows."""
    try:
        status = json.loads((out/'stop.json').read_text())
        if status['fixture'] is not True or status['reason'] != 'fixture_end' or status['drops'] != 0:
            return []
        rows = list(map(json.loads, (out/'trace.jsonl').read_text().splitlines()))
        if (len(rows) != status['rows'] or len(rows) != len(status['receipts']) or
                (out/'blind.rgb').stat().st_size != len(rows)*RGB_SIZE):
            return []
    except (OSError, KeyError, TypeError, ValueError):
        return []
    last = {}
    for i, (data, receipt) in enumerate(zip(rows, status['receipts'])):
        try:
            row = _Frame(data)
            row.pixels = (out/'blind.rgb', i)
            if not _complete(row, i, last, status['start_ns']):
                return []
            if not _on_time(row, receipt) or row.get('accepted_ns', receipt) != receipt:
                return []
            row.camera()
        except (OSError, KeyError, IndexError, TypeError, ValueError, OverflowError, struct.error):
            return []
        row['accepted_ns'] = receipt
        rows[i] = row
    return rows


def observe(out, source, survey, recorder_p95_ns, *, fixture=False, boundary=None):
    """Short synthetic dry run only. No live mode."""
    if not fixture:
        raise ValueError('fixture only')
    with _bounded(1):
        out.mkdir(mode=0o700, exist_ok=False)

    def write(row, rgb):
        obs.phase = 'encode'
        data = (json.dumps(row, allow_nan=False)+'\n').encode()
        obs.phase = 'rgb_write'
        if video.write(rgb) != len(rgb):
            raise Stop('short_write')
        obs.phase = 'trace_write'
        if trace.write(data) != len(data):
            raise Stop('short_write')

    obs = None
    reason = 'fixture_end'
    try:
        stack = ExitStack()
        try:
            with _bounded(1):
                video = stack.enter_context((out/'blind.rgb').open('xb', buffering=0))
                trace = stack.enter_context((out/'trace.jsonl').open('xb', buffering=0))
                obs = Observer(source, survey, recorder_p95_ns, write, boundary=boundary,
                               clock=source.clock, cpu=source.cpu)
            for i in range(241):
                source.now = obs.start + i*NS//HZ
                obs.sample()
        finally:
            with _bounded(1):
                stack.close()
    except Stop as exc:
        reason = str(exc)
    except OSError:
        reason = 'write'
    result = dict(fixture=True, reason=reason, rows=obs.seq if obs else 0,
                  diagnostic=obs.slowest if obs else None,
                  drops=obs.drops if obs else 0, recorder_p95_ns=recorder_p95_ns)
    with _bounded(1):
        with (out/'stop.json').open('x') as handle:
            json.dump(dict(result, start_ns=obs.start if obs else None,
                       receipts=obs.receipts if obs else []), handle)
    if reason != 'fixture_end':
        raise Stop(f"{reason}: {result['diagnostic']}")
    return result
