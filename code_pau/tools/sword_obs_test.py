"""Offline regression tests, including small samples of the :96 recordings."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from league import agent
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
