import unittest,tempfile
from recognize import *
from mechanism import ASSETS
from elasticity import solve
from flexible import pair
from scipy.interpolate import CubicSpline
class ReviewTests(unittest.TestCase):
    def test_hole(self):
        s=cq.Workplane('XY').box(30,30,12).faces('>Z').workplane().hole(8).val()
        c=features(s)['cylinders']
        self.assertEqual(len(c),1);self.assertTrue(c[0]['inner']);self.assertAlmostEqual(c[0]['D'],8)
    def test_not_a_slot(self):
        self.assertFalse(features(cq.Workplane('XY').slot2D(22,5).extrude(3).val())['slots'])
    def test_helix(self):
        c={'d':[0.,0.,1.],'p':[0.,0.,0.]}
        for left in [False,True]:
            edge=cq.Wire.makeHelix(1.5,9,4,lefthand=left).Edges()[0]
            self.assertAlmostEqual(helix(edge,c),-1.5 if left else 1.5,places=4)
        self.assertIsNone(helix(cq.Edge.makeCircle(4),c))
    def test_nesting(self):
        with tempfile.TemporaryDirectory() as wd:
            import shutil
            w=Path(wd);shutil.copy(ASSETS.parent/'examples/fixture.step',w/'model.step')
            items=load(w,False)
            r=nest(items,w/'a');self.assertEqual(r['rank'],12)
            with self.assertRaisesRegex(ValueError,'间隙'):nest(items,w/'b',.1)
            with self.assertRaisesRegex(ValueError,'不唯一'):nest(dict(items,double=list(items.values())[1]),w/'c')
    def test_uniform_traction(self):
        # Unit cube in uniaxial tension. 6 conforming linear tetrahedra.
        x=np.array(list(itertools.product([0.,1.],repeat=3)))
        t=np.array([[0,a,a+b,7] for a,b,c in itertools.permutations([1,2,4])])
        for row in t:
            if np.linalg.det(x[row][1:])<0:row[1],row[2]=row[2],row[1]
        fixed=np.tile(x[:,0:1]==0,(1,3));f=np.zeros_like(x)
        f[4:,0]=np.array([2,1,1,2])/6
        u,vm,v,info=solve(x,t,f,fixed,1000.,0.)
        np.testing.assert_allclose(vm,1,atol=1e-10)
        np.testing.assert_allclose(u[:,0],x[:,0]/1000,atol=1e-12)
        self.assertAlmostEqual(v.sum(),1.)
        with self.assertRaisesRegex(ValueError,'非正'):solve(x,t[:,[1,0,2,3]],f,fixed,1,0)
    def test_face_bound(self):
        y=np.linspace(-4,4,10)
        curves=[CubicSpline(y,np.stack((y*0,a*y),axis=1)) for a in (0,.01)]
        length,angle,drift,_=pair(curves,np.zeros((2,2)),0,0,4,125)
        self.assertAlmostEqual(length,125);self.assertAlmostEqual(drift,.02)
if __name__=='__main__':unittest.main(verbosity=2)
