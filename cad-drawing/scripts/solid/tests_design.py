from strength import *
from spatial import solve_poses,move
from sweep import check_pair
import unittest
from copy import deepcopy
from motion import speeds
def negative_design(p,study,cfg,strength):
    logs=[]
    def fail(label,fn,reason):
        try:fn()
        except ValueError as e:
            demand(reason in str(e),str(e))
            logs.append([label,'已阻断',str(e)[:180]])
        else:raise ValueError('漏检 '+label)
    def check(c):guard(compute(p,study,strength['sections'],c)[0])
    fail('功率放大十倍',lambda:check(cfg|dict(power_kW=10*cfg['power_kW'])),'超过')
    fail('额定动载荷过低',lambda:check(cfg|dict(dynamic_N={k:10 for k in cfg['dynamic_N']})),'L10h')
    fail('零弹性模量',lambda:check(cfg|dict(E_MPa=0)),'有限正值')
    fail('位移上限过小',lambda:check(cfg|dict(max_span_deflection_mm=1e-8)),'挠度')
    labels=['001_block','002_bush','003_axle']
    config=read(ASSETS.parent/'examples/fixture.json')
    fail('未约束轴的转角',lambda:solve_poses(labels,config|{'constraints':config['constraints'][:-1]}),'欠约束')
    bad=deepcopy(config);bad['constraints'].append(bad['constraints'][1]|{'offset':3})
    fail('矛盾的定位平面',lambda:solve_poses(labels,bad),'冲突')
    # A tab fits into the open slot at rest but collides at a quarter turn.
    hub=cq.Solid.makeCylinder(12.5,20,(0,0,0),(0,1,0))
    hub=hub.cut(cq.Solid.makeBox(8,16,5,(-4,2,9.5)))
    tab=cq.Solid.makeBox(2,6,1,(-1,7,10))
    demand(not common(hub,tab).Solids(),'静止预检有误')
    vol=common(hub.rotate((0,0,0),(0,1,0),90),tab).Volume()
    swept=check_pair((0,0,20,0,12.5),tab,bounds(tab))
    demand(abs(vol-12)<EPS and abs(swept-vol)<EPS,'运动漏检')
    logs.append(['静止时位于键槽中的障碍','已阻断',f'初始无交叠，转 90° 时公共体积 {vol:.3f} mm³，包络交叠 {swept:.3f} mm³'])
    return logs
class Verify(unittest.TestCase):
    def test_midspan(self):
        E,L,D,P=206000,160,30,1500
        w,r,err=beam([[0,L,D]],[0,L],{80:[0,-P]},E)
        self.assertLess(err,1e-6)
        self.assertAlmostEqual(r[0,1],P/2)
        self.assertAlmostEqual(max(k[4] for k in w),P*L**3/(48*E*math.pi*D**4/64),11)
        self.assertAlmostEqual(max(k[5] for k in w),P*L/4)
    def test_vector(self):
        data,r,_=beam([[0,120,32]],[0,120],{30:[300,400]},206000)
        self.assertAlmostEqual(np.linalg.norm(r[0]),375)
        self.assertAlmostEqual(np.linalg.norm(r[1]),125)
    def test_positions(self):
        cfg=read(ASSETS.parent/'examples/fixture.json')
        sol=solve_poses(['001_block','002_bush','003_axle'],cfg)
        self.assertEqual(sol['rank'],12)
        for index in (0,3):
            row=cfg['constraints'][index]
            T=np.array(sol['matrices'][row['a']])
            self.assertLess(np.linalg.norm((T@[*row['pa'],1])[:3]),1e-6)
            self.assertLess(np.linalg.norm(T[:3,:3]@row['da']-[0,1,0]),1e-8)
    def test_point(self):
        c=dict(ground='A',constraints=[dict(type='point',a='A',b='B',pa=[x,y,z],pb=[x+50,y-80,z+5]) for x,y,z in [(0,0,0),(0,0,1),(1,0,0)]])
        sol=solve_poses(['A','B'],c)
        self.assertTrue(np.allclose(np.array(sol['matrices']['B'])[:3,3],[-50,80,-5]))
    def test_scaling(self):
        cfg=read(ASSETS/'load-case.json');p=read(ASSETS/'RD012.json')
        m={'rpm':[float(x*960) for x in speeds(p)]}
        ds=[[[-190,174,d]] for d in p['shafts']]
        a=compute(p,m,ds,cfg)[0];b=compute(p,m,ds,cfg|{'power_kW':cfg['power_kW']*2})[0]
        self.assertAlmostEqual(a['bearings'][1]['L10h']/b['bearings'][1]['L10h'],8)
        self.assertAlmostEqual(b['meshes'][1]['contact_MPa']/a['meshes'][1]['contact_MPa'],math.sqrt(2))
        self.assertAlmostEqual(b['shafts'][1]['vm_MPa']/a['shafts'][1]['vm_MPa'],2)
        self.assertEqual(len(negative_design(p,m,cfg,a)),7)
if __name__=='__main__':unittest.main(verbosity=2)
