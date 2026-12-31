"""All geometry downstream of STEP import uses world coordinates (mm)."""
from pathlib import Path
import json,csv,sys,math,itertools,time
import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.TopTools import TopTools_ListOfShape
from OCP.BRepLib import BRepLib
from OCP.HLRBRep import HLRBRep_Algo,HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
from collections import Counter
EPS=1e-4
VOLUME=1e-6
def demand(ok,msg):
    if not ok: raise ValueError(msg)
def write(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False))
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def csvfile(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f: csv.writer(f).writerows(rows)
def bounds(s):
    b=s.BoundingBox()
    return tuple((getattr(b,k+'min'),getattr(b,k+'max')) for k in 'xyz')
def envelope(parts):
    boxes=[bounds(s) for s in parts.values()]
    return [(min(b[i][0] for b in boxes), max(b[i][1] for b in boxes)) for i in range(3)]
def load(root,rd):
    step=root/'model.step'
    items={}
    try:
        nodes=list(cq.Assembly.importStep(str(step)))
    except Exception:
        if rd:raise
        nodes=[(s,'part'+str(i+1),cq.Location(),None) for i,s in enumerate(cq.importers.importStep(str(step)).vals())]
    for obj,path,loc,_ in nodes:
        sols=obj.moved(loc).Solids()
        demand(sols,'组件不含实体 '+path)
        for index,s in enumerate(sols):
            n=path.split('/')[-1] if rd else f'{len(items)+1:03d}_'+path.split('/')[-1]
            demand(n not in items and s.isValid() and s.Volume()>0,'重复名称或无效体 '+n)
            items[n]=s
    demand(len(items)>0,'空 STEP')
    if rd:
        info=read(root/'parts.json')
        demand(len(items)==len(info),'STEP 数量不符')
        for row in info:
            s=items[row['name']]
            demand(abs(s.Volume(1e-7)-row['volume'])<=max(.01,s.Volume()*1e-6),'STEP 体积不符 '+row['name'])
    return items
def common(a,b):
    op=BRepAlgoAPI_Common()
    for setter,shape in [(op.SetArguments,a),(op.SetTools,b)]:
        v=TopTools_ListOfShape();v.Append(shape.wrapped);setter(v)
    op.SetRunParallel(False);op.SetNonDestructive(True);op.Build()
    demand(op.IsDone() and not op.Shape().IsNull(),'实体布尔运算失败')
    result=cq.Shape.cast(op.Shape())
    demand(result.isValid(),'相交结果无效')
    return result
def clash(items,root=None):
    box={n:bounds(s) for n,s in items.items()}
    candidates=[];fail=[]
    for a,b in itertools.combinations(items,2):
        if any(min(h,k)<=max(l,j) for (l,h),(j,k) in zip(box[a],box[b])):continue
        obj=common(items[a],items[b])
        vol=sum(abs(s.Volume()) for s in obj.Solids())
        demand(math.isfinite(vol),'无效相交体积')
        candidates.append([a,b,vol,'干涉' if vol>VOLUME else '通过'])
        if vol>VOLUME:fail.append(dict(a=a,b=b,mm3=vol,location=bounds(obj)))
    n=len(items)
    stats=dict(solids=n,pairs=n*(n-1)//2,boolean_checks=len(candidates),threshold_mm3=VOLUME,clashes=fail)
    if root:
        csvfile(root/'intersection.csv',[['零件 A','零件 B','公共体积 mm³','结果'],*candidates])
        write(root/'interference.json',stats)
    demand(not fail,'干涉 '+str(fail[:4]))
    return stats
if __name__=='__main__':
    root=Path(sys.argv[1])
    items=load(root,True)
    print(len(items),envelope(items),flush=True)
    print(clash(items,root))

def additional(views,s):
    # At most one non-envelope component span per axis. Use the view with a free lane.
    ext=views['box'];parts=views['parts']
    if 'generated' in views:return
    marked=set()
    for axis in (0,1,2):
        lengths=[(b[axis][1]-b[axis][0],n,b) for n,b in parts.items()]
        allowed=[row for row in lengths if 30<=row[0]*s<=(ext[axis][1]-ext[axis][0])*s-10]
        if allowed:
            size,n,bb=max(allowed)
            if (n,round(size,5)) not in marked:
                marked.add((n,round(size,5)))
                yield axis,n,bb,size

def measurements(items,v,rd,scale):
    size=lambda pair:pair[1]-pair[0]
    center=lambda pair:sum(pair)/2
    box=v['parts']
    dims={'overall-'+ax:size(pair) for ax,pair in zip('xyz',v['box'])}
    if not rd:
        if 'omit' in v.get('generated',{}):
            del dims['overall-'+v['generated']['omit']]
        dims.update({'span-'+str(axis):size for axis,n,b,size in additional(v,scale)})
        for i,(_,_,a,b,_,_) in enumerate(v.get('generated',{}).get('dims',[])):
            dims['feature-'+str(i)]=b-a
        return dims
    def circles(n):
        for e in items[n].Edges():
            if e.geomType()=='CIRCLE':yield e.arcCenter().toTuple(),e.radius()
    xs=[center(box['shaft'+k][0]) for k in '123']
    mounts={(round(o[0],6),round(o[1],6)) for o,r in circles('foot') if abs(r-8.5)<EPS}
    demand(len(mounts)==4,'地脚孔数量错误')
    v['mount_centers']=sorted(mounts)
    def span(seq):return max(seq)-min(seq)
    def keyslot(name,r):
        ys=[p[1] for p,rad in circles(name) if abs(rad-r)<EPS and abs(p[1])>120]
        demand(len(set(round(y,5) for y in ys))==2,'端部键槽错误')
        return span(ys)+2*r
    def shaft_end(name,index):
        end=box[name][1][index]
        return 2*max(r for p,r in circles(name) if abs(p[1]-end)<EPS)
    dim_y=lambda n:box[n][1]
    dims.update({'a1':xs[1]-xs[0],'a2':xs[2]-xs[1],
        'axis-height':center(box['shaft1'][2])-box['foot'][2][0],
        'mount-x':span([p[0] for p in mounts]),'mount-y':span([p[1] for p in mounts]),
        'bearing-span':center(dim_y('outer3_rear'))-center(dim_y('outer3_front')),
        'gear-offset':center(dim_y('G4'))-center(dim_y('G2')),
        'input-length':dim_y('shaft1')[1]-dim_y('cap_1_rear')[1],
        'output-length':dim_y('cap_3_front')[0]-dim_y('shaft3')[0],
        'input-d':shaft_end('shaft1',1),'output-d':shaft_end('shaft3',0),
        'key-in':keyslot('shaft1',4),'key-out':keyslot('shaft3',7),
        'floor':size(box['foot'][2]),'base-depth':size(dim_y('foot')),
        'flange':
            span([z for n in ('cover','body') for (x,y,z),r in circles(n) if abs(r-5.5)<EPS and abs(abs(y)-104)<EPS]),
        'case-depth':span([round(o[1],5) for n in ['body','cover'] for o,r in circles(n)
                           if abs(r-26)<EPS and abs(o[0])<EPS and abs(o[1])<95])})
    for i in range(1,5):dims['width'+str(i)]=size(dim_y('G'+str(i)))
    return dims
