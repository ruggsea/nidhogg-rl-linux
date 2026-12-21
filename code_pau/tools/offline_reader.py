"""Causal prototype for saved fighter records and RGB frames. No game I/O."""
import math

import numpy as np

from league import fsm, slots
from league.reset import fighter_screen_x


class Reader:
    """One instance per match. Slots 0,1 here are yellow, orange respectively.

    Pass the original acquisition time, not the time a cached read was reused.
    A source is an address token, fixed per column in the S1 pinned recordings.
    xy=None means position unavailable; uncertain refers to death evidence only.
    """

    def __init__(self):
        self.time = -math.inf
        self.ids = [None, None]
        self.source = [None, None]
        self.xy = [None, None]
        self.deaths = [0, 0]
        self.uncertain = [True, True]
        self.retry = [False, False]
        self.misses = [0, 0]
        self.retired = set()
        self.candidate = [None, None]
        self.loss = [False, False]
        self.active_word = [None, None]
        self.conflict = False

    def step(self, t, pair, sources=(0, 1)):
        if not math.isfinite(t) or t <= self.time:
            raise ValueError('repeated or out-of-order acquisition')
        self.time = t
        records = [fsm.decode_record(z) if z and any(z) else None for z in pair]
        for rec, raw in zip(records, pair):
            if rec:
                rec['word28'] = int.from_bytes(raw[112:116], 'little')
        # Reject aliases before either slot can mutate its identity.
        duplicate = (sources[0] == sources[1] or
                     (all(records) and records[0]['id'] == records[1]['id']))
        self.conflict = duplicate or any(
            rec is not None and (rec['id'] != self.ids[s] or rec['type'] != (155, 244)[s]
                                 or rec['dw1'] != fsm.LIVE_DW1 or not fsm.sane(rec))
            for s, rec in enumerate(records))
        for s, rec in enumerate(records):
            if duplicate or (rec and rec['id'] == self.ids[1-s]):
                rec = None
            self.xy[s] = self._observe(s, rec, sources[s])
            self.misses[s] = self.misses[s] + 1 if self.xy[s] is None else 0
            self.retry[s] = self.misses[s] in (20, 45, 75)
            self.uncertain[s] = self.xy[s] is None and self.ids[s] not in self.retired

    def _observe(self, s, rec, source):
        old = self.ids[s]
        # Evidence lasts one acquisition, including on early exits for conflicts.
        previous, self.candidate[s] = self.candidate[s], None
        pending, self.loss[s] = self.loss[s], False
        active, self.active_word[s] = self.active_word[s], None
        if rec is None:
            return None
        rid = rec['id']
        kind = (155, 244)[s]
        same_type = rec['type'] == kind
        live = same_type and rec['dw1'] == fsm.LIVE_DW1 and fsm.sane(rec)
        if rid in self.retired:
            return None
        if live and rid == old:
            self.active_word[s] = rec['word28']
            self.source[s] = source
            return rec['x'], rec['y']

        # Only the trusted address can witness destruction. A dead decoy of
        # the right type but a different ID is not a destruction marker for A.
        if old is not None and old not in self.retired:
            if source != self.source[s]:
                return None
            # Empirical second field on the named fighter, not a decoded game flag.
            if (same_type and rid == old and fsm.sane(rec) and rec['dw1'] == 0
                    and active not in (None, 0xffffffff) and rec['word28'] == 0xffffffff):
                self.loss[s] = True
                return None
            overwritten = rec['dw1'] == 0 and rec['type'] not in (155, 244)
            if not (pending and rid != old and (overwritten or live)):
                return None
            self.retired.add(old)
            self.deaths[s] += 1

        if not live:
            return None
        key = (source, rid)
        if previous != key:
            self.candidate[s] = key
            return None
        self.ids[s] = rid
        self.active_word[s] = rec['word28']
        self.source[s] = source
        return rec['x'], rec['y']


def scene_motion(frames, player, xs):
    """Horizontal check at the last tick of a visible, same-room castle window."""
    if len(frames) < 2 or len(xs) != len(frames) or not np.isfinite(xs).all():
        return None, None
    colour = ('yellow', 'orange')[player-1]
    body = [fighter_screen_x(f, colour, (55, 138)) for f in frames]
    if None in body:
        return None, None
    scroll = _scroll(frames[0], frames[-1])
    if scroll is None:
        return None, None
    delta = body[-1] - body[0] - scroll
    if abs(delta) >= 30:
        return ('stale' if np.ptp(xs) <= 1 else 'moving'), delta
    return ('still' if np.ptp(xs) <= 1 else None), delta


def _scroll(first, last):
    # Vertical scenery edges (walls and pits) move with the camera.
    def edges(frame):
        return np.diff(frame[55:].mean(axis=2), axis=1).sum(axis=0)

    start, end = edges(first), edges(last)
    scores = np.correlate(end, start, 'full')
    if scores.max() <= 0 or np.count_nonzero(scores == scores.max()) != 1:
        return None
    return int(scores.argmax()) - len(start) + 1


def _masks(rgb):
    # Same colour bounds as s0_measure.arrow_and_dir_frame. Keep both masks
    # separate so competing arrows cannot win by a one-pixel majority.
    r, g, b = rgb.transpose(2, 0, 1)
    return ((r > 230) & (g > 230) & (b < 60),
            (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90))


def _camera_bounds(frame, pair):
    """Possible world-to-screen translations shared by both coloured bodies."""
    lower, upper = [], []
    for mask, rec in zip(_masks(frame[55:138]), pair):
        # Split off stray lamp pixels. Reject multiple body-sized colour groups.
        cols = np.flatnonzero(mask.any(axis=0))
        runs = np.split(cols, np.flatnonzero(np.diff(cols) > 1) + 1)
        bodies = [g for g in runs if mask[:, g].sum() > 20]
        if len(bodies) != 1:
            return None
        xs = bodies[0]
        ys = np.flatnonzero(mask[:, xs].any(axis=1)) + 55
        lower.append((rec['x'] - xs[-1], rec['y'] - ys[-1]))
        upper.append((rec['x'] - xs[0], rec['y'] - ys[0]))
    lo, hi = np.max(lower, axis=0), np.min(upper, axis=0)
    if np.all(lo <= hi):
        return lo, hi


class Reacquire:
    """Provisional pairs only: pixels cannot prove the absolute camera origin."""

    def __init__(self):
        self.previous = None
        self.last_capture = -math.inf

    def step(self, reader, room, frame, candidates, acquired):
        previous, self.previous = self.previous, None
        last, self.last_capture = self.last_capture, reader.time
        if not math.isfinite(acquired) or not last < acquired <= reader.time:
            return None
        if (room not in fsm.ARENA_ROOMS or frame is None or reader.conflict or any(reader.loss)
                or None in reader.ids or reader.retired.intersection(reader.ids)):
            return None
        if len(candidates) != 2 or candidates[0][0] == candidates[1][0]:
            return None
        pair = [fsm.decode_record(raw, addr) for addr, raw in candidates]
        if not all(fsm.sane(z) and z['dw1'] == fsm.LIVE_DW1 for z in pair):
            return None
        pair.sort(key=lambda z: z['type'])
        if [z['type'] for z in pair] != [155, 244] or [z['id'] for z in pair] != reader.ids:
            return None
        bounds = _camera_bounds(frame, pair)
        if bounds is None:
            return None
        key = (room, tuple((z['id'], z['addr']) for z in pair))
        self.previous = (key, bounds, frame)
        if previous is None or previous[0] != key:
            return None
        scroll = _scroll(previous[2], frame)
        if scroll is None:
            self.previous = None
            return None
        # Camera x moves opposite to the scenery. Do not mix rooms or poses
        # whose inferred translations disagree after removing that motion.
        lo, hi = bounds
        old_lo, old_hi = previous[1]
        shift = np.array([scroll, 0])
        if np.any(lo > old_hi - shift) or np.any(hi < old_lo - shift):
            self.previous = None
            return None
        return tuple((z['x'], z['y']) for z in pair)


class Arrow:
    """Return (owner slot, screen direction), or (0, 0) without stable evidence."""

    def __init__(self, spawn):
        x = {s: np.median(np.nonzero(mask)[1]) for s, mask in
             enumerate(_masks(spawn[55:]), 1) if mask.any()}
        try:
            self.yellow_dir = slots.bind_match_dirs(x)[0][1]
        except ValueError:
            self.yellow_dir = 0
        self.last = None
        self.time = -math.inf

    def step(self, t, frame):
        if not math.isfinite(t) or t <= self.time:
            raise ValueError('repeated or out-of-order frame')
        self.time = t
        prev, self.last = self.last, None
        if frame is not None and self.yellow_dir:
            hits = [(slot, direction) for slot, mask in enumerate(_masks(frame[:55]), 1)
                    for direction, half in zip((-1, 1), np.hsplit(mask, 2))
                    if half.sum() >= 400]
            if len(hits) == 1:
                owner, direction = hits[0]
                if direction == (self.yellow_dir if owner == 1 else -self.yellow_dir):
                    self.last = hits[0]
        return self.last if self.last and self.last == prev else (0, 0)
