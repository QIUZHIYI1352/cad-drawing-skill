"""Conservative inference from cylindrical faces in placed STEP assemblies."""
from core import *
import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_REVERSED
from spatial import solve_poses,move

def features(s):
    result=[];slots=[]
    for idx,face in enumerate(s.Faces()):
        if face.geomType()=='PLANE' and len(face.Wires())==1:
            arcs=[e for e in face.Edges() if e.geomType()=='CIRCLE' and not e.IsClosed()]
            if len(arcs)==2 and abs(arcs[0].radius()-arcs[1].radius())<EPS and all(abs(e.Length()-math.pi*e.radius())<EPS for e in arcs):
                a,b=[e.arcCenter() for e in arcs];w=arcs[0].radius()*2
                if (a-b).Length>EPS and abs(face.Area()-((a-b).Length*w+math.pi*w*w/4))<.001:
                    slots.append(dict(face=idx,mid=list(((a+b)*.5).toTuple()),width=w,length=w+(a-b).Length,normal=list(face.normalAt().toTuple())))
        if face.geomType()!='CYLINDER':continue
        sf=BRepAdaptor_Surface(face.wrapped)
        cyl=sf.Cylinder();d=np.array(cyl.Axis().Direction().Coord())
        if d[np.argmax(abs(d))]<0:d=-d
        pos=np.array(cyl.Location().Coord());p=pos-(pos@d)*d
        span=sorted(float(np.array(sf.Value(0,v).Coord())@d) for v in (sf.FirstVParameter(),sf.LastVParameter()))
        sweep=sf.LastUParameter()-sf.FirstUParameter()
        if sweep<math.pi-1.e-6:continue
        result.append(dict(face=idx,p=p.tolist(),d=d.tolist(),lo=span[0],hi=span[1],D=2*cyl.Radius(),
                 inner=face.wrapped.Orientation()==TopAbs_REVERSED,arc=math.degrees(sweep)))
    # A slot needs concave cylindrical ends. Exclude free-standing parallel keys.
    slots=[s for s in slots if sum(1 for c in result if c['inner'] and abs(c['arc']-180)<EPS and abs(c['D']-s['width'])<EPS and abs(np.dot(c['d'],s['normal']))>.999999)>=2]
    shoulders=[]
    for a,b in itertools.permutations(result,2):
        if a['inner'] or b['inner'] or min(a['arc'],b['arc'])<300:continue
        if abs(a['hi']-b['lo'])<EPS and abs(a['D']-b['D'])>EPS and coax(a,b):
            shoulders.append([a['face'],b['face'],a['hi'],a['D'],b['D']])
    leads=[]
    for j,e in enumerate(s.Edges()):
        if e.geomType()!='BSPLINE':continue
        for a in result:
            if e.Length()<math.pi*a['D']*.75:continue
            lead=helix(e,a)
            if lead is not None:
                leads.append(dict(edge=j,axis_face=a['face'],lead_mm=lead));break
    return dict(cylinders=result,shoulders=shoulders,slots=slots,helices=leads)

def coax(a,b):
    return max(np.linalg.norm(np.subtract(a[k],b[k])) for k in ('p','d'))<1e-6

def infer(items,out):
    feats={n:features(s) for n,s in items.items()}
    bores=[];male=[];relations=[];seats=[];threads=[];cons=[]
    for n,f in feats.items():
        for c in f['cylinders']:
            (bores if c['inner'] else male).append((n,c))
    for a,u in male:
        if u['arc']<300:continue
        for b,w in bores:
            if b==a or abs(u['D']-w['D'])>EPS or not coax(u,w):continue
            overlap=min(u['hi'],w['hi'])-max(u['lo'],w['lo'])
            if overlap<=EPS:continue
            # Match annular race OD with a semicircular housing and a nested inner ring.
            flag='等径同轴'
            if abs(w['arc']-180)<EPS and len(feats[a]['cylinders'])==2 and any(h['inner'] and coax(h,u) and h['D']<u['D'] and abs(h['hi']-u['hi'])<EPS and abs(h['lo']-u['lo'])<EPS for h in feats[a]['cylinders']):
                flag='座孔候选';seats.append([b,w['face'],a,u['D']])
            if len([f for f in items[a].Faces() if f.geomType()=='PLANE'])>=8 and len(feats[a]['cylinders'])==1 and u['D'] in (3,4,5,6,8,10,12,16) and u['hi']-u['lo']>=u['D'] and w['arc']>359:
                flag='紧固螺纹候选';threads.append([a,b,w['face'],'M%g?'%u['D'],'未确认牙距与牙型'])
            relations.append([a,u['face'],b,w['face'],u['D'],overlap,flag])
            cons.append(dict(type='coaxial',a=a,b=b,pa=u['p'],pb=w['p'],da=u['d'],db=w['d']))
    write(out/'features.json',feats)
    write(out/'inferred.json',dict(constraints=cons,seats=seats,threads=threads))
    csvfile(out/'relations.csv',[['外圆','面','内圆','面','直径','轴向交叠','推断'],*relations])
    csvfile(out/'bores.csv',[['零件','面','D','轴向下界','上界','角域°','轴脚点','轴方向']]+[[n,c['face'],c['D'],c['lo'],c['hi'],c['arc'],c['p'],c['d']] for n,c in bores])
    summary=dict(solids=len(items),inner_cylinders=len(bores),full_inner=sum(c['arc']>359.999 for _,c in bores),
         slots=sum(len(f['slots']) for f in feats.values()),seats=len(seats),threads=len(threads),relations=len(cons))
    print(summary,flush=True);write(out/'recognition.json',summary)
    return feats
def simple_axis(f,inner):
    faces=[c for c in f['cylinders'] if c['inner']==inner]
    if not faces:return None
    faces.sort(key=lambda c:c['lo']);a=faces[0].copy()
    for c in faces:
        demand(coax(c,a) and abs(c['D']-a['D'])<EPS and c['arc']>359.999 and c['lo']<=a['hi']+EPS,'多重轴线或台阶，不能自行确定装配')
        a['hi']=max(a['hi'],c['hi'])
    return a
def center(c):return (np.array(c['p'])+np.array(c['d'])*(c['lo']+c['hi'])/2).tolist()
def clock(d):
    a=np.eye(3)[np.argmin(np.abs(d))]
    return np.cross(d,a).tolist()
def nest(items,out,limit=2.0):
    # Opt-in convention for a single smooth, centred sleeve chain only.
    geom={n:features(s) for n,s in items.items()}
    parent={k:simple_axis(f,True) for k,f in geom.items()}
    child={k:simple_axis(f,False) for k,f in geom.items()}
    ground=[k for k in items if child[k] is None]
    demand(len(ground)==1 and 0<=limit<=2,'固定体或直径间隙不明确')
    left=set(items)-set(ground);b=ground[0];rows=[]
    while left:
        w=parent[b];demand(w,'缺少配合孔')
        options=[a for a in left if -EPS<=w['D']-child[a]['D']<=limit+EPS]
        demand(len(options)==1,'配合候选不唯一或超出间隙')
        a=options[0];u=child[a]
        ideal=dict(a=a,b=b,da=u['d'],db=w['d'],pa=center(u),pb=center(w))
        rows.extend([dict(type='coaxial',**ideal),dict(type='plane',offset=0,**ideal),
                     dict(type='align',a=a,b=b,da=clock(u['d']),db=clock(w['d']))])
        left.remove(a);b=a
    cfg=dict(ground=ground[0],constraints=rows)
    poses=solve_poses(items,cfg)
    fixed={n:move(s,poses['matrices'][n]) for n,s in items.items()}
    clash(fixed)
    out.mkdir(exist_ok=True)
    ass=cq.Assembly()
    for k,s in fixed.items():ass.add(s,name=k)
    ass.export(str(out/'model.step'))
    check=load(out,False)
    demand(len(check)==len(items),'STEP 丢件')
    clash(check,out)
    for orig,s in zip(fixed.values(),check.values()):
        demand(np.allclose(bounds(orig),bounds(s),atol=EPS,rtol=0),'位置回读不符')
    write(out/'auto-mates.json',cfg);write(out/'poses.json',poses)
    return poses

def helix(edge,cyl):
    """Return signed lead for a constant-radius helical edge, not thread pitch."""
    d=np.array(cyl['d']);a=np.array(clock(d));a/=np.linalg.norm(a)
    q=np.array([p.toTuple() for p in edge.positions(np.linspace(0,1,241).tolist())])-cyl['p']
    angle=np.unwrap(np.arctan2(q@np.cross(d,a),q@a))
    if abs(np.ptp(angle))<math.tau*.98 or np.ptp(np.hypot(q@a,q@np.cross(d,a)))>.005:return None
    m,b=np.polyfit(angle,q@d,1)
    if abs(m)<.001 or np.max(np.abs(angle*m+b-q@d))>.005:return None
    return float(math.tau*m)
def main(argv=None):
    import argparse
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--rd',action='store_true',help='读取 RD-012 任务目录及其 parts.json')
    parser.add_argument('--nest',action='store_true',help='求解单链圆柱装配')
    args=parser.parse_args(argv)
    root,out=args.source,args.output
    if args.rd and root.is_file():
        parser.error('--rd 需要包含 model.step 和 parts.json 的任务目录')
    if not (root if root.is_file() else root/'model.step').is_file():
        parser.error('缺少 STEP 文件')
    out.mkdir(parents=True,exist_ok=False)
    if root.is_file():
        import tempfile,shutil
        with tempfile.TemporaryDirectory(dir=out.parent) as wd:
            shutil.copy(root,Path(wd)/'model.step')
            items=load(Path(wd),False)
    else:items=load(root,args.rd)
    if args.nest:nest(items,out)
    else:infer(items,out)

if __name__=='__main__':
    main()
