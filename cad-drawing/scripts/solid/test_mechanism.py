"""Regression coverage for the engineering extension (no existing job required)."""
import unittest,tempfile
from motion import *
class Engineering(unittest.TestCase):
    def setUp(self):
        self.p=read(ASSETS/'RD012.json')
    def test_speed(self):
        self.assertEqual(speeds(self.p),[1,Fraction(-1,4),Fraction(1,12)])
        self.p['stages'][0]['z']=[25,75]
        self.assertEqual(speeds(self.p),[1,Fraction(-1,3),Fraction(1,9)])
    def test_constraints(self):
        self.assertEqual(solve(self.p)['datums'],[0,125,293,-32,-32,27,27,-81,81])
        with self.assertRaisesRegex(ValueError,'冲突'):solve(self.p,[('conflict',{0:1},1)])
    def test_catalog_geometry(self):
        with tempfile.TemporaryDirectory() as t:
            for kind in ['key','bearing']:
                for code,sz in CAT[kind]['sizes'].items():
                    with self.subTest(code=code):
                        dest=Path(t)/(code+'.step')
                        if kind=='bearing':
                            obj=cq.Compound.makeCompound([s for _,s in bearing_shapes(code)])
                            expect=[sz[1],sz[2],sz[1]]
                        else:
                            obj=key_shape(code)
                            expect=[sz[0],sz[2],sz[1]]
                        obj.exportStep(str(dest))
                        copy=cq.importers.importStep(str(dest)).val()
                        self.assertTrue(copy.isValid())
                        self.assertEqual(len(copy.Solids()),10 if kind=='bearing' else 1)
                        self.assertLess(max(abs(b-a-e) for (a,b),e in zip(bounds(copy),expect)),EPS)
                        if kind=='bearing':
                            self.assertAlmostEqual(min(e.radius() for e in copy.Edges() if e.geomType()=='CIRCLE' and e.Length()>sz[0]*3),sz[0]/2,places=5)
    def test_wrong_code(self):
        with self.assertRaisesRegex(ValueError,'未收录'):lookup('bearing','6203')
        self.p['bearing_codes'][0]='6207'
        with self.assertRaisesRegex(ValueError,'轴承内径'):select(self.p)
    def test_chains(self):
        model={'G1':(-51,-13),'G2':(-49,-15),'G3':(1,53),'G4':(3,51),'outer1_front':(-88.5,-73.5),'outer2_rear':(72.5,89.5)}
        for i,(_,_,l) in enumerate(self.p['keys'],1):model['key'+str(i)]=(0,l)
        items={n:cq.Solid.makeBox(1,b-a,1,(0,a,0)) for n,(a,b) in model.items()}
        cfg=read(ASSETS/'engineering.json')
        self.assertEqual(chains(self.p,items,cfg)[0][1:4],[16,15.91,16.09])
        cfg['symmetric_mm']['shaft_pitch']=16
        with self.assertRaisesRegex(ValueError,'余量不足'):chains(self.p,items,cfg)
if __name__=='__main__':unittest.main(verbosity=2)
