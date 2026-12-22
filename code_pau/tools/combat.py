"""Per-match GO ownership and fighter death events, shared by live and recorded play."""

# In the Castle recordings the dead body has sprite 297 before the record disappears.
# Sprite 301 also occurs on jumps: require descent below the floor AND disappearance.
DEAD_BODY = 297
FALLING = 301


class Combat:
    def __init__(self, initial=None):
        self.room = 29 if initial else None
        self.owner = self.candidate = self.streak = 0
        self.previous = dict(initial or {})
        self.dead = set()
        self.animation = {}
        self.falling = {}
        self.destroyed = {}
        self.flip_age = 100

    def _arrow(self, hud):
        if hud not in (0, 1, 2):
            raise ValueError('invalid GO owner')
        self.flip_age += 1
        self.streak = self.streak + 1 if hud == self.candidate else 1
        self.candidate = hud
        if hud and self.streak >= 2 and self.owner != hud:
            self.owner = hud
            self.flip_age = 0

    def step(self, room, players, hud):
        """Return {victim_slot: cause}. One award per fighter life, not per lookup."""
        crossing = self.room != room
        if crossing:
            self.room = room
            self.previous.clear()
            self.animation.clear()
            self.falling.clear()
            self.destroyed.clear()
            self.candidate = self.streak = 0
            self.flip_age = 100
        self._arrow(hud)
        events = {}
        for p in players:
            s, rec, raw = p['slot'], p['used'], p['raw']
            key = (s, rec['id'])
            prev = self.previous.get(s)
            if not p['valid']:
                self.animation.pop(s, None)
                if prev is None:
                    continue
                old = (s, prev['id'])
                if p['gap'] == 1 and self.falling.pop(s, False) and old not in self.dead:
                    events[s] = 'fall'
                    self.dead.add(old)
                if (p['gap'] <= 3 and raw and raw['id'] == prev['id'] and raw['type'] == prev['type']
                        and raw['dw1'] == 0):
                    self.destroyed[s] = old
                if p['gap'] > 3:
                    self.destroyed.pop(s, None)
                continue
            old = self.destroyed.pop(s, None)
            if (old and old not in self.dead and key != old and p['reason'] is None
                    and raw and raw['id'] == rec['id']):
                self.dead.add(old)
                events[s] = 'destroyed'
            self.falling[s] = bool(prev and prev['id'] == rec['id'] and rec.get('body_spr') == FALLING
                                   and rec['y'] >= 230 and (rec['y'] > prev['y'] or
                                       (rec['y'] == prev['y'] and self.falling.get(s))))
            # The body can remain pinned below the floor after leaving play.
            if (self.falling[s] and key not in self.dead and rec.get('dw98') == 0xffffffff
                    and prev.get('dw98') not in (None, 0xffffffff)):
                self.dead.add(key)
                events[s] = 'fall'
            self.previous[s] = rec
            if rec.get('body_spr') != DEAD_BODY:
                self.animation.pop(s, None)
                continue
            # A GO change corroborates the animation immediately. The same fighter can
            # kill repeatedly without a change, so also accept consecutive death frames.
            corroborated = self.owner == 3-s and self.flip_age <= 15
            if key not in self.dead and not crossing and (corroborated or self.animation.get(s) == key):
                self.dead.add(key)
                events[s] = 'combat'
                if corroborated:
                    self.flip_age = 100
            self.animation[s] = key
        return events
