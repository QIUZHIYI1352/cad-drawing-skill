"""Read back actual mechanical drawing entities, including anonymous dimension blocks."""
import ezdxf,math,json,csv,sys,os
from pathlib import Path
from itertools import combinations
from collections import Counter,defaultdict
from ezdxf import bbox,disassemble
from ezdxf.fonts import fonts
from fontTools.ttLib import TTFont
from section_checks import section_coverage, semantic_check
if __name__=='__main__':
    from train import configure
    params=json.loads((Path(sys.argv[1])/'parameters.json').read_text())
    configure([n for g in params['stages'] for n in g['z']])
from drawing import style,assets,P
from sheet import BOM
from ezdxf.math import intersect_polylines_2d,Vec2
from ezdxf.render.hatching import hatch_entity
import pymupdf
EPS=1e-4
spec={'a1':125,'a2':168,'mount-x':546,'length':576,'height':350,'axis-z':171,'case-x':520,
'reach':364,'in-d':25,'shaft-in':62,'in-key':43,'out-key':60,'slot-out':14,'bearing-span':162,
'stage-offset':59,'mount-y':164,'base-y':224,'body-y':188,'shaft-out':78,'out-d':50,
'gear4-width':48,'floor':18,'oil-level':77,'seal-od-radial':7.5,'cap-flange':10,
'gear1-width':38,'gear2-width':34,'gear3-width':52}
def require(ok,why):
    if not ok:raise ValueError(why)
def meta(e):
    if e.has_xdata('RD'):return tuple(t.value for t in e.get_xdata('RD'))
    return ('','')
def point(p):return tuple(round(float(x),6) for x in tuple(p)[:2])
def edge(a,b):return tuple(sorted((point(a),point(b))))
def cross(a,b,c,d):
    def side(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    return side(a,b,c)*side(a,b,d)<-1e-7 and side(c,d,a)*side(c,d,b)<-1e-7
def intersects(box,a,b):
    l,t,r,u=box
    if min(a[0],b[0])>r or max(a[0],b[0])<l or min(a[1],b[1])>u or max(a[1],b[1])<t:return False
    if any(l<=x<=r and t<=y<=u for x,y in (a,b)):return True
    p=[(l,t),(r,t),(r,u),(l,u),(l,t)]
    return any(cross(a,b,c,d) for c,d in zip(p,p[1:]))
def hatch_edges(h):
    return [edge(a,b) for a,b in hatch_entity(h,jiggle_origin=False) if (a-b).magnitude>1e-6]
def attributes(e):
    return (e.dxftype(),sorted((k,str(v)) for k,v in e.dxfattribs().items()
                               if k not in ('handle','owner','geometry')),
            e.text if e.dxftype()=='MTEXT' else '')
def dim_entities(e):
    return [attributes(part) for part in disassemble.recursive_decompose(e.virtual_entities())]
def check_dimension_visibility(e):
    parts=list(e.virtual_entities())
    require(parts and all(not p.dxf.invisible for p in parts),'尺寸块缺失或含不可见图元')
    return [p.text for p in parts if p.dxftype()=='MTEXT']

def structural(doc):
    a=doc.audit()
    require(not a.errors and not a.fixes and doc.units==4,'DXF audit')
    ms=doc.modelspace()
    for k,(c,l,w) in style['layers'].items():
        layer=doc.layers.get(k)
        require((layer.dxf.color,layer.dxf.linetype,layer.dxf.lineweight)==(c,l,w) and layer.is_on() and not layer.is_frozen() and layer.dxf.plot,k)
    rows=[];ids=[];dims=[];leaders={};bom={};balls=Counter();hatches=Counter();outlines=Counter();strokes=[]
    features=[];balloons=[];dots=[]
    for e in ms:
        t=e.dxftype();v,k=meta(e);layer=e.dxf.layer
        require(layer in style['layers'] and not e.dxf.invisible,'图层或可见性错误')
        require(t in ('TEXT','DIMENSION','HATCH','LINE','ARC','CIRCLE'),'未知图元 '+t)
        if t in ('TEXT','DIMENSION'):
            features.append([v,k,attributes(e),dim_entities(e) if t=='DIMENSION' else []])
        if t=='DIMENSION':
            require(k in spec,k)
            dims.append(k);measured=e.get_measurement()/(3 if v=='detail' else 1)
            displayed=check_dimension_visibility(e)
            fmt={'a1':'125±0.03','a2':'168±0.04','in-d':'Ø25k6','out-d':'Ø50k6'}
            require(displayed==[fmt.get(k,f'{spec[k]:g}')],f'{k} {displayed}')
            err=abs(measured-spec[k]); require(err<=EPS,'尺寸错误 '+k)
            rows.append([v,k,spec[k],measured,err,'通过'])
        if t=='TEXT':
            if k.startswith('id'):
                require(k[2:]==e.dxf.text,'序号内容')
                ids.append(int(k[2:]))
            if k.startswith('bom'):bom[k]=e.dxf.text
        if t=='CIRCLE':
            if k=='ball':balls[v]+=1
            if k.startswith('balloon'):balloons.append(int(k[7:]))
            if k.startswith('dot'):dots.append(int(k[3:]))
        if t=='LINE':
            a,b=edge(e.dxf.start,e.dxf.end)
            require(a!=b,'零长线')
            outlines[(layer,a,b)]+=1
            if layer=='LEADER' and k.isdigit():
                require(k not in leaders,k)
                leaders[k]=(a,b)
        if t=='HATCH':
            require(e.dxf.pattern_name=='ANSI31' and not e.dxf.solid_fill and len(e.paths)==1 and getattr(e.paths[0],'is_closed',False) and all(not b for _,_,b in e.paths[0].vertices),'剖面填充开口')
            ang,spacing=style['fill'][k]
            require(abs(e.dxf.pattern_angle+45-ang)<EPS and abs(e.dxf.pattern_scale*3.175-spacing)<EPS,'填充样式')
            pts=[point(x) for x in e.paths[0].vertices]
            segments=list(zip(pts,pts[1:]+pts[:1]))
            require(all(a!=b for a,b in segments) and not any(cross(a,b,c,d) for (a,b),(c,d) in combinations(segments,2)),f'自交填充 {k}')
            hatches[v+'.'+k]+=1
            clipped=hatch_edges(e)
            require(clipped,'空填充')
            section_coverage(pts,clipped,ang,spacing)
            strokes.extend(clipped)
        if t in ['LINE','ARC','CIRCLE','HATCH']:
            if t=='LINE':data=edge(e.dxf.start,e.dxf.end)
            elif t=='HATCH':data=(v,k,pts)
            else:data=(point(e.dxf.center),round(e.dxf.radius,6),e.dxf.get('start_angle',0) if t=='ARC' else 0,e.dxf.get('end_angle',0) if t=='ARC' else 0)
            features.append([t,layer,data])
    require(sorted(dims)==sorted(spec),'尺寸覆盖不全')
    for names in [ids,balloons,dots,[int(n) for n in leaders]]:
        require(sorted(names)==list(range(1,len(BOM)+1)),'引线、气泡、序号缺失或重复')
    for i,(n,code,m,q) in enumerate(BOM):
        require([bom[f'bom{len(BOM)-i}-{j}'] for j in range(5)]==list(map(str,[i+1,n,code,q,m])),'明细表不符')
    require(balls=={'plan':12,'side':4,'detail':1},'滚动体不完整')
    for i in range(1,5):require(hatches['plan.gear'+str(i)]==2,'轮体剖面缺失')
    for name,count in [('plan.outer',12),('plan.inner',12),('plan.seal',4),('side.gear4',4),('detail.seal',1)]:
        require(hatches[name]==count,name)
    require(max(outlines.values())==1,'重复直线')
    for c in ms.query('CIRCLE[layer=="LEADER"]'):
        if not meta(c)[1].startswith('balloon'):continue
        o=c.dxf.center
        for l in ms.query('LINE'):
            a,b=l.dxf.start,l.dxf.end
            u=(b-a).normalize()
            q=a+u*min(a.distance(b),max(0,(o-a).dot(u)))
            require(q.distance(o)>=c.dxf.radius-1e-6,'直线穿过序号圈 '+meta(c)[1])
    for a,b in combinations(leaders,2):
        require(not cross(*leaders[a],*leaders[b]),'引线交叉 '+a+'/'+b)
    semantic_check(ms,P,style,meta)
    return rows,features,strokes,hatches
def layout(doc,cache):
    font=cache/'NotoSansCJKsc-Regular.otf'
    if not font.exists():
        cache.mkdir(parents=True,exist_ok=True)
        source=os.getenv("RD_FONT","/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
        TTFont(source,fontNumber=2).save(font)
    cmap=TTFont(font).getBestCmap()
    fonts.font_manager.build([str(cache)])
    doc.styles.get('CN').dxf.font=font.name
    labels=[];edges=[];curves=[]
    for e in disassemble.recursive_decompose(doc.modelspace()):
        t=e.dxftype()
        if t=='POINT':continue
        b=bbox.extents([e])
        l,y=point(b.extmin);r,u=point(b.extmax)
        require(l>=24.999 and y>=9.999 and r<=1179.001 and u<=831.001,f'越界 {t} {l,y,r,u}')
        if t in ('TEXT','MTEXT'):
            txt=e.dxf.text if t=='TEXT' else e.text
            require(all(ord(a) in cmap for a in txt),txt)
            labels.append(((l,y,r,u),txt))
        elif t=='LINE':edges.append((point(e.dxf.start),point(e.dxf.end)))
        elif t=='CIRCLE':
            curves.append((point(e.dxf.center),e.dxf.radius))
        elif t=='ARC':
            pts=list(e.flattening(.03)); edges.extend((point(a),point(b)) for a,b in zip(pts,pts[1:]))
    issues=[]
    for i,(b,txt) in enumerate(labels):
        l,y,r,u=b
        for (a,f,c,d),t in labels[:i]:
            if max(a-r,f-u,l-c,y-d)<0:issues.append((txt,t))
        for a,c in edges:
            if intersects(b,a,c):issues.append((txt,a,c))
        for (x,z),rad in curves:
            near=math.hypot(max(l-x,x-r,0),max(y-z,z-u,0))
            far=math.hypot(max(abs(l-x),abs(r-x)),max(abs(y-z),abs(u-z)))
            if near<rad<far and not (abs(rad-5.25)<EPS and txt.isnumeric() and l<x<r and y<z<u):issues.append((txt,x,z,rad))
    require(not issues,str(issues[:30]))
    return len(labels)
def signature(features):
    import hashlib
    return hashlib.sha256(json.dumps(sorted(json.dumps(o) for o in features)).encode()).hexdigest()

def verify_fixed(d):
    rows,features,strokes,regions=structural(d)
    expected=json.loads((assets/'RD012-checked.json').read_text())['profiles'][P['revision']]
    require(expected['geometry']==signature(features),'与已审版几何及标注不符，检查漏线、错位或多余实体')
    require(expected['sections']==regions,'分视图剖面覆盖变化')
    require(expected['input']==P and expected['style']==style,'输入或样式更改，须针对新版独立验证')
    return rows,strokes,regions

def verify_compat(other,strokes,source):
    ms=other.modelspace()
    a=other.audit()
    require(not a.errors and not a.fixes and not ms.query('HATCH'),'兼容 DXF 错误')
    for layer in {e.dxf.layer for e in ms}:
        obj=other.layers.get(layer)
        require(obj.is_on() and not obj.is_frozen() and obj.dxf.plot,'兼容图图层不可见或禁止打印 '+layer)
    require(all(not e.dxf.invisible for e in ms),'兼容图存在隐藏实体')
    have=[edge(e.dxf.start,e.dxf.end) for e in ms.query('LINE[layer=="HATCH"]')]
    require(Counter(strokes)==Counter(have),'兼容图缺少或重复剖面线')
    def visible(doc):
        return Counter((e.dxftype(),e.dxf.layer,str(e.dxfattribs())) for e in doc.modelspace() if e.dxf.layer!='HATCH')
    require(visible(other)==visible(source),'主体图元不一致')
    def dims(doc):
        return [dim_entities(e) for e in doc.modelspace().query('DIMENSION')]
    require(dims(other)==dims(source),'兼容图尺寸块不一致')

def validate(out):
    d=ezdxf.readfile(out/'RD012-C.dxf')
    rows,strokes,regions=verify_fixed(d)
    verify_compat(ezdxf.readfile(out/'RD012-C-lines.dxf'),strokes,d)
    labels=layout(d,out.parent/'cache')
    with pymupdf.open(out/'RD012-C.pdf') as f:
        p=f[0]
        require(len(f)==1 and not p.get_fonts(),'PDF 字形未转曲')
        require(max(abs(a*25.4/72-b) for a,b in zip(p.rect[2:],style['sheet']))<.001,'PDF 图幅')
        drawings=p.get_drawings()
        widths={round(t['width']*25.4/72,2) for t in drawings if t['width']}
        require({.18,.25,.5,.7}<=widths,'线宽缺失')
        require(sum(t.get('width') is not None for t in drawings)>1200,'PDF 图层异常')
    return rows,dict(profile=P['revision'],verified_pins=len(P['locating_pins']),
            verified_gear_pairs=len(P['stages']),parity_verified=len(strokes),entities=len(d.modelspace()),dimensions=len(rows),labels=labels,regions=regions,
            hatched=sum(regions.values()),clipped=len(strokes),line_widths=sorted(widths),bom=len(BOM))

if __name__=='__main__':
    print(json.dumps(validate(Path(sys.argv[1]))[1],ensure_ascii=False,indent=2))
