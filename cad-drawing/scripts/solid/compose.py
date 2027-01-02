"""Small data-only feature language for the CAD assistant. Coordinates in mm."""
import ast
import operator
import re
from geometry_limits import EPS, demand
import math

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
AXES = [(1,0,0),(0,1,0),(0,0,1)]


def number(x):
    demand(type(x) in (float,int) and abs(x) <= 1e7 and math.isfinite(x), '数值超限或非有限值')
    return x


def value(expr, params, used=None):
    if type(expr) in (int,float):
        return number(expr)
    demand(isinstance(expr,str) and 0 < len(expr) <= 128, '表达式无效')
    def walk(node):
        if isinstance(node,ast.Name):
            demand(node.id in params,'未定义参数 '+node.id)
            if used is not None:
                used.add(node.id)
            return number(params[node.id])
        if isinstance(node,ast.Constant):
            return number(node.value)
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
            return (-1 if isinstance(node.op,ast.USub) else 1)*walk(node.operand)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return number(OPS[type(node.op)](walk(node.left),walk(node.right)))
        raise ValueError('仅允许参数、数值、括号和四则运算')
    return walk(ast.parse(expr,mode='eval').body)


def schema(obj,required,optional=()):
    demand(type(obj) is dict,'应为对象')
    missing=set(required)-obj.keys()
    extra=obj.keys()-set(required)-set(optional)
    demand(not missing and not extra, f'缺少 {sorted(missing)}，不支持 {sorted(extra)}')


def expand(spec):
    schema(spec,['name','title','unit','params','parts'],['rules','cuts','dimensions','defaults','labels'])
    demand(re.fullmatch(r'[a-z][a-z0-9-]{1,43}',spec['name']) and
           re.fullmatch(r'[\u4e00-\u9fff A-Za-z0-9-]{1,18}',spec['title']),'名称或标题无效')
    demand(spec['unit']=='mm','须使用 mm')
    p=spec['params']
    demand(isinstance(p,dict) and 1<=len(p)<=18,'需 1 至 18 个参数')
    for k,x in p.items():
        demand(re.fullmatch(r'[A-Za-z][a-zA-Z0-9_]{0,15}',k),'参数名无效')
        number(x)
    if 'labels' in spec:
        demand(spec['labels'].keys()==p.keys() and all(re.fullmatch('[一-龥 A-Za-z0-9]{1,12}',n)
               for n in spec['labels'].values()),'标签与参数不一致')
    used=set()
    calc=lambda s:value(s,p,used)
    def vec(items,n):
        demand(isinstance(items,list) and len(items)==n,'向量长度错误')
        return [calc(x) for x in items]
    demand(len(spec.get('rules',[]))<=100,'最多 100 条规则')
    for a,cmp,b in spec.get('rules',[]):
        op={'<':operator.lt,'<=':operator.le,'>':operator.gt,'>=':operator.ge,'==':operator.eq}
        demand(cmp in op and op[cmp](value(a,p),value(b,p)),f'几何约束不满足 {a} {cmp} {b}')
    demand(isinstance(spec['parts'],list) and 1<=len(spec['parts'])<=20,'实体数量限 1 至 20')
    parts={}
    total=0
    circles=[]
    grids=[]
    for part in spec['parts']:
        schema(part,['id','features'],['offset'])
        key=part['id']
        demand(re.fullmatch('[A-Za-z][A-Za-z_0-9-]{0,19}',key) and key not in parts,'零件 ID 重复或无效')
        offset=vec(part.get('offset',[0,0,0]),3)
        steps=parts[key]=[]
        for f in part['features']:
            schema(f,['op','shape','at','size'],['axis','grid','polar'])
            op,kind=f['op'],f['shape']
            demand(op in ['add','cut'] and (steps or op=='add'),'首个特征须为加料')
            demand(kind in ('box','cylinder','slot','profile'),'不支持的形状 '+kind)
            axis=f.get('axis','Z')
            demand(axis in ['X','Y','Z'] and (axis=='Z' or kind=='cylinder'),'轴向不支持')
            i='XYZ'.index(axis)
            pos=[a+b for a,b in zip(vec(f['at'],3),offset)]
            if kind=='profile':
                pts,h=f['size']
                demand(3<=len(pts)<=128 and EPS<calc(h)<=1e5,'轮廓点或厚度错误')
                size=[[vec(pt,2) for pt in pts],calc(h)]
                validate_profile(size[0])
            else:
                size=vec(f['size'],2 if kind=='cylinder' else 3)
                demand(min(size)>EPS and max(size)<=1e5,'特征尺寸须为正且不超过 100000 mm')
                if kind=='slot':
                    demand(size[0]>size[1],'槽长须大于宽度')
            demand(not ('grid' in f and 'polar' in f),'不可同时指定两种阵列')
            shifts=[(0,0)]
            if 'grid' in f:
                nx,ny,px,py=vec(f['grid'],4)
                demand(all(int(n)==n and 1<=n<=100 for n in [nx,ny]) and nx*ny<=100 and
                       (nx==1 or px>EPS) and (ny==1 or py>EPS),'阵列数量或中心距无效')
                shifts=[((a-(nx-1)/2)*px,(b-(ny-1)/2)*py) for a in range(int(nx)) for b in range(int(ny))]
                if kind in ('cylinder','slot') and op=='cut':
                    axes=[k for k in range(3) if k!=i]
                    widths=[size[0],size[1] if kind=='slot' else size[0]]
                    for j,(n,pitch) in enumerate(((nx,px),(ny,py))):
                        if n==1:continue
                        demand(pitch-widths[j]>EPS,'孔阵或槽阵相切、相交或间隙不足')
                        a,other=axes[j],axes[1-j]
                        centers={pos[other]+shift[1-j] for shift in shifts}
                        grids.append((a,pos[a],(n-1)*pitch,other,centers,(pos[i],pos[i]+size[-1])))
            if 'polar' in f:
                n,pcd,start=vec(f['polar'],3)
                demand(int(n)==n and 2<=n<=100 and pcd>EPS,'分布圆参数无效')
                if kind=='cylinder' and op=='cut':
                    demand(pcd*math.sin(math.pi/n)-size[0]>EPS,'分布圆相邻孔相切、相交或间隙不足')
                angles=[math.radians(start+360*j/n) for j in range(int(n))]
                shifts=[(pcd/2*math.cos(a),pcd/2*math.sin(a)) for a in angles]
                if axis=='Z' and kind=='cylinder' and op=='cut':
                    circles.append([pos[0],pos[1],pcd/2,size[0],shifts])
            for du,dv in shifts:
                q=pos.copy()
                u,v=[k for k in range(3) if k!=i]
                q[u]+=du
                q[v]+=dv
                total+=1
                demand(total<=180,'单任务最多 180 个特征实例')
                steps.append(dict(op=op,kind=kind,at=q,size=size,axis=i))
        demand(steps,'空零件')
    demand(not p.keys()-used,'未参与几何计算 '+str(sorted(p.keys()-used)))
    cuts=spec.get('cuts',{})
    schema(cuts,[],['x','z'])
    dims=[]
    for view,axis,a,b,baseline,mark in spec.get('dimensions',[]):
        demand(view in ('front','plan','side') and axis in ('h','v') and mark in ('','Ø'),'附加尺寸格式错误')
        a,b,baseline=vec([a,b,baseline],3)
        demand(b-a>EPS,'附加尺寸端点次序错误')
        demand(not any(d[:4]==[view,axis,a,b] for d in dims),'重复尺寸')
        dims.append([view,axis,a,b,baseline,mark])
    demand(len(dims)<=16,'附加尺寸过多')
    require_feature_dims(parts,dims,grids,circles)
    defaults=spec.get('defaults',[])
    demand(type(defaults)==list and all(isinstance(x,str) and len(x)<128 and not re.match(r'\s*[=+@-]',x) and x.isprintable() for x in defaults) and len(defaults)<=30,'默认值说明无效')
    return dict(parts=parts,dimensions=dims,circles=circles,cuts={k:calc(v) for k,v in cuts.items()})


def require_feature_dims(parts,dims,grids,circles):
    """Check hole/slot coverage independently of the list of requested dimensions."""
    planes={'front':(0,2),'plan':(0,1),'side':(1,2)}
    def span(axis,mid,length,other,centers,depth):
        for view,orientation,a,b,base,label in dims:
            if planes[view][orientation=='v']!=axis or label:
                continue
            center=-(a+b)/2 if view=='side' and axis==1 else (a+b)/2
            if abs(b-a-length)<=EPS and abs(mid-center)<=EPS:
                transverse=planes[view][orientation=='h']
                baseline=-base if view=='side' and transverse==1 else base
                if transverse==other:
                    if any(abs(baseline-c)<=EPS for c in centers):return True
                elif depth[0]-EPS<=baseline<=depth[1]+EPS:
                    return True
        return False
    for grid in grids:
        demand(span(*grid),'漏标孔阵或槽阵中心跨度，或引出位置未对准阵列')
    for key,steps in parts.items():
        for f in steps:
            if f['op']!='cut':continue
            if f['kind']=='cylinder':
                d=f['size'][0]
                polar=any(abs(d-c[3])<=EPS and abs(math.dist(f['at'][:2],c[:2])-c[2])<=EPS
                          for c in circles) and f['axis']==2
                demand(polar or any(mark=='Ø' and abs(b-a-d)<=EPS for _,_,a,b,_,mark in dims),
                       key+' 漏标孔径')
            if f['kind']=='slot':
                for axis,length in enumerate(f['size'][:2]):
                    demand(any(planes[v][orient=='v']==axis and not mark and abs(b-a-length)<=EPS
                               for v,orient,a,b,_,mark in dims),key+' 漏标长圆槽尺寸')


def validate_profile(points):
    from shapely.geometry import Polygon
    poly=Polygon(points)
    demand(poly.is_valid and poly.area>EPS and len(set(map(tuple,points)))==len(points),
           '轮廓自交、重复点或零面积')


def primitive(f):
    from core import cq
    at=f['at']
    size=f['size']
    if f['kind']=='box':
        return cq.Solid.makeBox(*size,at)
    if f['kind']=='cylinder':
        return cq.Solid.makeCylinder(size[0]/2,size[1],at,AXES[f['axis']])
    plane=cq.Workplane('XY',origin=at)
    if f['kind']=='slot':
        return plane.slot2D(*size[:2]).extrude(size[2]).val()
    return plane.polyline(list(map(tuple,size[0]))).close().extrude(size[1]).val()


def construct(spec,root):
    from core import cq, write, csvfile
    recipe=expand(spec)
    assembly=cq.Assembly(name='Design')
    refs={}
    ops=[['零件','序号','操作','形状','起点 XYZ','尺寸','轴','体积变化 mm³']]
    for key,steps in recipe['parts'].items():
        result=None
        for j,f in enumerate(steps,1):
            shape=primitive(f)
            before=result.Volume() if result is not None else 0
            if result is None:
                result=shape
            else:
                result=(result.cut(shape) if f['op']=='cut' else result.fuse(shape)).clean()
            demand(len(result.Solids())==1 and result.isValid(),f'{key} 第 {j} 步出现断体或无效实体')
            delta=result.Volume()-before
            demand((delta if f['op']=='add' else -delta)>1e-6,f'{key} 第 {j} 步未改变几何')
            ops.append([key,j,f['op'],f['kind'],f['at'],f['size'],'XYZ'[f['axis']],delta])
        refs[key]=result
        assembly.add(result,name=key)
    assembly.export(str(root/'model.step'))
    write(root/'recipe.json',spec)
    write(root/'features-expanded.json',recipe)
    csvfile(root/'operations.csv',ops)
    return refs,recipe


def compare(items,refs,root,recipe):
    from core import bounds, csvfile
    from recognize import features
    rows=[['零件','特征','模型值','STEP 实测','绝对偏差','判定']]
    def check(key,what,expected,actual,limit=EPS):
        diff=abs(expected-actual)
        demand(diff<=limit,f'{key} {what} 回读偏差 {diff}')
        rows.append([key,what,expected,actual,diff,'通过'])
    demand(set(n[4:] for n in items)==refs.keys() and len(items)==len(refs),'STEP 件号或数量改变')
    anchors=[[],[],[]]
    diameters=[[],[],[]]
    for tag,s in items.items():
        key=tag[4:]
        ref=refs[key]
        for axis,ab,cd in zip('XYZ',bounds(ref),bounds(s)):
            for end,a,b in zip(['min','max'],ab,cd):
                check(key,axis+end,a,b)
        check(key,'体积 mm³',ref.Volume(),s.Volume(),max(EPS,ref.Volume()*1e-7))
        actual=features(s)['cylinders']
        # Recover reference planes independently of the recipe, including hole centres.
        for axis,ends in enumerate(bounds(s)):
            anchors[axis].append(sum(ends)/2)
        for face in s.Faces():
            for axis,ends in enumerate(bounds(face)):
                anchors[axis].extend(ends)
        for c in actual:
            for axis in range(3):
                if abs(c['d'][axis])<EPS:
                    anchors[axis].append(c['p'][axis])
                    if c['arc']>=359.9999:
                        diameters[axis].append(c)
        for num,f in enumerate(recipe['parts'][key],1):
            if f['kind']=='slot':
                length,width,height=f['size']
                x,y,z=f['at']
                for sign in (-1,1):
                    cx=x+sign*(length-width)/2
                    ends=[c for c in actual if c['inner']==(f['op']=='cut') and
                          abs(c['d'][2]-1)<EPS and abs(c['arc']-180)<EPS and
                          abs(c['p'][0]-cx)<=EPS and abs(c['p'][1]-y)<=EPS and
                          min(z+height,c['hi'])-max(z,c['lo'])>EPS and abs(c['D']-width)<=EPS]
                    demand(ends,f'{key} 第 {num} 个槽端圆弧缺失或破边')
                    for label,v,m in [('宽',width,ends[0]['D']),('X',cx,ends[0]['p'][0]),('Y',y,ends[0]['p'][1])]:
                        check(key,f'{num} 槽端 {sign} {label}',v,m)
            if f['kind']!='cylinder':
                continue
            axis=f['axis']
            candidates=[c for c in actual if c['inner']==(f['op']=='cut') and
                        abs(c['d'][axis]-1)<EPS and abs(c['D']-f['size'][0])<=EPS and
                        min(c['hi'],f['at'][axis]+f['size'][1])-max(c['lo'],f['at'][axis])>EPS and
                        all(abs(c['p'][i]-f['at'][i])<=EPS for i in range(3) if i!=axis)]
            demand(candidates,f'{key} 第 {num} 个圆柱缺失或残余角小于 180°，需复核孔边')
            c=max(candidates,key=lambda x:x['arc'])
            if f['op']=='cut':
                demand(c['arc']>=359.9999,'圆孔破边或交叠')
            check(key,f'{num} 直径',f['size'][0],c['D'])
            for i in range(3):
                if i!=axis:
                    check(key,f"{num} 轴心 {'XYZ'[i]}",f['at'][i],c['p'][i])
    for i,dim in enumerate(recipe['dimensions']):
        view,orient,a,b,baseline,mark=dim
        axis={'front':(0,2),'plan':(0,1),'side':(1,2)}[view][orient=='v']
        direction=-1 if view=='side' and axis==1 else 1
        if mark=='Ø':
            other={'front':(2,0),'plan':(1,0),'side':(2,1)}[view][orient=='v']
            base=-baseline if view=='side' and other==1 else baseline
            def matches(c):
                if abs(direction*c['p'][axis]-(a+b)/2)>EPS or abs(c['D']-(b-a))>EPS:
                    return False
                if abs(c['d'][other]-1)<EPS:
                    return c['lo']-EPS<=base<=c['hi']+EPS
                return abs(c['p'][other]-base)<=EPS
            demand(any(matches(c) for c in diameters[axis]),f'尺寸 {i} 直径或引出基准与 STEP 不符')
        u,v=[min((direction*q for q in anchors[axis]),key=lambda q:abs(q-end)) for end in (a,b)]
        for label,wanted,measured in [('起点',a,u),('终点',b,v),('跨度',b-a,v-u)]:
            check(view,f'feature-{i} {label}',wanted,measured)
        dim[2:4]=[u,v]
    # Add native diameter dimensions from matched polar bore centres.
    for x,y,r,d,shifts in recipe['circles']:
        dx,dy=max(shifts,key=lambda p:(p[1],p[0]))
        recipe['dimensions'].extend([['plan','h',x+dx-d/2,x+dx+d/2,y+dy,'Ø'],
                                     ['plan','v',y-r,y+r,x,'Ø']])
    csvfile(root/'geometry-checks.csv',rows)
    return len(rows)-1


def round_envelope(recipe,ext):
    # Suppress the duplicate perpendicular width only for a complete turned envelope.
    for steps in recipe['parts'].values():
        for f in steps:
            if f['op']!='add' or f['kind']!='cylinder':
                continue
            other=[i for i in range(3) if i!=f['axis']]
            r=f['size'][0]/2
            if all(abs(f['at'][i]+sign*r-end)<EPS for i in other
                   for sign,end in zip((-1,1),ext[i])):
                return {'diameter':'xyz'[other[0]],'omit':'xyz'[other[1]]}
    return {}
