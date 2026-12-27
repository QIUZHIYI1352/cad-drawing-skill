from math import hypot
import ezdxf
from ezdxf.enums import TextEntityAlignment
from parts import design, require, match, EPS

def num(x):
    return f'{x:.6f}'.rstrip('0').rstrip('.')

def labels(p, s, t):
    x=t['panel']+8
    flange=p['kind']=='flange'
    name='FLANGE' if flange else 'GRID PLATE'
    values=([f'BORE    Ø{num(p["bore_d"])}  THRU AT O',
             f'{p["count"]} x Ø{num(p["hole_d"])}  THRU  /  EQ SP',
             f'PCD    Ø{num(p["pcd"])}  AT O',
             f'START    {num(p["start_deg"])}°  CCW FROM +X']
            if flange else
            [f'{p["nx"]*p["ny"]} x Ø{num(p["hole_d"])}  THRU',
             f'GRID    {p["nx"]} COL x {p["ny"]} ROW',
             f'PITCH    X {num(p["pitch_x"])}   Y {num(p["pitch_y"])}',
             'GRID CENTER    O'])
    items=[(275,'01   /   PART DEFINITION','small'),(258,name,'title'),
           (236,'02   /   HOLE PATTERN','small'),
           *[(222-i*12,v,'normal') for i,v in enumerate(values)],
           (162,'03   /   DATUM & PROJECTION','small'),
           (149,'O = PLAN CENTER, BASE Z = 0','normal'),
           (138,'+X RIGHT   /   +Y UP   /   +Z OUT','normal'),
           (127,'THIRD ANGLE   /   TOP & FRONT','normal'),
           (107,'04   /   GENERAL TOLERANCE','small'),(95,p['tolerance'],'normal'),
           (81,'05   /   PROCESS NOTE','small'),(69,p['note'],'normal'),
           (47,p['id'],'heading'),(33,f'SCALE  1:{s}     mm     deg     REV  {p["revision"]}','normal'),
           (19,t['version']+'     /     SHEET  1 OF 1','small')]
    return [(x,y,v,k,'DIM' if 180<y<230 else 'TITLE') for y,v,k in items]

def draw(p,t,s,gap,projection,path):
    w,h,holes,*_=design(p)
    thick=p['thickness']
    flange=p['kind']=='flange'
    if projection:
        # Project the measured STEP edges, restoring nominal coordinates only
        # within the kernel round-off range. Measured values are logged separately.
        a,b,z,top_edges=projection
        def nominal(measured,target):
            require(abs(measured-target)<1e-7,'STEP 投影与设计不符')
            return target
        w,h,thick=nominal(a,w),nominal(b,h),nominal(z,thick)
        targets=match(top_edges,holes)
        holes=[tuple(nominal(value,ref) for value,ref in zip(edge,target))
               for edge,target in zip(top_edges,targets)]
    doc=ezdxf.new('R2010',setup=['linetypes'],units=ezdxf.units.MM)
    doc.header['$MEASUREMENT']=1
    doc.header['$LTSCALE']=s
    for name,pattern in t['patterns'].items():
        doc.linetypes.add(name,pattern=pattern)
    for k,(color,line,weight) in t['layers'].items():
        doc.layers.add(k,color=color,linetype=line,lineweight=weight)
    style=t['style']
    doc.styles.add(style,font=t['font'])
    doc.dimstyles.new(style,dxfattribs=dict(dimtxsty=style,dimtxt=t['text']['dimension'],
        dimblk=t['arrow_type'],dimasz=t['arrow'],dimscale=s,dimdec=6,dimzin=8,dimdsep=46,dimtad=1,
        dimgap=1,dimexe=1.5,dimexo=1.5,dimtih=0,dimtoh=0,dimclrd=256,dimclre=256,dimclrt=256))
    ms=doc.modelspace()
    ox,oy=t['origin']
    pw,ph=t['sheet']
    m=t['margin']
    fy=(t['front_y']-oy)*s
    def pos(x,y):
        return ((x-ox)*s,(y-oy)*s)
    def line(a,b,k):
        ms.add_line(a,b,dxfattribs={'layer':k})
    def box(a,b,c,d,k):
        ms.add_lwpolyline([(a,b),(c,b),(c,d),(a,d)],close=True,dxfattribs={'layer':k})
    box(*pos(m,m),*pos(pw-m,ph-m),'FRAME')
    line(pos(t['panel'],m),pos(t['panel'],ph-m),'TITLE')
    for y in [58,116,173,246]:
        line(pos(t['panel'],y),pos(pw-m,y),'TITLE')
    for x,y,value,size,k in labels(p,s,t):
        ms.add_text(value,height=t['text'][size]*s,dxfattribs={'layer':k,'style':style}).set_placement(
            pos(x,y),align=TextEntityAlignment.MIDDLE_LEFT)
    def circle(x,y,r,k='OUTLINE'):
        ms.add_circle((x,y),r,dxfattribs={'layer':k})
    if flange:
        circle(0,0,w/2)
        circle(0,0,p['pcd']/2,'CENTER')
    else:
        box(-w/2,-h/2,w/2,h/2,'OUTLINE')
    line((-w/2-4*s,0),(w/2+4*s,0),'CENTER')
    line((0,-h/2-4*s),(0,h/2+4*s),'CENTER')
    hidden=[]
    for x,y,r in holes:
        circle(x,y,r)
        l=r+min(s,r/3)
        if abs(y)>EPS:
            line((x-l,y),(x+l,y),'CENTER')
        if abs(x)>EPS:
            line((x,y-l),(x,y+l),'CENTER')
        for u in (x-r,x+r):
            if all(abs(u-v)>1e-9 for v in hidden):
                hidden.append(u)
    box(-w/2,fy-thick/2,w/2,fy+thick/2,'OUTLINE')
    for u in hidden:
        line((u,fy-thick/2),(u,fy+thick/2),'HIDDEN')
    def dim(a,b,base,angle=0,text='<>'):
        obj=ms.add_linear_dim(base=base,p1=a,p2=b,angle=angle,text=text,dimstyle=style,
                          dxfattribs={'layer':'DIM'})
        span=hypot(b[1]-a[1],b[0]-a[0])
        clearance=(len(num(span))*t['text']['dimension']+2)*s
        if span<clearance and angle==90:
            obj.set_location((base[0]-4*s,b[1]+clearance/2+2*s))
        obj.render()
    y=0 if flange else h/2
    dim((-w/2,y),(w/2,y),(0,h/2+gap*s),text='Ø<>' if flange else '<>')
    if not flange:
        dim((w/2,-h/2),(w/2,h/2),(w/2+gap*s,0),90)
    dim((w/2,fy-thick/2),(w/2,fy+thick/2),(w/2+gap*s,fy),90)
    doc.set_modelspace_vport(height=ph*s,center=pos(pw/2,ph/2))
    doc.saveas(path)
