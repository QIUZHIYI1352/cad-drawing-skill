"""Check the exported DXF against the upstream projection, before trusting export hashes."""
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf
from shapely import LineString, STRtree, union_all
from core import EPS, demand


def remove_retraced_curves(space):
    """HLR can return both a whole fillet and a sampled subsection of that fillet."""
    curves = list(space.query('LWPOLYLINE[layer=="OUTLINE"]'))
    geom = [LineString(e.get_points('xy')) for e in curves]
    tree = STRtree(geom)
    removed = set()
    for i in sorted(range(len(geom)), key=lambda i: -geom[i].length):
        if i in removed:
            continue
        for j in tree.query(geom[i]):
            if i == j or j in removed or geom[j].length > geom[i].length:
                continue
            if geom[i].intersection(geom[j]).length <= EPS:
                continue
            if geom[i].buffer(EPS / 2).covers(geom[j]):
                space.delete_entity(curves[j])
                removed.add(j)
    return len(removed)


def projected_edges(space, views, style, rd):
    paths = []
    circles = set()
    for e in space.query('*[layer=="OUTLINE"]'):
        t = e.dxftype()
        if t == 'LINE':
            paths.append(LineString([tuple(p)[:2] for p in (e.dxf.start,e.dxf.end)]))
        elif t == 'LWPOLYLINE':
            line = LineString(e.get_points('xy'))
            demand(line.is_simple, '自交或折返轮廓 '+e.dxf.handle)
            paths.append(line)
        elif t in ('CIRCLE','ARC'):
            key = circle_key(t[0],tuple(e.dxf.center)[:2],e.dxf.radius,
                             [] if t=='CIRCLE' else [e.dxf.start_angle,e.dxf.end_angle])
            demand(key not in circles,'重复圆或圆弧')
            circles.add(key)
    tree = STRtree(paths)
    for i,j in zip(*tree.query(tree.geometries,predicate='intersects')):
        if i < j:
            demand(paths[i].intersection(paths[j]).length <= EPS,'轮廓局部重叠')
    # Lines can be split and merged during drafting. Match their geometric union.
    scale = style['scale']
    count = 0
    for name in ('front','plan','side'):
        x,y = style['views'][name]
        def pt(v):
            return (x+v[0]*scale, y+v[1]*scale)
        for kind,*args in views[name]['edges']:
            if kind in ('C','A'):
                origin,r,*ends = args
                angles = [math.degrees(math.atan2(b-origin[1],a-origin[0])) for a,b in ends]
                demand(circle_key(kind,pt(origin),r*scale,angles) in circles, '投影圆或弧缺失 '+name)
            else:
                line = LineString([pt(p) for p in (args[0] if kind=='P' else args)])
                tol = min(1.,scale)*EPS
                if line.length <= tol:
                    continue
                indices = tree.query(line,predicate='dwithin',distance=tol)
                local = union_all([paths[i] for i in indices])
                demand(len(indices) and local.buffer(tol,quad_segs=3).covers(line),
                       f'{name} 投影边缺失 {line.bounds}')
            count += 1
    if 'generated' in views:
        dims=views['generated']['dims']
        by_key={}
        for entity in space.query('DIMENSION'):
            view,key=(tag.value for tag in entity.get_xdata('RD')[:2])
            if key.startswith('feature-'):
                demand(key not in by_key,'重复特征标注 '+key)
                by_key[key]=(view,entity)
        demand(len(by_key)==len(dims),'特征标注数量不符')
        for i,(view,axis,a,b,base,mark) in enumerate(dims):
            key=f'feature-{i}'
            demand(key in by_key and by_key[key][0]==view,'特征标注视图不符 '+key)
            entity=by_key[key][1]
            x,y=style['views'][view]
            expected=[(q,base) if axis=='h' else (base,q) for q in (a,b)]
            actual=sorted(((p.x-x)/scale,(p.y-y)/scale)
                          for p in (entity.dxf.defpoint2,entity.dxf.defpoint3))
            demand(all(math.dist(u,v)<=EPS for u,v in zip(actual,expected)),
                   '特征尺寸引出点偏移 '+key)
            demand(entity.dxf.text==mark+'<>','特征标注符号不符 '+key)
    if rd:
        e = next(e for e in space.query('DIMENSION') if e.get_xdata('RD')[1].value=='mount-y')
        x,y = style['views']['plan']
        xs = views['mount_centers']
        expected = sorted((x+scale*a,y+scale*b) for a,b in xs if a==min(v[0] for v in xs))
        actual = sorted(tuple(v)[:2] for v in (e.dxf.defpoint2,e.dxf.defpoint3))
        demand(len(expected)==2 and all(math.dist(a,b)<=EPS for a,b in zip(actual,expected)),
               '地脚孔距尺寸界线未对准左列孔心')
    return count


def circle_key(kind, center, r, angles):
    return (kind,*(round(a,6) for a in (*center,r)),*(round(a%360,6)%360 for a in angles))


def check_plot(root):
    """Replot the checked DXF independently. PDF metadata may differ, page contents must match."""
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        other=Path(tmp)
        for name in ('assembly.dxf','template.json'):
            shutil.copyfile(root/name,other/name)
        subprocess.run([sys.executable,str(Path(__file__).with_name('plot.py')),str(other)],check=True,timeout=180)
        with pymupdf.open(root/'assembly.pdf') as a,pymupdf.open(other/'assembly.pdf') as b:
            demand(len(a)==len(b)==1 and a[0].rect==b[0].rect and
                   a[0].read_contents()==b[0].read_contents(),'PDF 与 DXF 复绘内容不一致')
        demand((root/'sheet.png').read_bytes()==(other/'sheet.png').read_bytes(),'整图 PNG 与 DXF 复绘不一致')
