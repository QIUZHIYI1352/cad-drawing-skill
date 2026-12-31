from core import *
import hashlib,ezdxf,pymupdf
from shapely.geometry import Polygon,LineString,box
from shapely import prepare
from ezdxf import disassemble,bbox
from ezdxf.render.hatching import hatch_entity
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assembly'))
from audit import check_dimension_visibility,layout,meta,verify_compat,edge,cross,point
from linework import expand
def fingerprint(doc):
    rows=[]
    for e in doc.modelspace():
        t=e.dxftype();a=e.dxf
        if t=='LINE':data=edge(a.start,a.end)
        elif t=='LWPOLYLINE':data=[point(p) for p in e.get_points('xy')]
        elif t=='ARC':data=(point(a.center),round(a.radius,6),round(a.start_angle,6),round(a.end_angle,6))
        elif t=='CIRCLE':data=(point(a.center),round(a.radius,6))
        elif t=='DIMENSION':data=(a.text,point(a.defpoint),point(a.defpoint2),point(a.defpoint3))
        elif t=='TEXT':data=(a.text,point(a.align_point))
        elif t=='HATCH':data=([list(map(point,p.vertices)) for p in e.paths],int(a.hatch_style),float(a.pattern_angle),float(a.pattern_scale))
        else:raise ValueError(t)
        rows.append((t,a.layer,meta(e),data))
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()
def dimension_rows(doc,expected,s):
    rows=[];found=set()
    for e in doc.modelspace().query('DIMENSION'):
        view,k=meta(e)
        demand(k not in found and k in expected,'重复或未知尺寸 '+k);found.add(k)
        value=e.get_measurement()/s;delta=abs(value-expected[k])
        demand(delta<=EPS,'尺寸有误 '+k)
        display=check_dimension_visibility(e)
        prefix='Ø' if k in ('input-d','output-d') else ''
        demand(e.dxf.text==prefix+'<>' and abs(e.override().get('dimlfac',1)-1/s)<1e-6,
               '原生标注文字或比例不符 '+k)
        demand(len(display)==1 and display[0].startswith(prefix) and
               abs(float(display[0][len(prefix):])-value)<=.000501,'标注显示值有误 '+k)
        rows.append([view,k,expected[k],value,delta,display[0],'通过'])
    demand(found==set(expected),'漏标 '+str(set(expected)-found))
    return rows
def validate(d,views,style,expected,cache,sig,rd):
    a=d.audit();demand(not a.errors and not a.fixes and d.units==4,'DXF 审计失败')
    ms=d.modelspace()
    for layer,(c,l,w) in style['layers'].items():
        obj=d.layers.get(layer)
        demand((obj.dxf.color,obj.dxf.linetype,obj.dxf.lineweight)==(c,l,w) and obj.is_on() and not obj.is_frozen() and obj.dxf.plot,layer)
    scale=style['scale']
    rows=dimension_rows(d,expected,scale)
    edges=set();leaders={};bubbles=[];numbers=[];dots=[]
    for e in ms:
        v,k=meta(e);t=e.dxftype()
        demand(not e.dxf.invisible and e.dxf.layer in style['layers'],'隐藏实体')
        if t=='LINE':
            a,b=edge(e.dxf.start,e.dxf.end)
            demand(a!=b and (a,b) not in edges,'重复或零长 '+str((a,b)))
            edges.add((a,b))
            if k.isdigit():leaders[int(k)]=(a,b)
        if t=='CIRCLE' and k.startswith('balloon'):bubbles.append(int(k[7:]))
        if k.startswith('dot'):dots.append(int(k[3:]))
        if k.startswith('id'):numbers.append(int(e.dxf.text))
    if rd:
        for seq in [leaders,bubbles,numbers,dots]:demand(sorted(seq)==list(range(1,28)),'明细引出缺失')
        for i,j in itertools.combinations(leaders,2):
            demand(not cross(*leaders[i],*leaders[j]),'引线交叉 '+str((i,j)))
    demand(fingerprint(d)==sig,'与 STEP 投影输出记录不一致')
    from projection_checks import projected_edges
    projected_edges(ms,views,style,rd)
    labels=layout(d,cache)
    boxes=[box(*point(b.extmin),*point(b.extmax)) for b in (bbox.extents([e]) for e in disassemble.recursive_decompose(ms) if e.dxftype() in ('TEXT','MTEXT'))]
    for e in ms.query('LWPOLYLINE'):
        pts=list(e.get_points('xy'))
        demand(all(math.dist(a,b)>1e-9 for a,b in zip(pts,pts[1:])),'零长折线')
        ls=LineString(pts)
        demand(not any(b.intersects(ls) for b in boxes),'投影曲线压字')
    strokes=[];areas=[]
    expected_zones=[(k,n,area) for k in ('plan','side') for n,area,_ in views[k]['zones']]
    hatches=ms.query('HATCH')
    demand(len(hatches)==len(expected_zones)>0,'剖面遗漏')
    for h,(view,name,area) in zip(hatches,expected_zones):
        demand(meta(h)==(view,name) and all(p.is_closed for p in h.paths) and h.dxf.pattern_name=='ANSI31' and h.dxf.hatch_style==0,'剖面错配或开口')
        rings=[[v[:2] for v in p.vertices] for p in h.paths]
        poly=Polygon(rings[0],rings[1:])
        actual=poly.area/scale**2
        demand(poly.is_valid and abs(actual-area)<max(.01,.0001*area),'剖面面积错误 '+name)
        demand(not any(poly.intersects(b) for b in boxes),'剖面压字 '+name)
        safe=poly.buffer(.00001)
        prepare(safe)
        segs=[edge(a,b) for a,b in hatch_entity(h,jiggle_origin=False) if (a-b).magnitude>=1e-6]
        demand(segs and all(safe.covers(LineString(segment)) for segment in segs),'剖面越过材料或未填充 '+name)
        strokes.extend(segs)
        areas.append([view,name,area,actual,abs(actual-area),len(segs)])
    return rows,areas,strokes,labels

def audit(root,rd):
    views=read(root/'views.json');style=read(root/'template.json')
    expected=views['actual'] if rd else measurements({},views,False,style['scale'])
    sig=read(root/'profile.json')['fingerprint']
    original=root/'assembly.dxf'
    d=ezdxf.readfile(original)
    rows,areas,strokes,labels=validate(d,views,style,expected,root.parent/'cache',sig,rd)
    expand(root)
    other=ezdxf.readfile(root/'assembly-lines.dxf')
    verify_compat(other,strokes,ezdxf.readfile(original))
    from projection_checks import check_plot
    check_plot(root)
    with pymupdf.open(root/'assembly.pdf') as f:
        p=f[0]
        demand(len(f)==1 and not p.get_fonts() and max(abs(a*25.4/72-b) for a,b in zip(p.rect[2:],style['sheet']))<.001,'PDF 字体或图幅错误')
        widths=sorted({round(g['width']*25.4/72,2) for g in p.get_drawings() if g.get('width')})
        demand({.18,.25,.5,.7}<=set(widths),'PDF 线宽缺失')
        regions = (dict(front=(25.55,412.55,685,829),plan=(25.55,11,685,412.55),side=(702,407,1160,829))
                   if rd else dict(front=(25,411,693,831),plan=(25,10,693,411),side=(696,410,1178,830)))
        for name,(a,b,c,e) in regions.items():
            clip=pymupdf.Rect(a,841-e,c,841-b)*pymupdf.Matrix(72/25.4,72/25.4)
            with pymupdf.open() as padded:
                page=padded.new_page(width=clip.width+60,height=clip.height+60)
                page.show_pdf_page(pymupdf.Rect(30,30,clip.width+30,clip.height+30),f,0,clip=clip)
                page.get_pixmap(matrix=pymupdf.Matrix(1.1,1.1)).save(root/(name+'.png'))
    csvfile(root/'dimensions.csv',[['视图','名称','STEP mm','DXF mm','偏差 mm','显示值','判定'],*rows])
    csvfile(root/'sections.csv',[['视图','零件','切面 mm²','填充 mm²','差值 mm²','裁切线'],*areas])
    csvfile(root/'layers.csv',[['名称','ACI','线型','线宽 mm']]+[[k,c,l,w/100] for k,(c,l,w) in style['layers'].items()])
    return dict(native=len(d.modelspace()),dimensions=len(rows),max_error_mm=max(r[4] for r in rows),labels=labels,
                zones=len(areas),lines=len(strokes),widths=widths,compat=len(other.modelspace()))
if __name__=='__main__':print(audit(Path(sys.argv[1]),sys.argv[2]=='rd'))
