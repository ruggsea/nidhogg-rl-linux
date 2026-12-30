"""Offline regression tests, including small samples of the :96 recordings."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from league import agent, fsm
from tools import sword_obs as so


class SwordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clips = json.loads(Path(__file__).with_name('sword_samples.json').read_text())

    def test_recorded_guards_and_disarm(self):
        for frame, who, guard in [(5,244,0),(15,244,1),(48,244,-1),(48,155,-1),(59,155,0),(75,155,1)]:
            with self.subTest(frame=frame,who=who):
                rows = self.clips[f'guard01/{frame}']
                self.assertEqual(so.fighter(rows, who, 1)[:2], (guard, 1))
        before, after = self.clips['parry05/15'], self.clips['parry05/24']
        self.assertEqual(so.fighter(before,244,1)[1], 1)
        self.assertEqual(so.fighter(after,244,1)[1], -1)
        self.assertEqual(so.fighter(after,155,1)[1], 1)
        self.assertEqual(so.loose(after, 996, 192, 1)[2], so.DROPPED)
        self.assertEqual(so.loose(self.clips['parry05/63'], 994, 192, 1)[2], so.FLOOR)

    def test_both_throws_and_actions(self):
        for name,who in [('throw02/24',155), ('throw03/40',244)]:
            rows=self.clips[name]
            self.assertEqual(so.fighter(rows,who,1)[1], -1)
            self.assertEqual(so.loose(rows,960,192,1)[2], so.FLYING)
        self.assertEqual(so.fighter(self.clips['throw02/30'],244,1)[4], -1)
        self.assertEqual(so.fighter(self.clips['throw02/48'],155,1)[5], 1)
        self.assertEqual(so.fighter(self.clips['throw03/68'],244,1)[5], 1)
        self.assertEqual(so.fighter(self.clips['throw01/31'],155,1)[5], -1)
        self.assertEqual(so.fighter(self.clips['fight01/45'],244,1)[4], -2)

    def test_prioritize_flight_and_reject_invalid_movement(self):
        rows = self.clips['throw03/68']
        self.assertEqual(so.loose(rows,908,192,1)[2],so.FLYING)
        dropped = next(r for r in self.clips['parry05/24'] if r['type'] == 65)
        for field in ('prev_x','prev_y'):
            self.assertEqual(so.loose([dict(dropped, **{field:float('nan')})],996,192,1), (0.,0.,0.))

    def test_velocity_perspective_and_missing(self):
        for name,who in [('guard01/79',244), ('throw02/64',155)]:
            self.assertLess(so.fighter(self.clips[name],who,1)[3], 0)
        self.assertGreater(so.fighter(self.clips['throw02/73'],155,1)[3], 0)
        rows=self.clips['parry03/18']
        a=so.extend(np.arange(10),rows,244,155,1)
        b=so.extend(np.arange(10),list(reversed(rows)),244,155,-1)
        self.assertEqual(len(a),25)
        np.testing.assert_array_equal(a[:10],np.arange(10))
        self.assertGreater(a[12],0)
        self.assertAlmostEqual(a[12],-b[12])
        self.assertLess(a[18],0)
        self.assertAlmostEqual(a[18],-b[18])
        self.assertEqual(so.fighter([r for r in rows if r['type']!=243],244,1)[1],0)
        self.assertEqual(so.fighter(rows+[dict(next(r for r in rows if r['type']==244))],244,1)[1],0)
        with self.assertRaises(ValueError): so.extend(np.zeros(10),rows,244,244,1)
        bad=[dict(r,id=r['id']+500) if r['type']==243 else r for r in rows]
        self.assertEqual(so.fighter(bad,244,1)[1],0)

    def test_expand_preserves_every_frame_and_action(self):
        rng=np.random.default_rng(42)
        parent=agent.DoubleDQN(seed=1,n_step=15)
        child=so.expand(parent)
        batch=rng.normal(size=(100,4,25))
        x=batch.reshape(100,-1);old=batch[:,:,:10].reshape(100,-1)
        before=parent.q_values(old)
        np.testing.assert_allclose(child.q_values(x),before,atol=1e-12)
        np.testing.assert_array_equal(child.q_values(x).argmax(1),before.argmax(1))
        np.testing.assert_allclose(child.q_values(x,target=True),before,atol=1e-12)
        self.assertEqual((child.train_steps,child.n_step),(0,15))
        child.update_batch(x,np.arange(100)%9,np.ones(100),x,np.ones(100))
        self.assertTrue(np.any(child.params[0][0][10:25]))
        with tempfile.TemporaryDirectory() as td:
            f=str(Path(td)/'roundtrip.npz');child.save(f)
            self.assertEqual(agent.learner_hash(agent.DoubleDQN.load(f)),agent.learner_hash(child))

    def test_load_expands_only_when_sword_is_on(self):
        rng=np.random.default_rng(3)
        parent=agent.DoubleDQN(seed=2)
        child=so.expand(parent)
        batch=rng.normal(size=(8,4,25));x=batch.reshape(8,-1);old=batch[:,:,:10].reshape(8,-1)
        with tempfile.TemporaryDirectory() as td:
            f=str(Path(td)/'a.npz');parent.save(f);g=str(Path(td)/'b.npz');child.save(g)
            self.assertEqual(so.load(f,sword=True).obs_dim,so.DIM)
            np.testing.assert_allclose(so.load(f,sword=True).q_values(x),so.load(f,sword=False).q_values(old),atol=1e-12)
            self.assertEqual(so.load(f,sword=False).obs_dim,agent.OBS_DIM)
            self.assertEqual(so.load(g,sword=True).obs_dim,so.DIM)
            np.testing.assert_allclose(so.load(g,sword=True).q_values(x),child.q_values(x),atol=1e-12)


class GeometryTests(unittest.TestCase):
    """Scene-extent geometry extension (geometry_features) and the 29-D layout."""

    def _rec(self, x=900.0, y=200.0, type_=244):
        return {"id": 90034, "type": type_, "spr": 1, "dw1": fsm.LIVE_DW1,
                "frame_id": None, "x": x, "y": y, "facing": 1.0, "prev": (x, y),
                "prev_x": x, "prev_y": y, "move_acc": 0.0}

    def test_scene_fallback_default_facts_and_clipping(self):
        # default rooms=None: scene extents (1943x260). floor/ceiling/ahead/behind
        # are window-clipped (±2.5 body = 125 px) extent facts.
        rec = self._rec(x=900.0, y=200.0)
        feats = so.geometry_features(None, rec, 1)
        self.assertEqual(len(feats), 4)
        np.testing.assert_allclose(feats, (60.0 / 125.0, -1.0, 1.0, -1.0), atol=1e-9)

    def test_scene_mirror_direction_flips_ahead_behind(self):
        rec = self._rec(x=80.0, y=128.0)
        fwd = so.geometry_features(None, rec, 1)
        back = so.geometry_features(None, rec, -1)
        # dir=1: ahead = (1943-80)/125 -> 1.0 (clipped); behind = 80/125 -> 0.64
        np.testing.assert_allclose(fwd[2], 1.0, atol=1e-9)
        np.testing.assert_allclose(-fwd[3], 80.0 / 125.0, atol=1e-9)
        # dir=-1: mirror = 1863; ahead = 1863/125 -> 1.0; behind = 80/125 -> 0.64
        np.testing.assert_allclose(back[2], 1.0, atol=1e-9)
        np.testing.assert_allclose(-back[3], 80.0 / 125.0, atol=1e-9)

    def test_scene_clipping_near_corners(self):
        # y=248 (0.08 above the bottom edge): floor 12px -> 0.096; ceiling 248 -> 1.0
        rec = self._rec(x=80.0, y=248.0)
        feats = so.geometry_features(None, rec, 1)
        np.testing.assert_allclose(feats[0], 12.0 / 125.0, atol=1e-9)
        np.testing.assert_allclose(feats[1], -1.0, atol=1e-9)

    def test_injected_room_extent_facts(self):
        from league import geometry
        room = {"room_id": 7, "name": "test", "world": "test", "layout": "solid_ground",
                "is_arena": True, "width": 960, "height": 200, "f4": 0, "f5": 0,
                "source": "chunk", "instances": None,
                "grid": geometry._extent_grid(960, 200)}
        rooms = {7: room}
        rec = self._rec(x=480.0, y=100.0)  # 0.5 local frame, dir=1
        feats = so.geometry_features(7, rec, 1, rooms=rooms)
        np.testing.assert_allclose(feats, (0.8, -0.8, 1.0, -1.0), atol=1e-9)

    def test_out_of_extent_and_bad_inputs_yield_unknown(self):
        self.assertEqual(so.geometry_features(None, self._rec(x=1960.0, y=200.0), 1),
                         so.UNKNOWN_GEOMETRY)
        self.assertEqual(so.geometry_features(None, None, 1), so.UNKNOWN_GEOMETRY)
        self.assertEqual(so.geometry_features(None, self._rec(x=float('nan'), y=0.0), 1),
                         so.UNKNOWN_GEOMETRY)
        with self.assertRaises(ValueError):
            so.geometry_features(None, self._rec(), 0)

    def test_extend_with_room_id_appends_four_features(self):
        rows = [self._rec(x=900.0, y=200.0)]
        base = np.arange(10, dtype=np.float32)
        plain = so.extend(base, rows, 244, 155, 1)
        geom = so.extend(base, rows, 244, 155, 1, room_id=29)
        self.assertEqual(len(plain), 25)
        self.assertEqual(len(geom), 29)
        np.testing.assert_allclose(geom[:25], plain, atol=0.0)
        np.testing.assert_allclose(geom[25:], so.geometry_features(29, rows[0], 1), atol=1e-6)

    def test_pair_frames_geometry_extension(self):
        rows = [self._rec(x=900.0, y=200.0, type_=244), self._rec(x=940.0, y=200.0, type_=155)]
        type_of = {1: 244, 2: 155}
        dir_of = {1: 1, 2: 1}
        obs_me, obs_opp = so.pair_frames(np.zeros(10), np.zeros(10), rows, type_of, dir_of, 1, 2, room_id=29)
        self.assertEqual((len(obs_me), len(obs_opp)), (29, 29))

    def test_expand_geometry_zeroes_new_columns(self):
        parent = agent.DoubleDQN(seed=7, n_step=3)
        child_25 = so.expand(parent)
        child = so.expand_geometry(child_25)
        w = child.params[0][0].reshape(parent.k, so.DIM_GEOMETRY, -1)
        parent_w = child_25.params[0][0].reshape(parent.k, so.DIM, -1)
        np.testing.assert_allclose(w[:, :so.DIM], parent_w, atol=0.0)
        self.assertTrue(np.all(w[:, so.DIM:] == 0.0))
        self.assertEqual(child.params[1][0].shape, child_25.params[1][0].shape)
        self.assertEqual(child.params[0][1].shape, child_25.params[0][1].shape)
        np.testing.assert_allclose(child.params[0][1], child_25.params[0][1], atol=0.0)
        rng = np.random.default_rng(0)
        batch = rng.normal(size=(50, 4, 29))
        batch[:, :, so.DIM:] = 0.0
        stacked = batch.reshape(50, -1)
        base25 = np.concatenate([batch[:, f, :so.DIM] for f in range(4)], axis=1).reshape(50, -1)
        np.testing.assert_allclose(child.q_values(stacked), child_25.q_values(base25), atol=1e-12)

    def test_expand_geometry_rejects_wrong_parent(self):
        with self.assertRaises(ValueError):
            so.expand_geometry(agent.DoubleDQN(seed=1, n_step=3))  # 10-D parent, not 25-D
        with self.assertRaises(ValueError):
            so.expand_geometry(so.expand_geometry(so.expand(agent.DoubleDQN(seed=1, n_step=3))))

    def test_load_sword_geometry_expands_twice(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'roundtrip.npz'
            agent.DoubleDQN(seed=1, n_step=5).save(str(path))
            loaded = so.load(str(path), sword=True, geometry=True)
            self.assertEqual(loaded.obs_dim, so.DIM_GEOMETRY)
            again = so.load(str(path), sword=True, geometry=True)
            self.assertEqual(again.obs_dim, so.DIM_GEOMETRY)
