from math import *
from pathlib import Path
import json,ezdxf
from ezdxf.enums import TextEntityAlignment as Align
from collections import defaultdict
from contextlib import contextmanager
assets=Path(__file__).resolve().parents[2]/'assets'
style=json.loads((assets/'a0-assembly.json').read_text())
from train import analyse,current,pair
P=current()
TRAIN=analyse(P)
D=P['shafts']
A=[s['m']*sum(s['z'])/2 for s in P['stages']]
X=[0,A[0],sum(A)]
L,R,Y,I,B,T=P['case']
G=[]
for k,s in enumerate(P['stages']):
    for j,z in enumerate(s['z']):
        m=s['m'];r=m*z/2
        G.append((X[k+j],s['y'],s['width'][j],r,r+m,r-1.25*m,P['gear_seats'][2*k+j]/2))
doc=ezdxf.new('R2010',setup=['linetypes'],units=4)
doc.header['$LTSCALE']=2.3
doc.header['$MEASUREMENT']=1
doc.header['$FILLMODE']=1
for k,(c,l,w) in style['layers'].items():doc.layers.add(k,color=c,linetype=l,lineweight=w)
doc.styles.add('CN',font=style['font'])
doc.styles.add('LATIN',font='DejaVuSans.ttf')
doc.appids.add('RD')
doc.dimstyles.new('RD',dxfattribs=dict(dimtxsty='LATIN',dimtxt=style['dimension'],dimasz=3.4,dimblk='OPEN',
    dimgap=1.5,dimexe=2.2,dimexo=1.5,dimtad=1,dimdec=3,dimzin=8,dimdsep=46,
    dimtih=0,dimtoh=0,dimclrd=256,dimclre=256,dimclrt=256))
ms=doc.modelspace()
offset=(0,0)
view='sheet'
factor=1
@contextmanager
def space(name,origin=None,zoom=1):
    global offset,view,factor
    prev=(offset,view,factor)
    offset=origin or style['views'][name];view=name;factor=zoom
    try:yield
    finally:offset,view,factor=prev
def pt(x,y):return x*factor+offset[0],y*factor+offset[1]
def at(k):return {'layer':k}
def tag(e,key):
    e.set_xdata('RD',[(1000,view),(1000,str(key))])
    return e
def text(x,y,v,size='text',center=True,k='LABEL',key='note',angle=0):
    e=ms.add_text(str(v),height=style[size],dxfattribs=dict(style='CN',layer=k,rotation=angle))
    e.set_placement(pt(x,y),align=Align.MIDDLE_CENTER if center else Align.MIDDLE_LEFT)
    return tag(e,key)
lines=defaultdict(list)
def line(x,y,u,v,k='OUTLINE'):
    x,y=pt(x,y);u,v=pt(u,v)
    if hypot(x-u,y-v)<1e-7:return
    if x==u or y==v:
        vert=x==u
        lo,hi=sorted((y,v) if vert else (x,u))
        lines[(vert,x if vert else y)].append((lo,hi,k))
    else:ms.add_line((x,y),(u,v),dxfattribs=at(k))
def emit():
    order='FRAME CUT OUTLINE DETAIL TITLE HIDDEN AXIS PITCH OIL LEADER DIM'.split()
    for (vert,key),spans in lines.items():
        values=sorted({n for a,b,k in spans for n in (a,b)})
        pieces=[]
        for a,b in zip(values,values[1:]):
            active=[k for lo,hi,k in spans if lo<=a and b<=hi]
            if not active:continue
            k=min(active,key=order.index)
            if pieces and pieces[-1][2]==k and pieces[-1][1]==a:pieces[-1]=(pieces[-1][0],b,k)
            else:pieces.append((a,b,k))
        for a,b,k in pieces:
            if b-a>1e-7:ms.add_line((key,a) if vert else (a,key),(key,b) if vert else (b,key),dxfattribs=at(k))
def path(points,k='OUTLINE',close=False):
    for a,b in zip(points,points[1:]+points[:1] if close else points[1:]):line(*a,*b,k)
def fill(points,part):
    h=ms.add_hatch(dxfattribs=at('HATCH'))
    ang,step=style['fill'][part]
    h.set_pattern_fill('ANSI31',color=256,angle=ang-45,scale=step/3.175)
    h.paths.add_polyline_path([pt(*p) for p in points],is_closed=True)
    tag(h,part)
def section(pts,part,k='OUTLINE'):
    fill(pts,part)
    path(pts,k,True)
def rect(x,y,u,v,k='OUTLINE',part=None):
    pts=[(x,y),(u,y),(u,v),(x,v)]
    if part:fill(pts,part)
    path(pts,k,True)
def circle(x,y,r,k='OUTLINE',key='circle'):
    return tag(ms.add_circle(pt(x,y),r*factor,dxfattribs=at(k)),key)
def arc(x,y,r,a,b,k='DETAIL'):
    ms.add_arc(pt(x,y),r*factor,a,b,dxfattribs=at(k))
def axis(x,y,r):
    line(x-r,y,x+r,y,'AXIS');line(x,y-r,x,y+r,'AXIS')
def dim(name,x,y,u,v,base,angle=0,chain=False,label='<>',skip2=False):
    e=ms.add_linear_dim(base=pt(*base),p1=pt(x,y),p2=pt(u,v),angle=angle,text=label,
         override={'dimse1':int(chain),'dimse2':int(skip2),'dimlfac':1/factor},dimstyle='RD',dxfattribs=at('DIM'))
    e.render();tag(e.dimension,name)
def bolt(x,y,r):
    path([(x+r*cos(i*pi/3),y+r*sin(i*pi/3)) for i in range(6)],'DETAIL',True)
    circle(x,y,r*.81,'DETAIL')
def pin(x,y,r,key='pin'):
    circle(x,y,r,key=key)
    arc(x,y,r*.82,18,285)
    axis(x,y,r+2)
def leader(n,x,y,u,v):
    # Every BOM item gets one balloon and a dot terminating inside the part.
    a,b=pt(x,y);c,d=pt(u,v);r=5.25
    ll=hypot(c-a,d-b)
    tag(ms.add_line((a,b),(c+(a-c)*r/ll,d+(b-d)*r/ll),dxfattribs=at('LEADER')),str(n))
    circle(u,v,r/factor,'LEADER','balloon'+str(n))
    circle(x,y,.68/factor,'LEADER','dot'+str(n))
    text(u,v,n,'num',True,'LEADER','id'+str(n))
def hexside(x,y,r,h):
    rect(x-r,y,x+r,y+h,'DETAIL')
    for i in [-1,1]:line(x+i*r/2,y,x+i*r/2,y+h,'DETAIL')
    path([(x-r,y+h*.72),(x-.75*r,y+h),(x-.5*r,y+.72*h),(x-.24*r,y+h),(x+.24*r,y+h),(x+.5*r,y+.72*h),(x+.75*r,y+h),(x+r,y+.72*h)],'DETAIL')
def oil(x,y,u):
    line(x,y,u,y,'OIL')
    for xp in (x+9,u-9):
        path([(xp-3,y+5),(xp,y),(xp+3,y+5)],'OIL')
        for j in (1,2,3):line(xp-4+j,y-j*1.4,xp+4-j,y-j*1.4,'OIL')
