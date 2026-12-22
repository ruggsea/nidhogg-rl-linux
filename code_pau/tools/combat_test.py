import unittest
from tools.combat import Combat


def player(slot, rid, sprite=445, y=160, gap=0, reason=None):
    body = dict(id=rid, body_spr=sprite, y=y, dw1=0x6fff, type=155 if slot == 1 else 244)
    return dict(slot=slot, valid=not gap, gap=gap, raw=None if gap else body, used=body, reason=reason)


class CombatTest(unittest.TestCase):
    def setUp(self):
        self.events = Combat()
        self.a = player(1, 100000)
        self.b = player(2, 100001)
        self.tick()

    def tick(self, a=None, b=None, go=0, room=29):
        return self.events.step(room, [a or self.a, b or self.b], go)

    def test_flip_and_new_animation_count_once_even_after_lookup(self):
        self.tick(go=1); self.tick(go=1)
        self.assertEqual(self.events.owner, 1)
        self.tick(go=2)
        self.assertEqual(self.tick(player(1, 100000, 297), go=2), {1: 'combat'})
        self.assertEqual(self.events.owner, 2)
        for _ in range(10):
            self.assertEqual(self.tick(player(1, 100000, 297), go=2), {})
        self.assertEqual(self.tick(player(1, 100020, reason='gap'), go=2), {})
        self.assertEqual(self.tick(player(1, 100020, 297), go=2), {})
        self.assertEqual(self.tick(player(1, 100020, 297), go=2), {1: 'combat'})

    def test_stale_arrow_and_room_change_do_not_score(self):
        for go in (2, 2, 0, 0, 1, 2, 1, 1):
            self.assertEqual(self.tick(go=go), {})
        self.assertEqual(self.events.owner, 1)
        self.assertEqual(self.tick(player(1, 100020, reason='room'), go=1, room=30), {})
        self.assertEqual(self.tick(player(1, 100020, 297, gap=1), go=1, room=30), {})
        self.assertEqual(self.tick(player(1, 100021, reason='gap'), go=1, room=30), {})

    def test_pit_requires_fall_and_disappearance(self):
        self.tick(player(1, 100000, 301, y=209))
        self.tick(player(1, 100000, 301, y=242))
        self.assertEqual(self.tick(player(1, 100000, 301, y=242, gap=1)), {1: 'fall'})
        self.assertEqual(self.tick(player(1, 100000, 301, y=242, gap=2)), {})
        self.assertEqual(self.tick(player(1, 100002)), {})
        self.assertEqual(self.tick(player(1, 100002, gap=1)), {})

    def test_fall_record_can_linger_after_exit(self):
        below = player(1, 100000, 301, y=235)
        below['used']['dw98'] = 123
        self.assertEqual(self.tick(below), {})
        below = player(1, 100000, 301, y=235)
        below['used']['dw98'] = 0xffffffff
        self.assertEqual(self.tick(below), {1: 'fall'})
        self.assertEqual(self.tick(below), {})
        self.assertEqual(self.tick(player(1, 100000, gap=1)), {})

    def test_direct_destruction_cannot_duplicate_animation(self):
        self.tick(player(1, 100000, 297))
        self.assertEqual(self.tick(player(1, 100000, 297)), {1:'combat'})
        lost = player(1, 100000, gap=1)
        lost['raw'] = dict(lost['used'], dw1=0)
        self.tick(lost)
        self.assertEqual(self.tick(player(1, 100005)), {})

    def test_simultaneous_deaths_and_reset(self):
        dead = (player(1, 100000, 297), player(2, 100001, 297))
        self.tick(*dead)
        self.assertEqual(self.tick(*dead), {1: 'combat', 2: 'combat'})
        self.assertEqual(Combat().step(29, list(dead), 0), {})
