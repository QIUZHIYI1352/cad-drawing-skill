"""HLR of the complete and half-space-cut STEP assembly. No schematic geometry."""
from core import *
from shapely.geometry import Polygon
import numpy as np

VIEWS={'front':((0,-1,0),(1,0,0)),'plan':((0,0,1),(1,0,0)),'side':((-1,0,0),(0,-1,0))}
def uv(p,view):
    return {'front':(p.x,p.z),'plan':(p.x,p.y),'side':(-p.y,p.z)}[view]
def path(e):
    if e.geomType()=='LINE':return [e.startPoint(),e.endPoint()]
    pts,_=e.sample(.000035)
    if e.IsClosed():pts.append(pts[0])
    return pts
def edge(e):
    a,b=e.startPoint(),e.endPoint()
    def xy(v):return [v.x,v.y]
    if e.geomType()=='CIRCLE':
        o=e.arcCenter(); r=e.radius()
        if e.IsClosed():return ['C',xy(o),r]
        if e.normal().z<0:a,b=b,a
        return ['A',xy(o),r,xy(a),xy(b)]
    if e.geomType()=='LINE':return ['L',xy(a),xy(b)]
    pts=[xy(v) for v in path(e)]
    return ['P',pts]
def hlr(shapes,view,hidden=False):
    normal,right=VIEWS[view] if view!='iso' else ((1,1,1),(-1,1,0))
    algo=HLRBRep_Algo()
    algo.Add(cq.Compound.makeCompound(shapes).wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(),gp_Dir(*normal),gp_Dir(*right))))
    algo.Update();algo.Hide()
    h=HLRBRep_HLRToShape(algo)
    res=[]
    for getter in ([h.HCompound,h.OutLineHCompound] if hidden else [h.VCompound,h.OutLineVCompound,h.Rg1LineVCompound]):
        v=getter()
        if v.IsNull():continue
        BRepLib.BuildCurves3d_s(v)
        for e in cq.Shape.cast(v).Edges():
            if e.Length()>1e-6:res.append(edge(e))
    return res
def contour(w,view):
    demand(w.IsClosed(),'未闭合截面')
    pts,_=w.sample(.000035)
    return [uv(pt,view) for pt in pts]
def cut(items,view,coord,rd):
    axis=2 if view=='plan' else 0
    positive=axis==0
    ext=envelope(items)
    demand(ext[axis][0]<coord<ext[axis][1],'切面超出装配')
    lo=[a-10 for a,b in ext];hi=[b+10 for a,b in ext]
    (lo if positive else hi)[axis]=coord
    tool=cq.Solid.makeBox(*(b-a for a,b in zip(lo,hi)),lo)
    keep=[];zones=[];ncut=0
    for n,s in items.items():
        a,b=bounds(s)[axis]
        if (positive and b<=coord+2e-7) or (not positive and a>=coord-2e-7):continue
        if (positive and a>=coord-2e-7) or (not positive and b<=coord+2e-7):
            keep.append(s);continue
        uncut=rd and n.startswith(('shaft','ball','key','screw','plug','split_bolt','pin','lid_screw'))
        if uncut and not (view=='plan' and n.startswith(('pin','split_bolt'))):
            keep.append(s);continue
        clipped=common(s,tool)
        if not clipped.Solids():continue
        keep.append(clipped)
        for face in clipped.Faces():
            if face.geomType()!='PLANE':continue
            if abs(face.Center().toTuple()[axis]-coord)>1e-6 or abs(face.normalAt().toTuple()[axis])<.99999999:continue
            outlines=[contour(w,view) for w in [face.outerWire(),*face.innerWires()]]
            poly=Polygon(outlines[0],outlines[1:])
            demand(poly.is_valid and abs(poly.area-face.Area())<max(.01,face.Area()*.0001),f'截面面积校验失败 {n} {poly.area} {face.Area()}')
            zones.append([n,face.Area(),outlines])
            ncut+=1
    demand(ncut,'剖面未切中材料，须调整切面')
    return keep,zones
def project(items,root,rd,cut_z=None,cut_x=None):
    ext=envelope(items)
    z=cut_z if cut_z is not None else sum(ext[2])/2
    x=cut_x if cut_x is not None else sum(ext[0])/2
    if rd:z=0.;x=sum(bounds(items['shaft3'])[0])/2
    views={'box':ext,'z':z,'x':x}
    for view in VIEWS:
        if view=='front':
            keep=list(items.values());zones=[]
            hidden=hlr([items['foot']] if rd else keep,view,True)
        else:
            coord=z if view=='plan' else x
            fixed=rd or (cut_z if view=='plan' else cut_x) is not None
            candidates=[coord]
            if not fixed:
                axis=2 if view=='plan' else 0
                anchors=[sum(b[axis])/2 for b in (bounds(s) for s in items.values())]
                anchors.extend(ext[axis][0]+(ext[axis][1]-ext[axis][0])*f for f in [.25,.75,.375,.625])
                candidates+=sorted(set(anchors)-{coord},key=lambda a:(abs(a-coord),a))[:12]
            for candidate in candidates:
                try:keep,zones=cut(items,view,candidate,rd)
                except ValueError as e:
                    if not fixed and str(e).startswith('剖面未切中'):continue
                    raise
                views['z' if view=='plan' else 'x']=candidate
                break
            else:raise ValueError('自动切面均未切中材料，请指定 X 或 Z')
            hidden=[]
        edges=hlr(keep,view)
        demand(edges,'投影为空')
        print(view,len(keep),len(zones),Counter(e[0] for e in edges),flush=True)
        views[view]=dict(edges=edges,hidden=hidden,zones=zones)
    views['parts']={n:bounds(s) for n,s in items.items()}
    if rd:views['actual']=measurements(items,views,True,1)
    write(root/'views.json',views)
    return views
if __name__=='__main__':
    root=Path(sys.argv[1]);project(load(root,True),root,True)
