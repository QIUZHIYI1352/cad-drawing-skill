"""Read-only, independent checks of the reviewed atlas and analysis files."""
from core import *
from book import PARTS
import ezdxf
from ezdxf import bbox
from shapely import LineString,box
from shapely.strtree import STRtree
import numpy as np
def inspect_part(path):
    doc=ezdxf.readfile(path);m=doc.modelspace()
    demand(not doc.audit().has_errors,'DXF 错误')
    cuts=m.query('HATCH')
    demand(cuts and all(p.is_closed for h in cuts for p in h.paths),'开口填充')
    lines=[];words=[];ids=[]
    for e in m:
        if e.dxftype()=='LINE':
            a,b=[tuple(p)[:2] for p in (e.dxf.start,e.dxf.end)]
            demand(math.dist(a,b)>1.e-7,'零长线')
            lines.append(LineString([a,b]))
        if e.dxftype()=='DIMENSION':
            ids.append(e.get_xdata('RD')[-1].value)
            for v in e.virtual_entities():
                if v.dxftype()=='MTEXT':words.append(v)
        elif e.dxftype()=='TEXT':words.append(e)
    demand(len(ids)==len(set(ids)) and ids,'重复标注')
    textboxes=[];hits=[];tree=STRtree(lines)
    for w in words:
        b=bbox.extents([w])
        x,y=tuple(b.extmin)[:2]
        X,Y=tuple(b.extmax)[:2]
        demand(10<x<X<584 and 10<y<Y<410,'文字越界 '+w.dxf.text)
        region=box(x+.18,y+.18,X-.18,Y-.18)
        if len(tree.query(region,predicate='intersects')):hits.append(w.dxf.text)
        demand(not any(region.intersects(g) for g in textboxes),'文字重叠 '+w.dxf.text)
        textboxes.append(region)
    demand(not hits,'文字与直线冲突 '+repr(hits))
    return [path.stem,len(words),len(ids),len(lines),len(cuts)]
def verify(out):
    results=[]
    for n in PARTS:
        try:results.append(inspect_part(out/'parts'/(n+'.dxf')))
        except Exception as e:print(n,str(e),flush=True)
    demand(len(results)==len(PARTS),'图面检查不通过')
    demand(read(out/'fault.json')['blocked'] and not read(out/'inflated.json')['blocked'],'运动检查无效')
    for v in read(out/'loaded.json'):
        demand(v['margin_mm']>0,'啮合余量不足')
    for s in read(out/'fem/results.json'):
        demand(s['imbalance_N']<1e-4 and s['vol_err']<.04 and s['residual']<1e-7,'有限元异常')
    return results
if __name__=='__main__':
    rows=verify(Path(sys.argv[1]))
    print(json.dumps(rows,ensure_ascii=False))
