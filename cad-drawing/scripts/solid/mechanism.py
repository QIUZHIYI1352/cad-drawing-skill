"""RD-012 parallel-axis datums, bearing and key library, and interval chains."""
from core import *
import numpy as np
ASSETS=Path(__file__).resolve().parents[2]/'assets'
CAT=read(ASSETS/'standard-parts.json')
def lookup(kind,code):
    demand(kind in ('bearing','key') and code in CAT[kind]['sizes'],'标准件规格未收录 '+str(code))
    return CAT[kind]['sizes'][code]
def keycode(size):return 'A'+'x'.join(map(str,size))
def key_shape(code):
    w,h,l=lookup('key',code)
    return cq.Workplane('XY',origin=(0,0,-h/2)).slot2D(l,w,90).extrude(h).val()
def bearing_shapes(code):
    d,od,w=lookup('bearing',code)
    r,R=d/2,od/2
    delta=(R-r)/4
    def cyl(t):return cq.Solid.makeCylinder(t,w,(0,-w/2,0),(0,1,0))
    yield 'outer',cyl(R).cut(cyl(R-delta))
    yield 'inner',cyl(r+delta).cut(cyl(r))
    for j in range(8):
        a=math.pi*j/4
        yield 'ball'+str(j),cq.Solid.makeSphere(delta,((r+R)/2*math.cos(a),0,(r+R)/2*math.sin(a)),angleDegrees1=-90)
def select(p):
    rows=[]
    for i,code in enumerate(p['bearing_codes']):
        d,od,w=lookup('bearing',code)
        demand([d,od,w]==[p['shafts'][i],*p['bearings'][i]],'轴承内径、外径或宽度不符 '+code)
        rows.append(['深沟球轴承',code,CAT['bearing']['reference'],d,od,w,2])
    for size in p['keys']:
        code=keycode(size)
        rows.append(['A 型平键',code,CAT['key']['reference'],*lookup('key',code),1])
    return rows
def solve(p,extra=()):
    # Unknowns X1 X2 X3 / gear axial positions Y1..Y4 / two bearing station planes.
    rows=[]
    def eq(n,coeff,rhs):
        row=[0.]*9
        for k,v in coeff.items():row[k]=v
        rows.append((n,row,rhs))
    eq('输入轴基准',{0:1},0)
    for i,st in enumerate(p['stages']):
        eq('中心距'+str(i+1),{i:-1,i+1:1},st['m']*sum(st['z'])/2)
        k=3+2*i
        eq('轮面基准'+str(i+1),{k:1},st['y'])
        eq('齿宽中面对正'+str(i+1),{k:1,k+1:-1},0)
    eq('轴承关于箱体中面对称',{7:1,8:1},0)
    eq('支承跨度',{7:-1,8:1},2*p['bearing_y'])
    for n,co,rhs in extra:eq(n,co,rhs)
    A=np.array([r for n,r,b in rows]);B=np.array([b for n,r,b in rows])
    x,_,rank,_=np.linalg.lstsq(A,B,rcond=None)
    err=float(max(abs(A@x-B)))
    demand(rank==9 and err<1e-8,'约束冲突或自由度未消除')
    return dict(datums=np.round(x,9).tolist(),rank=int(rank),residual=err,equations=rows)
def mates(p,items,root=None):
    sol=solve(p);x=sol['datums'];rows=[]
    def record(n,label,want,got):
        err=abs(want-got)
        demand(err<=EPS,f'{n} {label} 偏移 {err} mm')
        rows.append([n,label,want,got,err,'通过'])
    def checkaxis(name,r):
        cs=[e.arcCenter().toTuple() for e in items[name].Edges() if e.geomType()=='CIRCLE' and abs(e.radius()-r)<EPS]
        demand(cs,'找不到圆柱配合边 '+name)
        for direction,v in [(0,x[i]),(2,0)]:
            record(name,'同轴 '+'XYZ'[direction],v,max((pt[direction] for pt in cs),key=lambda a:abs(a-v)))
    def station(name,y,w):
        a,b=bounds(items[name])[1]
        record(name,'定位面 Y−',y-w/2,a);record(name,'定位面 Y+',y+w/2,b)
    for i,code in enumerate(p['bearing_codes']):
        d,od,w=lookup('bearing',code)
        checkaxis('shaft'+str(i+1),d/2)
        for j,side in enumerate(['front','rear']):
            suffix=str(i+1)+'_'+side
            for name,r in [('outer',od/2),('inner',d/2)]:
                checkaxis(name+suffix,r)
                station(name+suffix,x[7+j],w)
            checkaxis('cap_'+suffix,od/2+12)
            for k in range(8):
                name='ball'+suffix+'_'+str(k)
                a,b,c=items[name].Center().toTuple()
                record(name,'节圆半径',(d+od)/4,math.hypot(a-x[i],c));record(name,'滚动体中面',x[7+j],b)
    for j,i in enumerate([0,1,1,2]):
        g='G'+str(j+1);key='key'+str(j+1)
        r=p['gear_seats'][j]/2
        checkaxis(g,r)
        station(g,x[j+3],p['stages'][j//2]['width'][j%2])
        station(key,x[j+3],p['keys'][j][2])
        record(key,'键槽 X',x[i],sum(bounds(items[key])[0])/2)
        record(key,'键槽 Z',r,sum(bounds(items[key])[2])/2)
    if root:
        csvfile(root/'mates.csv',[['实体','约束','目标 mm','实测 mm','偏差 mm','判定'],*rows])
        write(root/'constraints.json',sol)
    return len(rows)
def chains(p,items,cfg,root=None):
    t=cfg['symmetric_mm'];rows=[];terms=[]
    demand(set(t)==set(read(ASSETS/'engineering.json')['symmetric_mm']) and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in t.values()),'偏差表无效')
    def chain(name,components):
        nominal=radius=0
        for q,k,val in components:
            nominal+=q*val;radius+=abs(q)*t[k]
            terms.append([name,q,k,val,t[k]])
        low,high=nominal-radius,nominal+radius
        demand(low>0,name+' 最小余量不足 '+str(low))
        rows.append([name,*map(lambda x:round(x,6),(nominal,low,high)),'通过'])
    by=lambda n:bounds(items[n])[1]
    width=lambda n:round(by(n)[1]-by(n)[0],6)
    center=lambda n:round(sum(by(n))/2,6)
    w=lambda j:(-.5,'face_width',width('G'+str(j)))
    chain('中间轴两轮净距',[(1,'shaft_pitch',center('G3')-center('G2')),w(2),w(3)])
    for i in range(1,5):
        k=str(i)
        chain('G'+k+' 键总长余量',[(1,'face_width',width('G'+k)),(-1,'key_length',width('key'+k))])
    for j,g in enumerate(('G1','G3')):
        b='outer'+str(j+1)+('_front' if not j else '_rear')
        chain(g+' 与相邻轴承轴向距离',[(1,'bearing_center',abs(center(b))),(-1,'offset',abs(center(g))),w(1+j*2),(-.5,'bearing_width',width(b))])
    for j in (1,3):
        chain('G'+str(j)+' 与内壁轴向距离',[(1,'case_half',p['case'][3]),(-1,'offset',abs(center('G'+str(j)))),w(j)])
    if root:
        csvfile(root/'chains.csv',[['封闭环','名义 mm','下限 mm','上限 mm','判定'],*rows])
        csvfile(root/'chain-terms.csv',[['封闭环','系数','分量','名义 mm','对称偏差 ±mm'],*terms])
    return rows
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('code');a.add_argument('output',type=Path)
    args=a.parse_args()
    demand(not args.output.exists() and args.output.suffix.lower()=='.step','请指定新 STEP 文件')
    if args.code.startswith('A'):s=key_shape(args.code)
    else:s=cq.Compound.makeCompound([obj for name,obj in bearing_shapes(args.code)])
    s.exportStep(str(args.output))
    v=cq.importers.importStep(str(args.output)).val()
    demand(v.isValid() and len(v.Solids())==len(s.Solids()) and abs(v.Volume()-s.Volume())<.0001,'标准件回读失败')
    print('REVIEW',args.output)

def check_layout(doc,style):
    demand(style['sheet']==[1189,841] and style['frame']==[25,10,1179,831],'A0 图框配置不符')
    x,y,r,t=style['title_block']
    demand((r-x,t-y,r,y)==(180,56,1179,10),'标题栏尺寸或位置错误')
    m=doc.modelspace()
    lines=[(o.dxf.start,o.dxf.end) for o in m.query('LINE') if o.dxf.layer in ('TITLE','FRAME')]
    def span(vert,where,lo,hi):
        i=int(vert)
        runs=sorted(tuple(sorted((u[i],v[i]))) for u,v in lines if abs(u[1-i]-where)<EPS and abs(v[1-i]-where)<EPS)
        end=lo
        for a,b in runs:
            if a<=end+EPS:end=max(end,b)
        demand(end+EPS>=hi,f'表框或图框缺线 {where}')
    for a,b,c,d in [style['frame'],style['title_block'],[x,t,r,374]]:
        for k in (a,c):span(True,k,b,d)
        for k in (b,d):span(False,k,a,c)
    for j in range(1,28):span(False,t+11*j,x,r)
    words={(round(e.dxf.align_point.x,4),round(e.dxf.align_point.y,4)):e.dxf.text for e in m.query('TEXT')}
    for j in range(28):
        demand(words.get((1008,71.5+j*11))==(str(j) if j else '序号'),'明细表顺序错误')
    for label in ('设计','制图','校对','审核','工艺','批准','比例','图幅','签名','日期','单位','第一角法'):
        demand(any(v==label and x<u<r and y<w<t for (u,w),v in words.items()),'标题栏缺项 '+label)
    return dict(frame=style['frame'],title=[180,56],bom=27,template=style['version'],references=style['standards'],scope=style['scope'])
