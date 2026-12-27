"""Conservative whole-revolution screening for F1 core rotors under a beam field."""
from sweep import rotary_map,check_pair
from flexible import offsets
from core import *
from collections import defaultdict
import numpy as np

def inflate(curve,e,lo,hi):
    # Bound the entire transverse displacement by coordinate-wise spline extrema.
    demand(lo>=curve.x[0]-EPS and hi<=curve.x[-1]+EPS,'轴段超出梁域')
    lo=max(lo,curve.x[0]);hi=min(hi,curve.x[-1])
    demand(lo<hi,'轴段超出梁域')
    loc=[lo,hi,*[t for a in curve.derivative().roots(extrapolate=False) for t in a if lo<t<hi]]
    return float(np.linalg.norm(np.max(abs(curve(loc)+e),axis=0)))

def screen(root,out,items,cfg):
    p=read(root/'parameters.json')
    curves=offsets(root)
    groups,sections=rotary_map(items,p)
    select={n:g for n,g in groups.items() if n.startswith(('G','key','spacer','shaft'))}
    fixed=[n for n in items if n not in groups and not n.startswith(('seal_','outer','cap_'))]
    cases=defaultdict(list)
    for n,g in select.items():
        i=int(g[1])-1
        for x,a,b,inner,R in sections[n]:
            pad=inflate(curves[i],cfg['mount_error_xz_mm'][i],a,b)
            cases[n].append((x,a,b,inner,R+pad))
    ext={n:bounds(items[n]) for n in fixed}
    rows=[];blocked=[]
    for n in select:
        for m in fixed:
            peak=max(check_pair(s,items[m],ext[m]) for s in cases[n])
            rows.append([n,m,'固定件与扩张包络',peak,''])
            if peak>VOLUME:blocked.append([n,m,peak])
    for n,m in itertools.combinations(select,2):
        if select[n]==select[m] or {n,m} in [{'G1','G2'},{'G3','G4'}]:continue
        gaps=[abs(x-y)-R-S for x,a,b,_,R in cases[n] for y,c,d,_,S in cases[m] if min(b,d)-max(a,c)>1e-7]
        rows.append([n,m,'异轴回转包络' if gaps else '轴向分离','',min(gaps) if gaps else ''])
        if gaps and min(gaps)<0:blocked.append([n,m,min(gaps)])
    csvfile(out/'inflated-pairs.csv',[['零件 A','零件 B','检查方式','最大相交 mm³','径向余量 mm'],*rows])
    summary=dict(pairs=len(rows),moving=len(select),fixed=len(fixed),blocked=blocked,expanded_mm=dict(cases))
    write(out/'inflated.json',summary)
    demand(not blocked,'变形扩张包络冲突 '+str(blocked[:4]))
    print('inflated',len(select),len(fixed),len(rows),flush=True)
    return summary
if __name__=='__main__':
    from review import check_base
    root,out=map(Path,sys.argv[1:3]);check_base(root)
    out.mkdir(exist_ok=False)
    screen(root,out,load(root,True),read(Path(sys.argv[3])))
