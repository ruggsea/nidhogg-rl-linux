"""Causal prototype for saved fighter records and RGB frames. No game I/O."""
import math

import numpy as np

from league import fsm, slots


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

    def step(self, t, pair, sources=(0, 1)):
        if not math.isfinite(t) or t <= self.time:
            raise ValueError('repeated or out-of-order acquisition')
        self.time = t
        records = [fsm.decode_record(z) if z and any(z) else None for z in pair]
        # Reject aliases before either slot can mutate its identity.
        duplicate = (sources[0] == sources[1] or
                     (all(records) and records[0]['id'] == records[1]['id']))
        for s, rec in enumerate(records):
            if duplicate or (rec and rec['id'] == self.ids[1-s]):
                rec = None
            self.xy[s] = self._observe(s, rec, sources[s])
            self.misses[s] = self.misses[s] + 1 if self.xy[s] is None else 0
            self.retry[s] = self.misses[s] in (20, 45, 75)
            self.uncertain[s] = self.xy[s] is None and self.ids[s] not in self.retired

    def _observe(self, s, rec, source):
        old = self.ids[s]
        previous = self.candidate[s]
        self.candidate[s] = None
        if rec is None:
            return None
        rid = rec['id']
        kind = (155, 244)[s]
        same_type = rec['type'] == kind
        live = same_type and rec['dw1'] == fsm.LIVE_DW1 and fsm.sane(rec)
        if rid in self.retired:
            return None
        if live and rid == old:
            self.loss[s] = False
            self.source[s] = source
            return rec['x'], rec['y']

        # Only the trusted address can witness destruction. A dead decoy of
        # the right type but a different ID is not a destruction marker for A.
        if old is not None and old not in self.retired:
            if source != self.source[s]:
                return None
            overwritten = rec['type'] not in (155, 244) and rid != old
            zero = rec['dw1'] == 0 and ((same_type and rid == old) or overwritten)
            # Require a second acquisition and displacement of the trusted ID.
            if not (self.loss[s] and rid != old and (zero or live)):
                self.loss[s] = zero
                return None
            self.retired.add(old)
            self.deaths[s] += 1
            self.loss[s] = False

        if not live:
            return None
        key = (source, rid)
        if previous != key:
            self.candidate[s] = key
            return None
        self.ids[s] = rid
        self.source[s] = source
        return rec['x'], rec['y']


def _masks(rgb):
    # Same colour bounds as s0_measure.arrow_and_dir_frame. Keep both masks
    # separate so competing arrows cannot win by a one-pixel majority.
    r, g, b = rgb.transpose(2, 0, 1)
    return ((r > 230) & (g > 230) & (b < 60),
            (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90))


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
