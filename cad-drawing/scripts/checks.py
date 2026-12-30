"""Reopen the serialized files. No pass result is inferred from export success."""
import math, json, os, shutil, subprocess, sys
from itertools import combinations
from pathlib import Path
import ezdxf
from ezdxf import bbox, disassemble
from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf, config
import pymupdf as pdf
from PIL import Image
from parts import design, match, require, EPS
from drawing import labels,num

def rect(e,coords,record,name):
    pts=list(e.get_points('xy'))
    require(e.closed and len(pts)==4 and not e.has_arc, name+' 开口或边数错误')
    x,y,a,b=coords
    for i,(u,v) in enumerate(zip([(x,y),(a,y),(a,b),(x,b)],pts)):
        record(f'{name} P{i+1} 坐标误差',0,math.dist(u,v))
    require(a-x>EPS and b-y>EPS,name+' 退化')

def check_centers(ms,w,h,holes,s):
    expected=[((-w/2-4*s,0),(w/2+4*s,0)),((0,-h/2-4*s),(0,h/2+4*s))]
    for x,y,r in holes:
        extension=r+min(s,r/3)
        if abs(y)>EPS:
            expected.append(((x-extension,y),(x+extension,y)))
        if abs(x)>EPS:
            expected.append(((x,y-extension),(x,y+extension)))
    # Match each segment once, allowing reversed endpoints and reordered entities.
    remaining=[(e.dxf.start,e.dxf.end) for e in ms.query('LINE[layer=="CENTER"]')]
    require(len(remaining)==len(expected),'中心线数量错误')
    for a,b in expected:
        for i,(u,v) in enumerate(remaining):
            if (u.distance(a)<=EPS and v.distance(b)<=EPS or
                    v.distance(a)<=EPS and u.distance(b)<=EPS):
                remaining.pop(i)
                break
        else:
            raise ValueError(f'中心线位置或长度不符 {a} -> {b}')

def validate(out,p,t,s,record):
    doc=ezdxf.readfile(out/'drawing.dxf')
    audit=doc.audit()
    require(not audit.errors and not audit.fixes and doc.units==4,'DXF 审计异常或单位错误')
    ms=doc.modelspace()
    ox,oy=t['origin']
    pw,ph=t['sheet']
    m=t['margin']
    fy=(t['front_y']-oy)*s
    frame=[(m-ox)*s,(m-oy)*s,(pw-m-ox)*s,(ph-m-oy)*s]
    w,h,holes,edge,web=design(p)
    flange=p['kind']=='flange'
    thick=p['thickness']
    for k,(c,l,lw) in t['layers'].items():
        layer=doc.layers.get(k)
        require((layer.dxf.color,layer.dxf.linetype,layer.dxf.lineweight)==(c,l,lw)
                and layer.is_on() and not layer.is_frozen() and layer.dxf.plot,k+' 样式不符')
    require(doc.styles.get(t['style']).dxf.font==t['font'],'字体不符')
    counts={'FRAME':1,'TITLE':5+sum(row[4]=='TITLE' for row in labels(p,s,t)),
            'DIM':(2 if flange else 3)+4,'HATCH':0,
            'CENTER':2+int(flange)+sum(int(abs(x)>EPS)+int(abs(y)>EPS) for x,y,r in holes),
            'OUTLINE':len(holes)+2}
    for layer,count in counts.items():
        require(sum(e.dxf.layer==layer for e in ms)==count,layer+' 图元数量错误')
    for e in ms:
        require(not e.dxf.invisible,'图元不可见 '+e.dxf.layer)
        require(e.dxf.layer in t['layers'] and e.dxf.color==256 and e.dxf.lineweight==-1 and
                e.dxf.linetype.upper()=='BYLAYER','实体样式覆盖')
    frames=list(ms.query('LWPOLYLINE[layer=="FRAME"]'))
    require(len(frames)==1,'图框错误')
    rect(frames[0],frame,record,'图框')
    profiles=list(ms.query('LWPOLYLINE[layer=="OUTLINE"]'))
    require(len(profiles)==(1 if flange else 2),'视图缺失或重复')
    rect(profiles[-1],(-w/2,fy-thick/2,w/2,fy+thick/2),record,'前视')
    pts=list(profiles[-1].get_points('xy'))
    record('thickness',thick,pts[2][1]-pts[1][1])
    circles=[(e.dxf.center.x,e.dxf.center.y,e.dxf.radius) for e in ms.query('CIRCLE[layer=="OUTLINE"]')]
    if flange:
        outer=max(circles,key=lambda a:a[2])
        circles.remove(outer)
        record('outer_d',w,2*outer[2])
        record('外圆同心偏移',0,math.hypot(*outer[:2]))
        pc,=ms.query('CIRCLE[layer=="CENTER"]')
        record('pcd',p['pcd'],pc.dxf.radius*2)
        record('节圆同心偏移',0,pc.dxf.center.magnitude)
    else:
        rect(profiles[0],(-w/2,-h/2,w/2,h/2),record,'俯视')
        pts=list(profiles[0].get_points('xy'))
        record('width',w,pts[1][0]-pts[0][0])
        record('height',h,pts[2][1]-pts[1][1])
    ordered=match(holes,circles)
    record('通孔数（含中心孔）',len(holes),len(ordered),'个')
    for i,((x,y,r),(u,v,z)) in enumerate(zip(holes,ordered)):
        key=f'H{i+1} '
        record(key+'X',x,u)
        record(key+'Y',y,v)
        record(key+('bore_d' if flange and not i else 'hole_d'),2*r,2*z)
        if flange and i:
            target=(p['start_deg']+360*(i-1)/p['count'])%360
            angle=math.degrees(math.atan2(v,u))
            record(key+'极角',target,target+(angle-target+180)%360-180,'deg')
            record(key+'节径',p['pcd'],2*math.hypot(u,v))
            record(key+'邻孔中心距',p['pcd']*math.sin(math.pi/p['count']),
                   math.dist((u,v),ordered[i%p['count']+1][:2]))
        if not flange:
            if i%p['nx']:
                record(key+'pitch_x',p['pitch_x'],u-ordered[i-1][0])
            if i>=p['nx']:
                record(key+'pitch_y',p['pitch_y'],v-ordered[i-p['nx']][1])
    for a,b in combinations(ordered,2):
        require(math.dist(a[:2],b[:2])>a[2]+b[2],'圆相交')
    for x,y,r in ordered:
        require(r>0 and (math.hypot(x,y)+r<w/2 if flange else
                abs(x)+r<w/2 and abs(y)+r<h/2),'轮廓越界')
    check_centers(ms,w,h,holes,s)
    projected={round(x+j*r,9) for x,y,r in holes for j in (-1,1)}
    lines=list(ms.query('LINE[layer=="HIDDEN"]'))
    require(len(lines)==sum(e.dxf.layer=='HIDDEN' for e in ms),'隐藏线层存在非直线图元')
    require(len(lines)==len(projected) and all(
        min(max(abs(e.dxf.start.x-x),abs(e.dxf.end.x-x),abs(e.dxf.start.y-fy+thick/2),
                abs(e.dxf.end.y-fy-thick/2)) for e in lines)<EPS for x in projected),'隐藏线投影不符')
    texts=list(ms.query('TEXT'))
    expected=labels(p,s,t)
    require(len(texts)==len(expected),'文字漏标或重复')
    for e,(x,y,v,k,layer) in zip(texts,expected):
        require(e.dxf.text==v and e.dxf.style==t['style'] and e.dxf.layer==layer and
                abs(e.dxf.height-t['text'][k]*s)<EPS,'文字内容或样式错误')
    dims=list(ms.query('DIMENSION'))
    needed=[w,thick] if flange else [w,h,thick]
    require(len(dims)==len(needed),'尺寸漏标或重复')
    for i,(e,v) in enumerate(zip(dims,needed)):
        record('DIM '+str(i+1),v,e.get_measurement())
        prefix='Ø' if flange and i==0 else ''
        require(e.dxf.text==prefix+'<>' and abs(e.override().get('dimlfac',1)-1)<1e-9,
                '原生尺寸文字或比例被覆盖')
        picture=list(e.virtual_entities())
        require(all(not a.dxf.invisible for a in picture),'尺寸块含不可见图元')
        displayed=[a.text for a in picture if a.dxftype()=='MTEXT']
        require(displayed==[prefix+num(v)] and
                e.dxf.dimstyle==t['style'],f'标注值不符 {displayed}')
    stats=layout_check(ms,frame,t,s)
    stats.update({'解析器':'ezdxf '+ezdxf.__version__,'错误':0,'修复':0,'闭合率':'100%',
        '闭合轮廓':len(profiles)+len(ordered)+int(flange),'孔边净距_mm':edge,'孔间净距_mm':web,
        '独立图层':list(t['layers']),'隐藏线':len(lines),'尺寸实体':len(dims),
        '孔系标注':'4 行参数表，无引线','约束':'同心与阵列按坐标回读，无相切设计'})
    return doc,stats

def layout_check(ms,frame,t,s):
    left,bottom,right,top=frame
    limit=(t['panel']-t['origin'][0])*s
    boxes=[]
    strokes=[]
    segments=[]
    for parent in ms:
        if parent.dxf.layer=='FRAME':
            continue
        for e in disassemble.recursive_decompose([parent]):
            if e.dxftype()=='POINT':
                continue
            bounds=bbox.extents([e])
            require(bounds.has_data,'图元包围盒无效')
            x,y=tuple(bounds.extmin)[:2]
            a,b=tuple(bounds.extmax)[:2]
            require(left-EPS<=x<=a<=right+EPS and bottom-EPS<=y<=b<=top+EPS,'超出图框')
            if parent.dxftype()!='TEXT' and parent.dxf.layer!='TITLE':
                require(a<limit-2*s and x>left+2*s and y>bottom+2*s and b<top-2*s,'绘图区越界')
            if e.dxftype() in ('TEXT','MTEXT'):
                require(x>left+s and a<right-s and y>bottom+s and b<top-s,'文字越界')
                boxes.append((x,y,a,b))
            else:
                strokes.append((x,y,a,b))
            if e.dxftype()=='LINE':
                segments.append((tuple(e.dxf.start)[:2],tuple(e.dxf.end)[:2]))
            elif e.dxftype()=='LWPOLYLINE':
                pts=list(e.get_points('xy'))
                segments.extend(zip(pts,pts[1:]+pts[:1]))
    for i,(x,y,a,b) in enumerate(boxes):
        for u,v,c,d in boxes[i+1:]+strokes:
            require(max(u-a,x-c,v-b,y-d)>0.26*s,f'文字碰撞或间隙过小，文字 #{i+1}')
    axes={}
    for (x,y),(a,b) in segments:
        require(math.hypot(x-a,y-b)>1e-8,'零长线')
        if abs(a-x)<1e-8 or abs(b-y)<1e-8:
            vertical=abs(a-x)<1e-8
            key=(vertical,round(x if vertical else y,8))
            lo,hi=sorted([y,b] if vertical else [x,a])
            for start,end in axes.setdefault(key,[]):
                require(min(end,hi)-max(lo,start)<1e-8,f'重复或重叠线 {key}')
            axes[key].append((lo,hi))
    return {'文字框':len(boxes),'文字碰撞':0,'越界':0,'轴向重叠':0,'零长线':0,'线段数':len(segments)}

def render(doc,out,t,s,save_pdf):
    backend=pymupdf.PyMuPdfBackend()
    cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,
                             color_policy=config.ColorPolicy.BLACK)
    Frontend(RenderContext(doc),backend,config=cfg).draw_layout(doc.modelspace())
    data=backend.get_pdf_bytes(layout.Page(*t['sheet']),settings=layout.Settings(
                               fit_page=False,scale=1/s))
    # ezdxf truncates MediaBox to integer points. Preserve the vector scale.
    with pdf.open(stream=data,filetype='pdf') as raw:
        page=raw[0]
        width,height=(x*72/25.4 for x in t['sheet'])
        factor=width/page.rect.width
        dy=height-page.rect.height*factor
        page.clean_contents()
        stream=page.get_contents()[0]
        matrix=f'{factor:.10f} 0 0 {factor:.10f} 0 {dy:.10f} cm\n'.encode()
        raw.update_stream(stream,matrix+page.read_contents())
        page.set_mediabox(pdf.Rect(0,0,width,height))
        data=raw.tobytes()
    if save_pdf:
        (out/'sheet.pdf').write_bytes(data)
        data=(out/'sheet.pdf').read_bytes()
    with pdf.open(stream=data,filetype='pdf') as f:
        page=f[0]
        require(len(f)==1 and max(abs(a*25.4/72-b) for a,b in zip(page.rect[2:],t['sheet']))<0.1,'PDF 纸幅不符')
        paths=page.get_drawings()
        frame=next(q['rect'] for q in paths if q['width'])
        require(max(abs(dim*25.4/72-(nom-2*t['margin'])) for dim,nom in
                    zip((frame.width,frame.height),t['sheet']))<0.01,'PDF 图框比例错误')
        widths={round(q['width']*25.4/72,2) for q in paths if q['width']}
        require({t['layers'][k][2]/100 for k in ('OUTLINE','HIDDEN','CENTER','TITLE')}<=widths,
                f'PDF 线宽不符 {widths}')
        require(len(paths)>30 and not page.get_fonts(),'PDF 矢量路径或字体异常')
        pix=page.get_pixmap(dpi=144)
        pix.save(str(out/'preview.png'))
    with Image.open(out/'preview.png') as im:
        require(im.convert('L').getextrema()[0]<40,'空白预览')
        return {'PNG_px':im.size,'PDF_线宽_mm':sorted(widths),'矢量路径':len(paths),'文字':'转曲'}

def freecad(out):
    cmd=shutil.which('freecadcmd') or shutil.which('FreeCADCmd')
    if not cmd:
        return {'状态':'未安装，使用解析器和预览回退'}
    import tempfile
    with tempfile.TemporaryDirectory(dir=out) as home, (out/'freecad.log').open('wb') as log:
        proc=subprocess.run([cmd,str(Path(__file__).with_name('check_freecad.py').resolve())],
            env={**os.environ,'HOME':home,'CAD_CHECK_DIR':str(out)},stdin=subprocess.DEVNULL,
            stdout=log,stderr=subprocess.STDOUT,timeout=60)
    result=out/'freecad.json'
    require(result.is_file(),'FreeCAD 运行异常，详见 freecad.log')
    info=json.loads(result.read_text())
    require('Unsupported DXF features' not in (out/'freecad.log').read_text(errors='replace'),
            'FreeCAD 报告不支持的 DXF 图元')
    require(info.get('ok') and proc.returncode==0,'FreeCAD 导入失败 '+str(info))
    return info
