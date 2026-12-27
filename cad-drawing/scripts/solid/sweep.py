"""RD-012 full-turn clearance screening. Rigid coaxial rotors, ideal concentric ball orbits."""
from core import *
from mechanism import solve
import re

def shaft_steps(s,x):
    segments=[]
    for f in s.Faces():
        if f.geomType()!='CYLINDER':continue
        c=f._geomAdaptor().Cylinder()
        u,_,z=c.Location().Coord()
        if abs(c.Axis().Direction().Y())<1-1e-8 or math.hypot(u-x,z)>1e-5:continue
        a,b=map(lambda v:round(v,6),bounds(f)[1])
        segments.append((a,b,round(2*c.Radius(),6)))
    nodes=sorted(set(y for a,b,d in segments for y in (a,b)))
    demand(nodes and max(abs(k-v) for k,v in zip(bounds(s)[1],[nodes[0],nodes[-1]]))<EPS,'轴径范围不完整')
    result=[]
    for a,b in zip(nodes,nodes[1:]):
        diam=max((d for u,v,d in segments if u<=a and b<=v),default=0)
        demand(diam>0,'缺少轴段')
        if result and result[-1][2]==diam:result[-1][1]=b
        else:result.append([a,b,diam])
    return result

def rotary_map(items,p):
    xs=solve(p)['datums'][:3]
    groups={};shells={}
    for n,s in items.items():
        ext=bounds(s);a,b=[round(k,6) for k in ext[1]]
        group=None
        if n.startswith('shaft'):i=int(n[-1])-1
        elif n.startswith(('G','key')):i=[0,1,1,2][int(n[-1])-1]
        elif n.startswith('spacer'):i=[0,0,0,1,1,2,2][int(n[-1])]
        elif n.startswith(('inner','ball')):i=int(re.search(r'\d',n)[0])-1
        else:
            demand(n.startswith(('outer','cap_','seal_','screw','pin','split_bolt','cover','body','foot','rib','inspection','lid_','breather','plug','sight','glass')),'未定义运动实体 '+n)
            continue
        x=xs[i];group='轴'+str(i+1)
        if n.startswith('shaft'):
            sections=[(u,v,0,d/2) for u,v,d in shaft_steps(s,x)]
        elif n.startswith('ball'):
            group=n.rsplit('_',1)[0]
            cx,cy,cz=s.Center().toTuple()
            r=(b-a)/2;orbit=math.hypot(cx-x,cz)
            demand(abs(s.Volume()-4*math.pi*r**3/3)<EPS,'滚动体不是预期球体')
            sections=[(a,b,round(orbit-r,6),round(orbit+r,6))]
        elif n.startswith('G'):
            j=int(n[-1])-1;g=p['stages'][j//2]
            sections=[(a,b,0,(g['z'][j%2]+2)*g['m']/2)]
        elif n.startswith('key'):
            sections=[(a,b,0,math.hypot(max(abs(k-x) for k in ext[0]),max(map(abs,ext[2]))))]
        else:
            sections=[(a,b,0,round((ext[0][1]-ext[0][0])/2,6))]
        groups[n]=group
        shells[n]=[(x,*sec) for sec in sections]
    demand(len(groups)==72 and len(items)==152,'RD-012 运动分组不完整')
    return groups,shells

def ring(t):
    x,a,b,r,R=t
    def cyl(k):return cq.Solid.makeCylinder(k,b-a,(x,a,0),(0,1,0))
    return cyl(R).cut(cyl(r)) if r else cyl(R)

def check_pair(sec,obj,ext):
    x,a,b,r,R=sec
    if min(b,ext[1][1])-max(a,ext[1][0])<=1e-7:return 0.
    near=math.hypot(max(0,ext[0][0]-x,x-ext[0][1]),max(0,ext[2][0],-ext[2][1]))
    if near>=R-1e-8:return 0.
    return sum(abs(v.Volume()) for v in common(ring(sec),obj).Solids())

def sweep(root,items,p,study):
    static=read(root/'interference.json')
    demand(not static['clashes'] and static['solids']==len(items),'静态验证未完成')
    demand(len(study['meshes'])==2 and all(g['polygon_lower_bound_mm']>0 for g in study['meshes']),'缺少齿对相位证据')
    groups,sh=rotary_map(items,p)
    ext={k:bounds(val) for k,val in items.items()}
    cache={};counts=Counter();rows=[];blocked=[]
    for i,j in itertools.combinations(items,2):
        a,b=groups.get(i),groups.get(j)
        peak=0
        if a==b:method='同组刚体' if a else '固定件'
        elif {i,j} in [{'G1','G2'},{'G3','G4'}]:method='齿廓周期'
        elif a and b:
            method='回转包络互检'
            for x,u,v,r,R in sh[i]:
                for y,c,d,s,S in sh[j]:
                    if min(v,d)-max(u,c)<=1e-7:continue
                    if abs(x-y)<1e-7:
                        overlap=min(R,S)-max(r,s)>1e-7
                    else:overlap=R+S-abs(x-y)>1e-7
                    if overlap:blocked.append((i,j,'两运动包络相交'))
        else:
            method='回转包络对固定件'
            k,l=(i,j) if a else (j,i)
            for sec in sh[k]:
                if (sec,l) not in cache:cache[sec,l]=check_pair(sec,items[l],ext[l])
                peak=max(peak,cache[sec,l])
            if peak>VOLUME:blocked.append((i,j,peak))
        counts[method]+=1
        if a or b:rows.append([i,j,a or '固定',b or '固定',method,peak if method=='回转包络对固定件' else ''])
    stats=dict(entities=len(items),moving=len(groups),total=sum(counts.values()),moving_pairs=len(rows),methods=dict(counts),flags=blocked)
    write(root/'sweep.json',stats)
    csvfile(root/'sweep-pairs.csv',[['实体 A','实体 B','组 A','组 B','依据','最大分段包络公共体积 mm³'],*rows])
    demand(not blocked,'运动包络冲突，需复核 '+str(blocked[:5]))
    return stats
