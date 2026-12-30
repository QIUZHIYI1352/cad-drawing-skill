"""Read-only, independent checks of the reviewed atlas and analysis files."""
from core import *
from book import PARTS,category
import ezdxf
from ezdxf import bbox
from shapely import LineString,box
from shapely.strtree import STRtree

def dimension_table(out):
    table={n:{} for n in PARTS}
    with (out/'part-dims.csv').open(encoding='utf-8-sig',newline='') as fp:
        rows=csv.reader(fp)
        next(rows)
        for n,key,nominal,actual,scale,delta,status in rows:
            demand(n in table and key not in table[n],'未知零件或重复尺寸 '+n+' '+key)
            ref,measured,s,err=map(float,(nominal,actual,scale,delta))
            demand(status=='通过' and math.isfinite(s) and s>0 and abs(ref-measured)<EPS
                   and abs(measured-ref-err)<EPS,'尺寸表偏差 '+n+' '+key)
            table[n][key]=(ref,s)
    return table

def check_dimension(e,n,key,expected):
    demand(key in expected,'未知尺寸 '+key)
    ref,scale=expected[key]
    diameter=key in ('pitch','pcd','bore') or (key=='height' and category(n) in ('shaft','cap','spacer'))
    prefix='Ø' if diameter else ''
    demand(e.dxf.text==prefix+'<>' and abs(e.get_measurement()/scale-ref)<EPS and
           abs(e.override().get('dimlfac',1)-1/scale)<1e-6,'原生尺寸或比例不符 '+key)
    picture=list(e.virtual_entities())
    labels=[p for p in picture if p.dxftype()=='MTEXT']
    demand(all(not p.dxf.invisible for p in picture) and len(labels)==1,'尺寸图元缺失或不可见 '+key)
    label=labels[0].text
    demand(label.startswith(prefix) and abs(float(label[len(prefix):])-ref)<EPS,'尺寸显示值不符 '+key)
    return labels[0]

def inspect_part(path,expected):
    doc=ezdxf.readfile(path);m=doc.modelspace()
    audit=doc.audit()
    demand(not audit.errors and not audit.fixes and doc.units==4,'DXF 审计异常或单位错误')
    for layer in {e.dxf.layer for e in m}:
        obj=doc.layers.get(layer)
        demand(obj.is_on() and not obj.is_frozen() and obj.dxf.plot,'图层不可见或禁止打印 '+layer)
    demand(all(not e.dxf.invisible for e in m),'图元不可见')
    cuts=m.query('HATCH')
    demand(cuts and all(h.paths and all(p.is_closed for p in h.paths) for h in cuts),'开口或空填充')
    lines=[];words=[];ids=[]
    for e in m:
        if e.dxftype()=='LINE':
            a,b=[tuple(p)[:2] for p in (e.dxf.start,e.dxf.end)]
            demand(math.dist(a,b)>1.e-7,'零长线')
            lines.append(LineString([a,b]))
        if e.dxftype()=='DIMENSION':
            ids.append(e.get_xdata('RD')[-1].value)
            words.append(check_dimension(e,path.stem,ids[-1],expected))
        elif e.dxftype()=='TEXT':words.append(e)
    demand(ids and len(ids)==len(set(ids)) and set(ids)==set(expected),'漏标或重复标注')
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
def verify_sheets(out):
    table=dimension_table(out)
    results=[]
    for n in PARTS:
        try:results.append(inspect_part(out/'parts'/(n+'.dxf'),table[n]))
        except Exception as e:print(n,str(e),flush=True)
    demand(len(results)==len(PARTS),'图面检查不通过')
    return results

def verify_analysis(out):
    demand(read(out/'fault.json')['blocked'] and not read(out/'inflated.json')['blocked'],'运动检查无效')
    stages=read(out/'loaded.json')
    demand(Counter(v['stage'] for v in stages)==Counter([1,2]),'两级啮合记录缺失或重复')
    for v in stages:
        demand(math.isfinite(v['margin_mm']) and v['margin_mm']>0,'啮合余量不足')
    mesh=read(out/'review.json')['mesh']
    demand(set(mesh)=={'body','shaft1','G1'} and all(len(h)==2 and 0<h[1]<h[0] for h in mesh.values()),
           '需三个零件各两档网格')
    expected=Counter((name,h) for name,sizes in mesh.items() for h in sizes)
    results=read(out/'fem/results.json')
    demand(Counter((s['name'],s['h']) for s in results)==expected,'有限元网格结果缺失或重复')
    for s in results:
        demand(0<=s['imbalance_N']<1e-4 and 0<=s['vol_err']<.04 and 0<=s['residual']<1e-7,'有限元异常')

def verify(out):
    verify_analysis(out)
    return verify_sheets(out)
if __name__=='__main__':
    rows=verify(Path(sys.argv[1]))
    print(json.dumps(rows,ensure_ascii=False))
