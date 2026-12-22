"""CPU position checks for S3-v11, with one diagnostic stream per match attempt."""
import json
from pathlib import Path
import time

from league import fsm, slots
from tools.combat import Combat

END_ROOMS = (26, 32)
# A verified Castle end took 25s. This evidence cutoff never extends match time.
STATS_WAIT_S = 30.0


def require_playable(room, dispatcher):
    if room not in fsm.ARENA_ROOMS or room in END_ROOMS:
        dispatcher.release_all()
        raise RuntimeError(f'unexpected room before play: {room}')


def live(rec, kind):
    return bool(rec and rec['type'] == kind and rec['dw1'] == fsm.LIVE_DW1 and fsm.sane(rec))


def unchanged(rec, previous):
    return previous is not None and all(rec[k] == previous[k] for k in ('id', 'x', 'y'))


def find_live(env, slot, bindings, *, nearby_only=False, stale=None):
    """Validate candidates before changing the pin. Never select a discarded record by ID alone."""
    from tools import identity
    old = env.ft.pinned[slot]
    kind = bindings['type_of'][slot]
    retired = getattr(env, 'retired_fighter_ids', ())

    def verified(r, candidate):
        return (live(r, kind) and r['id'] == candidate['id'] and r['addr'] == candidate['addr']
                and r['id'] not in retired and not unchanged(r, stale))

    candidates = identity.find_type_near(env.pid, old['addr'], kind)
    for attempt in range(2):
        if attempt:
            if nearby_only:
                break
            candidates = identity.find_type_anywhere(env.pid, kind)
        eligible = (c for c in candidates if c['id'] not in retired)
        for c in sorted(eligible, key=lambda x: x['id'], reverse=True)[:12]:
            if c['id'] < old['id'] or c['id'] == env.ft.pinned[3-slot]['id']:
                continue
            rec = fsm.read_record(env.pid, c['addr'])
            if not verified(rec, c):
                continue
            if (rec['addr'], rec['id']) == (old['addr'], old['id']):
                fresh = (env.ft.read().get(slot) or {}).get('rec')
            else:
                fresh = env.repin(slot, rec)
            if verified(fresh, c):
                return fresh
            env.ft.pinned[slot] = old
    return None


class Positions:
    def __init__(self, env, episode, last, bindings):
        self.env, self.last, self.bindings = env, last, bindings
        self.room = 29
        self.drops = self.rebind_ms = 0
        self.gaps = {1: 0, 2: 0}
        self.still = {1: 0, 2: 0}
        self.events = Combat(last)
        self.retired = env.retired_fighter_ids = set()
        self.causes = {1: {}, 2: {}}
        self.rooms = []
        self.awaiting = {1: False, 2: False}
        self.episode = episode
        self.end_elapsed = None
        if not all(live(last[s], bindings['type_of'][s]) for s in (1, 2)) or last[1]['id'] == last[2]['id']:
            raise RuntimeError('invalid initial fighter positions')
        out = Path(env.position_dir)
        out.mkdir(exist_ok=True)
        self.attempt = getattr(env, 'position_attempt', None) or str(time.time_ns())
        self.file = (out / f'm{episode:05d}-{self.attempt}.jsonl').open('x', buffering=1)

    def close(self):
        self.file.close()

    def finish(self, room, dispatcher, step, slot, start, limit):
        """Poll only rooms while the actor's capture thread continues recording."""
        entered = self.env.now() - start
        cutoff = entered + STATS_WAIT_S
        polls = [[room, entered]]
        try:
            dispatcher.release_all()
            if not step or room not in END_ROOMS:
                raise RuntimeError(f'unexpected room {room} without playable history')
            directions, _, winners = slots.bind_match_dirs(self.bindings['spawn_x'])
            if directions != self.bindings['dir_of'] or winners != self.bindings['end_room_slot']:
                raise RuntimeError('contradictory spawn binding')
            winner = None
            outcome = 'timeout'
            while polls[-1][1] < limit:
                elapsed = self.env.now() - start
                if elapsed < limit:
                    self.env.sleep(min(1/15, limit-elapsed))
                seen = self.env.read_room(prev=None)
                elapsed = self.env.now() - start
                polls.append([seen, elapsed])
                if seen not in (room, 20):
                    raise RuntimeError(f'unexpected end sequence {room} -> {seen}')
                if cutoff < limit and elapsed >= cutoff:
                    raise RuntimeError('end room without match stats')
                if seen == 20:
                    if elapsed < limit:
                        winner = winners[room]
                        outcome = 'win' if winner == slot else 'loss'
                    break
            self.end_elapsed = polls[-1][1]
            self.note_room(room, entered)
            if polls[-1][0] == 20:
                self.note_room(20, self.end_elapsed)
            row = dict(event='terminal', episode_id=self.episode, attempt=self.attempt, step=step,
                       learner_slot=slot, room=room, polls=polls, winner=winner, outcome=outcome,
                       masked=True, monotonic_ns=round((start+polls[-1][1])*1e9))
            self.file.write(json.dumps(row, allow_nan=False)+'\n')
            return outcome
        finally:
            self.close()

    def note_room(self, room, elapsed):
        if not self.rooms or self.rooms[-1]['room'] != room:
            self.rooms.append(dict(room=room, name=fsm.ROOM_MAP[room], elapsed_s=round(elapsed, 6)))

    def update(self, room, states, hud=0):
        self.when = round(self.env.now()*1e9) if hasattr(self, 'start') else time.monotonic_ns()
        crossing = room in fsm.ARENA_ROOMS and room != self.room
        if crossing:
            self.room = room
        self.players = []
        self.hud = hud
        if hasattr(self, 'start'):
            self.note_room(self.room, self.when / 1e9 - self.start)
        for sl in (1, 2):
            old = self.last[sl]
            kind = self.bindings['type_of'][sl]
            raw = states.get(sl, {}).get('rec')
            # A destroyed identity cannot return even if a copy moves or changes address.
            if raw and raw['id'] == old['id'] and raw['type'] == kind and raw['dw1'] == 0:
                self.retired.add(old['id'])
            if crossing or old['id'] in self.retired:
                self.awaiting[sl] = True
            rec = raw if live(raw, kind) and raw['id'] >= old['id'] else None
            if rec and (rec['id'] in self.retired or rec['id'] == self.last[3-sl]['id']):
                rec = None
            gap = self.gaps[sl] + 1
            stale = old if self.awaiting[sl] else None
            if rec and unchanged(rec, stale):
                rec = None
            same = rec and unchanged(rec, old)
            self.still[sl] = self.still[sl]+1 if same and not crossing else 0
            reason = 'room' if crossing else 'gap' if gap in (20, 45, 75) else None
            if self.still[sl] and self.still[sl] % 45 == 0:
                reason = 'stationary_check'
            rebound = False
            if reason:
                start = time.monotonic_ns()
                fresh = self.env.rebind(sl, self.bindings, nearby_only=reason != 'gap', stale=stale)
                self.rebind_ms += (time.monotonic_ns() - start) / 1e6
                if (live(fresh, kind) and fresh['id'] >= old['id'] and fresh['id'] not in self.retired
                        and fresh['id'] != self.last[3-sl]['id'] and not unchanged(fresh, stale)):
                    rec, rebound = fresh, True
            if rec and rec['id'] != old['id'] and not rebound:
                pins = getattr(getattr(self.env, 'ft', None), 'pinned', {})
                previous = pins.get(sl)
                fresh = self.env.repin(sl, rec)
                if not live(fresh, kind) or fresh['id'] != rec['id'] or fresh['id'] in self.retired:
                    if previous is not None:
                        pins[sl] = previous
                    rec = None
                else:
                    rec = fresh
            self.gaps[sl] = 0 if rec else gap
            self.drops += int(rec is None)
            if rec:
                self.awaiting[sl] = False
                self.last[sl] = rec
            used = self.last[sl]
            self.players.append(dict(slot=sl, valid=bool(rec), gap=self.gaps[sl], reason=reason,
                                     still=self.still[sl], raw=raw, used=used))
        events = self.events.step(self.room, self.players, hud)
        for p in self.players:
            cause = events.get(p['slot'])
            p.update(death=cause is not None, cause=cause)
            if cause:
                totals = self.causes[p['slot']]
                totals[cause] = totals.get(cause, 0) + 1
        if max(self.gaps.values()) >= 90:
            self.log(None, None, [], None)
            self.close()
            raise RuntimeError('position unavailable for 90 consecutive reads')
        return {s: s in events for s in (1, 2)}

    def log(self, step, learner_slot, obs, arrow):
        row = dict(episode_id=self.episode, attempt=self.attempt, step=step, monotonic_ns=self.when, room=self.room,
                   learner_slot=learner_slot, players=self.players, obs=list(map(float, obs)), go=arrow, hud_owner=self.hud)
        if step == 0 and hasattr(self, 'start'):
            row.update(start_s=self.start, spawn_x=self.bindings['spawn_x'])
        self.file.write(json.dumps(row, separators=(',', ':'), allow_nan=False) + '\n')
