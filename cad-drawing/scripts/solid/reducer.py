import json,sys,os
from pathlib import Path
from math import *
src=Path(__file__).resolve().parent
assets=src.parents[1]/'assets'
sys.path.insert(0,str(src.parent/'assembly'))
from train import configure,analyse
out=Path(sys.argv[1])
P=configure([int(z) for z in sys.argv[2:]] or None)
analysis=analyse(P)
P['revision']='F'+P['revision'][1:]
P['materials']=json.loads((assets/'materials.json').read_text())
alpha=radians(P['pressure'])
S=P['stages']
D=P['shafts']
A=[s['m']*sum(s['z'])/2 for s in S]
from core import demand
from mechanism import select,solve,lookup,keycode,key_shape,bearing_shapes,csvfile
csvfile(out/'catalog.csv',[['种类','代号','参考','d 或 b','D 或 h','B 或 L','数量'],*select(P)])
datums=solve(P)['datums']
X=datums[:3]
L,R,Y,I,B,T=P['case']
G=[]
for k,s in enumerate(S):
    for j,z in enumerate(s['z']):
        m=s['m']
        r=z*m/2
        G.append(dict(z=z,m=m,r=r,ra=r+m,rf=r-1.25*m,x=X[k+j],y=datums[3+2*k+j],b=s['width'][j],shaft=P['gear_seats'][2*k+j]/2,
                      phase=pi+pi/z if j else 0,web=[None,(82,34,58,14,15),None,(103,47,75,18,18)][k*2+j]))
def polar(r,a):return (r*cos(a),r*sin(a))
def tooth(g):
    r,z,ra,rf=[g[k] for k in ('r','z','ra','rf')]
    rb=r*cos(alpha)
    t0=sqrt(max(0,(rf/rb)**2-1))
    t1=sqrt((ra/rb)**2-1)
    def flank(t):
        a=pi/(2*z)+tan(alpha)-alpha-(t-atan(t))-P['tooth_thinning_per_gear']/(2*r)
        return rb*sqrt(1+t*t),a
    return [flank(t0+(t1-t0)*i/10) for i in range(11)]
def outlines(g):
    f=tooth(g);pitch=2*pi/g['z']
    for i in range(g['z']):
        a=g['phase']+pitch*i
        yield (a, [polar(r,a-phi) for r,phi in f], [polar(r,a+phi) for r,phi in reversed(f)],
               f[0][1], f[-1][1],pitch)
def holes(g):
    _,_,pc,r,_=g['web']
    return [(g['x']+pc*cos(i*pi/3+pi/6),pc*sin(i*pi/3+pi/6),r) for i in range(6)]

def check():
    for g in G:
        demand(g['z']>=18 and g['rf']>g['shaft'] and tooth(g)[-1][1]>0, '齿数、齿根或齿顶异常')
        if g['web']:
            rim,hub,pc,rad,w=g['web']
            demand(g['shaft']<hub<pc-rad<pc+rad<rim<g['rf'] and w<g['b'], '轮辐与轮缘尺寸异常')
        demand(L+14<g['x']-g['ra'] and g['x']+g['ra']<R-14 and g['ra']<min(-B-18,T-14), '齿轮超出箱体径向范围')
        demand(abs(g['y'])+g['b']/2<I, '齿轮超出箱体轴向范围')
    for i in [0,2]:
        a,b=G[i:i+2]
        demand(abs(b['x']-a['x']-b['r']-a['r'])<1e-8, '齿轮中心距不符')
    demand(G[1]['y']+G[1]['b']/2<G[2]['y']-G[2]['b']/2, '两级齿轮轴向重叠')
    for j,g in enumerate(G):
        for x,d in zip(X,D):
            demand(x==g['x'] or abs(x-g['x'])>d/2+g['ra'], '齿轮与非配合轴干涉')
check()
import cadquery as cq
V=cq.Vector
assy=cq.Assembly(name='RD012')
parts=[]
def add(name,shape,mat,cover=False):
    if isinstance(shape,cq.Workplane):shape=shape.val()
    if not shape.isValid() or len(shape.Solids())!=1 or shape.Volume()<=0:raise ValueError(name)
    color=cq.Color(*P['materials'][mat])
    assy.add(shape,name=name,color=color)
    parts.append(dict(name=name,mat=mat,cover=cover,solids=len(shape.Solids()),volume=shape.Volume(1e-7)))
def box(x0,x1,y0,y1,z0,z1,rad=0):
    o=cq.Workplane().box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
    return (o.edges('|Z').fillet(rad) if rad else o).val()
def tube(x,a,b,r,bore=0,z=0):
    a,b=sorted([a,b])
    v=(0,1,0)
    def cyl(rr):return cq.Solid.makeCylinder(rr,b-a,(x,a,z),v)
    return cyl(r).cut(cyl(bore)) if bore else cyl(r)
def vertical(x,y,a,b,r):
    return cq.Solid.makeCylinder(r,b-a,(x,y,a))
def hexhead(x,y,z,r,length,side=0):
    o=cq.Workplane().polygon(6,2*r).extrude(length).edges('>Z').chamfer(.55).val()
    if side:o=o.rotate((0,0,0),(1,0,0),-90*side)
    return o.translate((x,y,z))
def rim(g):
    def vec(xy):return V(xy[0],xy[1],0)
    def arc(r,a,b):
        return cq.Edge.makeThreePointArc(*(vec(polar(r,t)) for t in (a,(a+b)/2,b)))
    rf,ra=g['rf'],g['ra'];edges=[]
    for a,left,right,root,tip,step in outlines(g):
        radial=tooth(g)[0][0]>rf+1e-8
        if radial:edges.append(cq.Edge.makeLine(vec(polar(rf,a-root)),vec(left[0])))
        edges.append(cq.Edge.makeSpline([vec(v) for v in left]))
        edges.append(arc(ra,a-tip,a+tip))
        edges.append(cq.Edge.makeSpline([vec(v) for v in right]))
        if radial:edges.append(cq.Edge.makeLine(vec(right[-1]),vec(polar(rf,a+root))))
        edges.append(arc(rf,a+root,a+step-root))
    wire=cq.Wire.assembleEdges(edges)
    bore=g['web'][0] if g['web'] else g['shaft']
    hole=cq.Wire.makeCircle(bore,(0,0,0),(0,0,1))
    shape=cq.Solid.extrudeLinear(wire,[hole],(0,0,g['b']))
    return shape.rotate((0,0,0),(1,0,0),90).translate((g['x'],g['y']+g['b']/2,0))
def key(i):
    g=G[i]
    return key_shape(keycode(P['keys'][i])).translate((g['x'],g['y'],g['shaft']))

for i,g in enumerate(G):
    x,y,b=g['x'],g['y'],g['b']
    gear=rim(g)
    if g['web']:
        outer,hub,pc,hr,w=g['web']
        web=tube(x,y-w/2,y+w/2,outer,hub)
        for hx,z,r in holes(g):web=web.cut(tube(hx,y-w,y+w,r,z=z))
        gear=gear.fuse(web,tube(x,y-b/2,y+b/2,hub,g['shaft'])).clean()
    gear=gear.cut(key(i))
    add('G%d'%(i+1),gear,['chrome','gold','chrome','light'][i])
    add('key%d'%(i+1),key(i),'steel')

drills=[]
for i,(x,d,(a,b),(od,bw)) in enumerate(zip(X,D,P['ends'],P['bearings'])):
    r=d/2
    steps=[[(-51,r),(-13,15),(-7,17.5),(66,14.5),(b,r)],
           [(-49,r),(-15,20),(1,24),(53,20),(b,r)],
           [(-67,r),(-5,29),(3,32),(51,27.5),(b,r)]][i]
    shaft=None
    for end,radius in steps:
        body=tube(x,a,end,radius)
        shaft=body if shaft is None else shaft.fuse(body)
        a=end
    for j,g in enumerate(G):
        if g['x']==x:shaft=shaft.cut(key(j))
    if i!=1:
        s=1 if not i else -1
        l,h,width,depth=(123,166,8,3) if not i else (122,182,14,5)
        slot=cq.Workplane('XY',origin=(x,s*(l+h)/2,r-depth)).slot2D(h-l,width,90).extrude(depth+2).val()
        end=P['ends'][i][int(s>0)]
        shaft=shaft.cut(slot).cut(tube(x,end-s*16,end,d*.115))
    add('shaft%d'%(i+1),shaft.clean(),'chrome')
    for s in [-1,1]:
        tag='%d_%s'%(i+1,'rear' if s==1 else 'front')
        cen=datums[7+int(s>0)]
        o=od/2;delta=(o-r)/4
        for label,shape in bearing_shapes(P['bearing_codes'][i]):
            name='ball'+tag+'_'+label[4:] if label.startswith('ball') else label+tag
            add(name,shape.translate((x,cen,0)),'light' if label.startswith('ball') else 'chrome')
        through=(i==0 and s==1) or (i==2 and s==-1)
        bore=P['seal_od'][i]/2 if through else 0
        cap=tube(x,s*94,s*108,o+12,bore).fuse(tube(x,s*108,s*112,o-1,bore))
        cap=cap.fuse(tube(x,s*(abs(cen)+bw/2),s*94,o,o-delta))
        for j in range(6):
            dx,z=polar(o+6,j*pi/3+pi/6)
            cap=cap.cut(tube(x+dx,s*93,s*109,2.75,z=z))
            drills.append(tube(x+dx,s*81,s*95,2.5,z=z))
            screw=hexhead(x+dx,s*108,z,4.8,5,s).fuse(tube(x+dx,s*83,s*108,2.5,z=z))
            add('screw'+tag+'_'+str(j),screw,'chrome')
        add('cap_'+tag,cap.clean(),'edge')
        if through:add('seal_'+tag,tube(x,s*102,s*111,bore,r),'seal')
for i,(x,r,bore,a,b) in enumerate([(0,17,12.5,-73.5,-51),(0,17,14.5,-7,66),
                                     (0,17,12.5,66,73.5),(X[1],22,17.5,-72.5,-49),
                                     (X[1],22,17.5,53,72.5),(X[2],30,25,-71,-67),
                                     (X[2],32,25,51,71)]):
    add('spacer%d'%i,tube(x,a,b,r,bore),'steel')
for i,(x,y) in enumerate(P['locating_pins']):
    add('pin'+str(i+1),vertical(x,y,-14,14,3),'gold')
    drills.append(vertical(x,y,-20,20,3))
for i,x in enumerate(P['flange_x']):
    for s in [-1,1]:
        y=s*104
        drills.append(vertical(x,y,-20,20,5.5))
        add('split_bolt%d_%d'%(i,s),vertical(x,y,-15,15,5).fuse(hexhead(x,y,15,8.6,7)),'steel',True)
for x in P['mount_x']:
    for y in P['mount_y']:drills.append(vertical(x,y,-16,16,12.5))
for top in (False,True):
    z0,z1=(0,T) if top else (B+18,0)
    fl0,fl1=(0,15) if top else (-15,0)
    shell=box(L,R,-Y,Y,z0,z1,16)
    if top:shell=cq.Workplane(obj=shell).edges('>Z').fillet(25).val()
    shell=shell.fuse(box(L-10,R+10,-113,113,fl0,fl1,13))
    void=box(L+14,R-14,-I,I,-1 if top else B+22,T-14 if top else 1,8)
    if top:void=cq.Workplane(obj=void).edges('>Z').fillet(13).val()
    shell=shell.cut(void)
    for x,(od,w) in zip(X,P['bearings']):
        shell=shell.cut(tube(x,-120,120,od/2))
        for s in [-1,1]:shell=shell.cut(tube(x,94*s,116*s,od/2+12.5))
    shell=shell.cut(*drills)
    if top:
        shell=shell.cut(box(139,241,-33,33,T-16,T+2,8))
        for x in [132,248]:
            for y in [-42,42]:shell=shell.cut(vertical(x,y,T-12,T+1,3))
    else:
        for x,z,r in [(416,-129,8),(15,-94,16)]:shell=shell.cut(tube(x,-95,-68,r,z=z))
    add('cover' if top else 'body',shell.clean(),'cast',top)
u,v,half,ht=P['base']
foot=box(u,v,-half,half,B,B+ht,12)
for x in P['mount_x']:
    for y in P['mount_y']:foot=foot.cut(vertical(x,y,B-1,B+ht+1,P['mount_d']/2))
add('foot',foot,'cast')
for i,x in enumerate([60,205,388]):
    for s in [-1,1]:
        rib=cq.Workplane('YZ',origin=(x-5,0,0)).polyline([(s*94,-153),(s*110,-153),(s*101,-15),(s*94,-15)]).close().extrude(10)
        add('rib%d_%d'%(i,s),rib,'edge')
lid=box(119,261,-55,55,T,T+7,9).cut(vertical(190,0,T-1,T+8,7))
for x in [132,248]:
    for y in [-42,42]:
        lid=lid.cut(vertical(x,y,T-1,T+8,3.25))
        add('lid_screw%d_%d'%(x,y),hexhead(x,y,T+7,6,5).fuse(vertical(x,y,T-10,T+7,3)),'chrome',True)
add('inspection',lid,'edge',True)
add('breather',vertical(190,0,T+7,T+22,12).fuse(vertical(190,0,T-2,T+7,7)).cut(vertical(190,0,T-3,T+23,3)),'steel',True)
add('plug',hexhead(416,-94,-129,12,8,-1).fuse(tube(416,-94,-74,8,z=-129)),'gold')
add('sight',tube(15,-99,-94,18,z=-94).fuse(tube(15,-94,-76,16,z=-94)),'gold')
add('glass',tube(15,-100,-99,13,z=-94),'light')
print('STEP',len(parts),flush=True)
assy.export(str(out/'model.step'))
for name,data in [('parts',parts),('parameters',P),('train',analysis)]:
    (out/(name+'.json')).write_text(json.dumps(data,indent=2))
