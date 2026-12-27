"""Centered through-hole parts. Dimensions in model mm, angles in degrees."""
import math
import re
from itertools import combinations
import numpy as np

EPS = 1e-4

def require(test, message):
    if not test:
        raise ValueError(message)

def parameters(raw, template):
    require(type(raw) is dict, '输入须为 JSON 对象')
    keys = {'flange': 'outer_d bore_d pcd count start_deg',
            'plate': 'width height nx ny pitch_x pitch_y'}
    require(raw.get('kind') in keys, '请指定 kind 为 flange 或 plate，其他零件需扩展建模与验收')
    required = set(('id kind hole_d thickness ' + keys[raw['kind']]).split())
    defaults = template['defaults']
    missing, extra = required - raw.keys(), raw.keys() - required - defaults.keys()
    require(not missing and not extra, f'缺失 {sorted(missing)}，未知字段 {sorted(extra)}')
    p = defaults | raw
    for k in required - {'kind','id'}:
        v = p[k]
        require(type(v) in (float,int) and math.isfinite(v) and
                (0 <= v < 360 if k=='start_deg' else 0 < v <= 1e4), f'{k} 数值越界')
        require(float(f'{v:.6f}') == v, k+' 模板标注最多六位小数')
    for k in required & {'count','nx','ny'}:
        require(type(p[k]) is int and 2 <= p[k] <= 64, k+' 必须为 2..64 整数')
    require(p.get('nx',1)*p.get('ny',1)<=100, '网格最多 100 孔')
    for k,n in [('id',16),('revision',4),('tolerance',24),('note',32)]:
        require(isinstance(p[k],str) and re.fullmatch(r'[A-Za-z0-9 .+/_(),=-]{1,'+str(n)+'}',p[k])
                and p[k].strip(), f'{k} 仅支持简短英文/数字及常用符号，最长 {n}')
    require(p['unit']=='mm' and p['angle_unit']=='deg','只支持 mm 和 deg')
    require(p['scale']=='auto' or type(p['scale']) is int and p['scale'] in template['scales'],
            'scale 须为 auto 或模板中的比例分母')
    f=p['formats']
    require(type(f) is list and f and all(isinstance(x,str) for x in f) and
            set(f)<={'DXF','STEP','STL','PNG','PDF'}, '格式不支持，DWG 需另配转换及回读验证')
    return p

def design(p):
    d = p['hole_d']
    if p['kind']=='plate':
        w,h = p['width'],p['height']
        holes = [((i-(p['nx']-1)/2)*p['pitch_x'],(j-(p['ny']-1)/2)*p['pitch_y'],d/2)
                 for j in range(p['ny']) for i in range(p['nx'])]
        edge = min(min(w/2-abs(x),h/2-abs(y))-r for x,y,r in holes)
    else:
        w=h=p['outer_d']
        a=[math.radians(p['start_deg']+360*i/p['count']) for i in range(p['count'])]
        holes=[(0.,0.,p['bore_d']/2)]+[(p['pcd']/2*math.cos(t),p['pcd']/2*math.sin(t),d/2) for t in a]
        edge=min(w/2-math.hypot(x,y)-r for x,y,r in holes)
    gap=min(math.dist(a[:2],b[:2])-a[2]-b[2] for a,b in combinations(holes,2))
    require(edge>EPS and gap>EPS,f'孔越界、相切或相交风险，最小边距 {edge:g}，最小孔间净距 {gap:g} mm')
    return w,h,holes,edge,gap

def solid(p, out, record):
    import cadquery as cq
    w,h,holes,_,_=design(p)
    t=p['thickness']
    flange=p['kind']=='flange'
    base=cq.Workplane('XY')
    part=(base.circle(w/2) if flange else base.rect(w,h)).extrude(t)
    for r in sorted(set(a[2] for a in holes)):
        pts=[(x,y) for x,y,z in holes if z==r]
        part=part.faces('>Z').workplane().pushPoints(pts).hole(2*r)
    path=str(out/'model.step')
    cq.exporters.export(part,path)
    shape=cq.importers.importStep(path).val()
    require(shape.isValid() and len(shape.Solids())==1,'STEP 实体无效')
    b=shape.BoundingBox()
    for k,v,actual in zip(['Xmin','Xmax','Ymin','Ymax','Zmin','Zmax'],
                         [-w/2,w/2,-h/2,h/2,0,t],[b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax]):
        record('STEP '+k,v,actual)
    volume=((math.pi*(w/2)**2 if flange else w*h)-sum(math.pi*r*r for x,y,r in holes))*t
    require(abs(shape.Volume()-volume)<max(EPS,volume*1e-8),'STEP 体积不符')
    # Extract the two planar profiles from the reimported B-rep.
    for sign,z in [('<Z',0),('>Z',t)]:
        face=cq.Workplane(obj=shape).faces(sign).val()
        circles=[]
        for e in face.Edges():
            if e.geomType()=='CIRCLE':
                c=e.arcCenter()
                require(abs(c.z-z)<EPS and e.IsClosed(),'STEP 端面圆不完整')
                circles.append((c.x,c.y,e.radius()))
        if flange:
            outer=max(circles,key=lambda a:a[2])
            circles.remove(outer)
            for k,v,a in zip('XYR',(0,0,w/2),outer):
                record('STEP '+sign+' OD '+k,v,a)
        checked=match(holes,circles)
        for i,(wanted,actual) in enumerate(zip(holes,checked)):
            for k,v,a in zip('XYR',wanted,actual):
                record(f'STEP {sign} H{i+1} {k}',v,a)
    evidence={'volume_mm3':shape.Volume(),'solids':1,'kernel':'CadQuery '+cq.__version__}
    if 'STL' in p['formats']:
        stl=out/'model.stl'
        require(shape.exportStl(str(stl),tolerance=0.005,angularTolerance=0.08,relative=False),'STL 写入失败')
        evidence.update(mesh(stl,w,h,t,volume,len(holes)))
    evidence['投影']='顶面圆边投 XY，通孔母线与外包络投 XZ'
    return (b.xlen,b.ylen,b.zlen,circles),evidence

def match(expected, actual):
    left=list(actual)
    require(len(left)==len(expected),'孔数不符')
    ordered=[]
    for a in expected:
        b=min(left,key=lambda item:math.dist(item[:2],a[:2]))
        ordered.append(b)
        left.remove(b)
    return ordered

def mesh(path,w,h,t,volume,n):
    data=path.read_bytes()
    count=int.from_bytes(data[80:84],'little')
    require(len(data)==84+50*count and count>0,'STL 文件长度错误')
    faces=np.frombuffer(data,dtype=[('n','<3f'),('v','<f4',(3,3)),('attr','<u2')],offset=84)['v'].astype(float)
    require(np.isfinite(faces).all(),'STL 非有限坐标')
    vertices,idx=np.unique(faces.reshape(-1,3),axis=0,return_inverse=True)
    idx=idx.reshape(-1,3)
    edges=np.vstack([idx[:,[0,1]],idx[:,[1,2]],idx[:,[2,0]]])
    uniq,freq=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    require((freq==2).all() and len(np.unique(edges,axis=0))==len(edges)
            and len(vertices)-len(uniq)+count==2-2*n,'STL 未闭合、朝向或拓扑错误')
    a,b,c=faces.transpose(1,0,2)
    require((np.linalg.norm(np.cross(b-a,c-a),axis=1)>0).all(),'STL 退化面')
    measured=(a*np.cross(b,c)).sum()/6
    require(abs(measured-volume)/volume<0.002 and
            np.max(abs(np.ptp(vertices,axis=0)-[w,h,t]))<0.021,'STL 体积或包围盒错误')
    return {'triangles':count,'mesh_volume_mm3':float(measured),'mesh_closed':True}
