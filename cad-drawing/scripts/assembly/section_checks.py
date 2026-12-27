"""Independent geometric checks for the single-loop, solid-dash ANSI31 sections.

The cutter used for export is not used to classify the resulting linework.
Holes, multiple loops and non-linear boundaries require a different contract.
"""
from math import cos,sin,radians,hypot,dist
from collections import Counter
from fractions import Fraction

def check(ok,reason):
    if not ok:raise ValueError(reason)

def section_coverage(pts,strokes,angle,pitch):
    """Intersect each actual hatch scan line with the boundary by parity."""
    c,s=cos(radians(angle)),sin(radians(angle))
    def rotate(p):
        x,y=p
        return x*c+y*s, y*c-x*s
    ring=list(map(rotate,pts))
    borders=list(zip(ring,ring[1:]+ring[:1]))
    by_row={}
    tol=5e-6
    for a,b in strokes:
        (l,y),(r,z)=rotate(a),rotate(b)
        check(abs(y-z)<tol,'剖面线方向错误')
        row=round((y+z)/(2*pitch))
        check(abs(row*pitch-y)<tol,'剖面线间距或原点异常')
        by_row.setdefault(row,[]).append((min(l,r),max(l,r)))
    lo,hi=min(y for x,y in ring),max(y for x,y in ring)
    for row in range(int(lo//pitch)-1,int(hi//pitch)+2):
        y=row*pitch
        intersections=[]
        for (a,b),(u,v) in borders:
            if (b>y)!=(v>y):
                intersections.append(a+(u-a)*(y-b)/(v-b))
        intersections.sort()
        expected=[(a,b) for a,b in zip(intersections[::2],intersections[1::2]) if b-a>1e-6]
        actual=sorted(by_row.pop(row,[]))
        check(len(actual)==len(expected) and all(dist(a,b)<tol for a,b in zip(actual,expected)),
              f'剖面线跨出材料、缺失或重复，扫描行 {row}')
    check(not by_row,'剖面线落在区域之外')

def semantic_check(ms,p,style,meta):
    """Validate component positions, shaft cross-view alignment and table data."""
    def local(e,view):
        c=e.dxf.center; ox,oy=style['views'][view]
        return (round(c.x-ox,6),round(c.y-oy,6),round(e.dxf.radius,6))
    circles=ms.query('CIRCLE')
    def measured(view,key):
        return Counter(local(e,view) for e in circles if meta(e)==(view,key))
    pins=measured('plan','pin')
    check(pins==Counter((x,y,3) for x,y in p['locating_pins']) and sum(pins.values())==2,'定位销数量或孔位不一致')
    check(measured('plan','foot')==Counter((x,y,p['mount_d']/2) for x in p['mount_x'] for y in p['mount_y']),'地脚孔遗漏或偏移')
    check(measured('plan','bolt-hole')==Counter((x,y,5.5) for x in p['flange_x'] for y in [-104,104]),'合箱孔数量或位置错误')
    labels={}; words=[]
    for t in ms.query('TEXT'):
        words.append(t.dxf.text)
        view,key=meta(t)
        if key.startswith(('train','bom','fits')):
            check(key not in labels,'重复表格单元')
            labels[key]=t.dxf.text
    for part,qty in [(27,2*len(p['flange_x'])),(28,sum(pins.values()))]:
        check(labels.get(f'bom{34-part}-3')==str(qty),'数量栏与孔位不一致')
    ratio=Fraction(1)
    centers=[0]
    for i,g in enumerate(p['stages']):
        a,b=g['z']; m=g['m']
        r1,r2=a*m/2,b*m/2
        ratio*=Fraction(b,a)
        centers.append(centers[-1]+r1+r2)
        row=[('高速级','低速级')[i],f'{m:g}',f'{a} / {b}',f'{2*r1:g} / {2*r2:g}',
             ' / '.join(map(str,g['width'])),f'{r1+r2:g}']
        check([labels.get(f'train{i+1}-{j}') for j in range(6)]==row,'传动参数表与齿数不一致')
        for j,(z,r) in enumerate([(a,r1),(b,r2)]):
            number=2*i+j+1
            check(labels.get(f'bom{34-5-number}-2')==f'm{m:g}   z{z}','齿轮明细与参数表不一致')
            faces=[h for h in ms.query('HATCH') if meta(h)==('plan',f'gear{number}')]
            check(len(faces)==2,'轮体剖面不成对')
            for face in faces:
                radii=[abs(pt[0]-style['views']['plan'][0]-centers[i+j]) for pt in face.paths[0].vertices]
                check(abs(max(radii)-(r-1.25*m))<1e-4,'轮体齿根与齿数不一致')
    check([v for v in words if v.startswith('i =')]==[f'i = {ratio}'],'标题栏传动比不符')
    check(f"RD-012     /     REV. {p['revision']}" in words,'版本号不符')
    balls=Counter()
    for x,d,(od,_) in zip(centers,p['shafts'],p['bearings']):
        for q in [-1,1]:
            for s in [-1,1]:
                balls[x+q*(od+d)/4,s*p['bearing_y'],round(.146*(od-d),6)]+=1
        check((x,0,od/2+12) in measured('front','circle'),'主视端盖偏离轴心')
    check(balls==measured('plan','ball'),'剖面轴承与轴位不符')
