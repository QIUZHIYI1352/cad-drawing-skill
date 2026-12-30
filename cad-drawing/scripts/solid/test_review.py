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
    def test_recognition_cli(self):
        from recognize import main
        with tempfile.TemporaryDirectory() as wd:
            target=Path(wd)/'runs'/'example'
            args=[str(ASSETS.parent/'examples/fixture.step'),str(target)]
            main([*args,'--nest'])
            self.assertEqual(read(target/'poses.json')['rank'],12)
            with self.assertRaises(FileExistsError):main(args)
            from contextlib import redirect_stderr
            from io import StringIO
            with redirect_stderr(StringIO()),self.assertRaises(SystemExit):
                main([*args,'--nets'])

    def test_nesting(self):
        with tempfile.TemporaryDirectory() as wd:
            import shutil
            w=Path(wd);shutil.copy(ASSETS.parent/'examples/fixture.step',w/'model.step')
            items=load(w,False)
            r=nest(items,w/'a');self.assertEqual(r['rank'],12)
            with self.assertRaisesRegex(ValueError,'间隙'):nest(items,w/'b',.1)
            with self.assertRaisesRegex(ValueError,'不唯一'):nest(dict(items,double=list(items.values())[1]),w/'c')
    def test_analysis_coverage(self):
        from audit_parts import verify_analysis
        cfg=read(ASSETS/'review.json')
        with tempfile.TemporaryDirectory() as wd:
            out=Path(wd)
            (out/'fem').mkdir()
            write(out/'review.json',cfg)
            write(out/'fault.json',dict(blocked='交叠'))
            write(out/'inflated.json',dict(blocked=[]))
            stages=[dict(stage=i,margin_mm=.1) for i in [1,2]]
            rows=[dict(name=n,h=h,imbalance_N=0,vol_err=.01,residual=0)
                  for n,sizes in cfg['mesh'].items() for h in sizes]
            for a,b in [(stages,[]),(stages,rows[:-1]+rows[:1]),([],rows),(stages[:1]*2,rows)]:
                write(out/'loaded.json',a)
                write(out/'fem/results.json',b)
                with self.assertRaises(ValueError):verify_analysis(out)
            write(out/'loaded.json',stages)
            verify_analysis(out)

    def test_dimension_picture(self):
        from audit_parts import check_dimension
        import ezdxf
        doc=ezdxf.new('R2010',setup=True)
        dim=doc.modelspace().add_linear_dim(base=(0,8),p1=(0,0),p2=(20,0),text='Ø<>',dimstyle='Standard')
        dim.render()
        e=dim.dimension
        expected={'bore':(20,1)}
        check_dimension(e,'G1','bore',expected)
        e.get_geometry_block().query('MTEXT')[0].text='Ø25'
        with self.assertRaisesRegex(ValueError,'显示值'):
            check_dimension(e,'G1','bore',expected)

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
