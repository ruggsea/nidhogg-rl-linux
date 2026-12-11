"""Offline unit tests for code_pau/league/slots.py."""
import os
import random
import unittest

import numpy as np

from league import fsm, slots


class SlotsTest(unittest.TestCase):
    def test_line_cap_and_constants(self):
        p = os.path.join(os.path.dirname(slots.__file__), "slots.py")
        with open(p) as fh:
            lines = len(fh.read().splitlines())
        self.assertLessEqual(lines, 300)
        self.assertEqual(slots.HOLD_MS, 80)

    def test_dynamic_dir_of_slot_both_sides(self):
        dir_of, end_of, end_slot = slots.bind_match_dirs({1: 936.7, 2: 1063.0})
        self.assertEqual(dir_of, {1: 1, 2: -1})
        self.assertEqual(end_of, {1: 32, 2: 26})
        self.assertEqual(end_slot, {32: 1, 26: 2})
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 20], end_slot), 1)
        self.assertEqual(fsm.has_ended([29, 28, 27, 26, 20], end_slot), 2)

        dir_of2, end_of2, end_slot2 = slots.bind_match_dirs({1: 1063.0, 2: 936.7})
        self.assertEqual(dir_of2, {2: 1, 1: -1})
        self.assertEqual(end_of2, {2: 32, 1: 26})
        self.assertEqual(end_slot2, {32: 2, 26: 1})
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 20], end_slot2), 2)
        self.assertEqual(fsm.has_ended([29, 28, 27, 26, 20], end_slot2), 1)

        with self.assertRaises(ValueError):
            slots.bind_match_dirs({1: 936.7, 2: 940.0})

    def test_pbrs_terminal_boundary_and_room33(self):
        self.assertEqual(slots.arena_d(33, 1), 0)
        self.assertEqual(slots.arena_d(33, -1), 0)
        gamma = 0.999
        path = [(29, 30, False), (30, 31, False), (31, 32, False), (32, 20, True)]
        disc_sum = sum((gamma ** t) * slots.pbrs_room_reward(r0, r1, 1, done=d, gamma=gamma)
                       for t, (r0, r1, d) in enumerate(path))
        self.assertAlmostEqual(disc_sum, 0.0, places=9)
        self.assertAlmostEqual(slots.pbrs_room_reward(32, 32, 1, done=True, gamma=gamma), -0.45, places=9)

    def test_action_keys_canonical_mapping(self):
        self.assertEqual(slots.action_keys(1, "advance", 1), (("d",), ()))
        self.assertEqual(slots.action_keys(1, "advance", -1), (("a",), ()))
        self.assertEqual(slots.action_keys(1, "retreat", 1), (("a",), ()))
        self.assertEqual(slots.action_keys(2, "advance", -1), (("Left",), ()))
        self.assertEqual(slots.action_keys(2, "advance", 1), (("Right",), ()))
        self.assertEqual(slots.action_keys(2, "advance_attack", -1), (("Left", "m"), ("m",)))
        self.assertEqual(slots.action_keys(1, "jump", 1), (("g",), ("g",)))

    def test_mirror_invariance_obs_and_scripted(self):
        p1_left = {"x": 936.7, "y": 192.0, "facing": 1.0}
        p2_right = {"x": 1063.0, "y": 192.0, "facing": -1.0}
        obs_a = slots.canonical_obs(1, 1, p1_left, p2_right, room_idx=30, arrow_owner=1, t_remaining=45.0, t_max=90.0)

        p2_mir = {"x": fsm.X_MAX - 936.7, "y": 192.0, "facing": -1.0}
        p1_mir = {"x": fsm.X_MAX - 1063.0, "y": 192.0, "facing": 1.0}
        obs_b = slots.canonical_obs(2, -1, p2_mir, p1_mir, room_idx=28, arrow_owner=2, t_remaining=45.0, t_max=90.0)

        np.testing.assert_allclose(obs_a, obs_b, atol=1e-6)
        for step in range(20):
            self.assertEqual(slots.scripted_action(obs_a, step), slots.scripted_action(obs_b, step))

    def test_dispatcher_atomic_batching_hold_ms_and_impulsive(self):
        sent = []
        disp = slots.SlotDispatcher(pid=1234, hold_ms=80, send_fn=lambda cmds: sent.append(list(cmds)))
        dir_of = {1: 1, 2: -1}

        c0 = disp.apply({1: "advance", 2: "advance_attack"}, dir_of, now=0.000)
        self.assertEqual(c0, ["kd d", "kd Left", "kd m"])

        # At t=0.050 (< 80 ms), neither 'd' nor 'm' may release yet; 'a' is blocked while 'd' is held.
        c1 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.050)
        self.assertEqual(c1, [])
        self.assertEqual(disp.held, {1: {"d"}, 2: {"Left", "m"}})

        # At t=0.085 (>= 80 ms), 'd' and impulsive 'm' release, 'a' engages cleanly, 'm' stays off.
        c2 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.085)
        self.assertEqual(c2, ["ku d", "ku m", "kd a"])
        self.assertEqual(disp.held, {1: {"a"}, 2: {"Left"}})
        self.assertFalse({"a", "d"}.issubset(disp.held[1]))

        # At t=0.150, re-selecting advance_attack re-triggers 'kd m'.
        c3 = disp.apply({1: "retreat", 2: "advance_attack"}, dir_of, now=0.150)
        self.assertEqual(c3, ["kd m"])

        crel = disp.release_all()
        self.assertEqual(set(crel), {"ku Left", "ku a", "ku m"})
        self.assertEqual(disp.held, {1: set(), 2: set()})

    def test_choose_slots_balanced_and_mirror(self):
        self.assertEqual(slots.choose_slots(mirror=True), (1, 2))
        rng = random.Random(42)
        picks = [slots.choose_slots(rng=rng)[0] for _ in range(200)]
        self.assertGreater(picks.count(1), 70)
        self.assertGreater(picks.count(2), 70)

    def test_norm_face_handles_none_nan_and_out_of_range(self):
        for bad in (None, float("nan"), float("inf"), 2.5, -2.5):
            obs = slots.canonical_obs(
                1, -1, {"x": 950.0, "y": 192.0, "facing": bad},
                {"x": 1050.0, "y": 192.0, "facing": -1.0}, room_idx=29,
            )
            self.assertTrue(np.isfinite(obs).all())
            self.assertEqual(float(obs[4]), 0.0)
            self.assertEqual(float(obs[5]), 1.0)


if __name__ == "__main__":
    unittest.main()
