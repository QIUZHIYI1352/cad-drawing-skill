"""Sample centered, rigid spur gear meshes from actual STEP addendum contours."""
from mechanism import *
import shapely as sh
from fractions import Fraction

def read_profile(s,x):
    axial=[f for f in s.Faces() if f.geomType()=='PLANE' and abs(f.normalAt().y)>.99999999]
    wire=max(axial,key=lambda f:f.outerWire().Length()).outerWire()
    pts,_=wire.sample(.00005)
    array=np.array([(v.x-x,v.z) for v in pts])
    demand(wire.IsClosed() and sh.Polygon(array).is_valid,'齿廓开口或自交')
    return array

def speeds(p):
    ratios=[Fraction(1)]
    for st in p['stages']:
        a,b=st['z'];ratios.append(-ratios[-1]*Fraction(a,b))
    return ratios

def scan(profiles,a,b,center,n,sign,phase=0):
    R,S=[np.linalg.norm(v,axis=1).max() for v in profiles]
    left,right=center-S-1,R+1
    demand(left<right and center<R+S,'齿轮未进入啮合区')
    rows=[]
    for k in range(n+1):
        f=sign*k/n
        data=[]
        for pts,theta,x in zip(profiles,[math.tau*f/a,phase-math.tau*f/b],[0,center]):
            c,s=math.cos(theta),math.sin(theta)
            arr=pts@np.array([[c,s],[-s,c]])
            arr[:,0]+=x
            # Both addendum discs overlap only in this strip. Outside, gap >= 1 mm.
            piece=sh.clip_by_rect(sh.Polygon(arr),left,-S-R,right,S+R)
            demand(not piece.is_empty and piece.is_valid,'齿廓裁切失败')
            data.append(piece)
        gap=sh.distance(*data)
        demand(math.isfinite(gap) and gap>0,f'齿面交叠或接触，相位 {k}/{n}')
        rows.append([k,f*360/a,-f*360/b,float(gap)])
    minimum=min(row[-1] for row in rows)
    # Upper bound on displacement of both polygons to the nearest sampled pose.
    bound=float(math.pi*(R/a+S/b)/n)
    low=min(minimum,1)-bound
    demand(low>0,'离散齿廓的帧间余量不足，需加密相位或检查啮合')
    return rows,dict(min_mm=minimum,max_mm=max(row[-1] for row in rows),
                    displacement_bound_mm=bound,polygon_lower_bound_mm=low,samples=len(rows))

def simulate(root,p,items,cfg):
    rpm=cfg['input_rpm'];n=cfg['intervals_per_pitch']
    demand(type(rpm) in (float,int) and math.isfinite(rpm) and 0<rpm<=100000 and type(n)==int and 360<=n<=10000,'输入转速或采样数无效')
    ratios=speeds(p)
    turns=math.lcm(*(r.denominator for r in ratios))
    dat=solve(p)['datums']
    profiles=[read_profile(items[f'G{j+1}'],dat[i]) for j,i in enumerate([0,1,1,2])]
    result=dict(rpm=[float(r*rpm) for r in ratios],ratios=[str(r) for r in ratios],
                turns=turns,seconds=60*turns/rpm,meshes=[])
    gaps=[['级','采样','主动转角 °','从动转角 °','轮廓距离 mm']]
    for i,stage in enumerate(p['stages']):
        a,b=stage['z']
        pair=profiles[2*i:2*i+2];C=dat[i+1]-dat[i]
        rows,stats=scan(pair,a,b,C,n,(-1)**i)
        result['meshes'].append(stats)
        gaps.extend([[i+1,*r] for r in rows])
    csvfile(root/'mesh-clearance.csv',gaps)
    csvfile(root/'motion.csv',[['秒','输入角 °','中间角 °','输出角 °']]+[
       [t*60/rpm,*[float(t*r*360) for r in ratios]] for t in np.linspace(0,turns,turns*120+1)])
    write(root/'motion.json',result)
    teeth=[z for s in p['stages'] for z in s['z']]
    display=dict(**result,teeth=teeth,pitch=[s['m']*z/2 for s in p['stages'] for z in s['z']],
                 bore=[d/2 for d in p['gear_seats']],
                 curves=[np.round(np.array(sh.Polygon(x).simplify(.012).exterior.coords),4).tolist() for x in profiles])
    template=(ASSETS/'motion.html').read_text()
    (root/'motion.html').write_text(template.replace('__MECHANISM__',json.dumps(display,separators=(',',':'))))
    return result

def analyse_job(root,items):
    p=read(root/'parameters.json');cfg=read(root/'engineering.json')
    demand(set(cfg)==set(read(ASSETS/'engineering.json')),'工程参数字段不一致')
    parts=select(p)
    num=mates(p,items,root)
    chain=chains(p,items,cfg,root)
    result=simulate(root,p,items,cfg)
    return dict(mates=num,chains=len(chain),codes=len(parts),**result)
if __name__=='__main__':
    r=Path(sys.argv[1]);print(analyse_job(r,load(r,True)))
