"""Part review atlas, all manufactured F1 components. From re-imported STEP only."""
from projection import *
from mechanism import ASSETS
import ezdxf
import os
import pymupdf as pdf
from ezdxf.fonts import fonts
from ezdxf.addons.drawing import Frontend,RenderContext,layout,pymupdf,config
from fontTools.ttLib import TTFont
from shapely import LineString
from math import hypot
from collections import defaultdict
import draft
import drawing as d
from drawing import space,line,rect,dim,text,circle
PARTS=['shaft1','shaft2','shaft3','G1','G2','G3','G4','body','cover','foot','rib0_-1','inspection']+[
    f'cap_{i}_{side}' for i in range(1,4) for side in ['front','rear']]+[f'spacer{i}' for i in range(7)]
def category(n):
    return next((k for k in ['shaft','G','cap','spacer','rib'] if n.startswith(k)),n)
def prep(items,out):
    out.mkdir(exist_ok=True)
    for n in PARTS:
        print(n,end=' ',flush=True)
        s=items[n];kind=category(n);b=bounds(s);cx=sum(b[0])/2
        turn=kind in ('G','cap','spacer','shaft')
        if kind=='shaft':
            top=s.rotate((0,0,0),(0,0,1),-90).rotate((0,0,0),(1,0,0),90)
            sec=s.rotate((0,0,0),(0,0,1),180)
            view='front';coord=-cx
        else:
            top=sec=s;view='front'
            coord=cx if turn else (-7 if n=='body' else 7 if n=='cover' else sum(b[2])/2)
        if kind in ('foot','inspection'):
            view='plan'
            sec=s.rotate((0,0,0),(1,0,0),-90)
            coord=82 if n=='foot' else 0
        if kind=='rib':top=s.rotate((0,0,0),(0,0,1),-90)
        cutview='side' if turn else 'plan'
        if not turn and kind in ('foot','inspection'):cutview='plan'
        keep,zones=cut({n:sec},cutview,coord,False)
        a=hlr([top],view);z=hlr(keep,cutview)
        def viewdata(edges,zones,source,view):
            ext=envelope(source)
            pts=[uv(cq.Vector(*pt),view) for pt in itertools.product(*ext)]
            return dict(edges=edges,zones=zones,hidden=[],box=[min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts),max(y for x,y in pts)])
        data=[viewdata(a,[],dict(s=top),view),viewdata(z,zones,dict(enumerate(keep)),cutview)]
        write(out/(n+'.json'),data)
        path=out/(n+'.step');s.exportStep(str(path))
        check=cq.importers.importStep(str(path)).val()
        demand(check.isValid() and abs(check.Volume()-s.Volume())<max(.01,s.Volume()*1e-5),'零件回读不符 '+n)
    print('STEP OK')
T=read(ASSETS/'part-review.json')
def facts(n,f,p):
    k=category(n)
    cy=f['cylinders'];holes=[c for c in cy if c['inner'] and c['arc']>359]
    def circular(c):return f"Ø{c['D']:g}     L {c['hi']-c['lo']:g}"
    if k=='shaft':
        rows=[('轴段  /  距左端', '直径及长度')]
        start=p['ends'][int(n[-1])-1][0]
        for c in sorted(cy,key=lambda a:a['lo']):
            if not c['inner']:rows.append((f"{c['lo']-start:g}",circular(c)))
        for q in sorted(f['slots'],key=lambda s:s['mid'][1]):
            rows.append((f"槽中心 {q['mid'][1]-start:g}",f"{q['width']:g} × {q['length']:g}   底高 {q['mid'][2]:g}"))
        rows.extend([('外伸端孔',circular(c)) for c in holes])
        return rows
    if k=='G':
        i=int(n[-1])-1;s=p['stages'][i//2];m=s['m'];z=s['z'][i%2];q=f['slots'][0]
        rows=[('模数  /  齿数',f'{m:g}   /   {z}'),('压力角  /  螺旋角',f"{p['pressure']}°   /   0°"),
            ('分度圆',f'Ø{m*z:g}'),('齿顶圆  /  齿根圆',f'Ø{m*(z+2):g}   /   Ø{m*(z-2.5):g}'),
            ('齿厚减薄量',f"{p['tooth_thinning_per_gear']:g}  每轮"),('轮毂孔',f"Ø{p['gear_seats'][i]:g}"),
            ('键槽  /  宽 × 长',f"{q['width']:g} × {q['length']:g}   居中"),('槽顶距轴线',f"{q['mid'][2]:g}")]
        if len(holes)>1:
            other=[c for c in holes if abs(c['p'][2])>1 or abs(c['p'][0]-q['mid'][0])>1]
            h=other[0];rows.append(('腹板孔',f"{len(other)} × Ø{h['D']:g}  均布"))
            rows.append(('分布圆  /  板厚',f"Ø{2*hypot(h['p'][0]-q['mid'][0],h['p'][2]):g}   /   {h['hi']-h['lo']:g}"))
        return rows
    if k in ('cap','spacer'):
        rows=[]
        for c in sorted(cy,key=lambda a:a['lo']):
            if c['D']>6:rows.append(('孔' if c['inner'] else '外圆',circular(c)))
        bolts=[c for c in holes if c['D']<6]
        if bolts:
            v=bolts[0];cx=next(c['p'][0] for c in cy if not c['inner'])
            rows.extend([('安装孔',f"{len(bolts)} × Ø{v['D']:g}  均布"),('分布圆',f"Ø{2*hypot(v['p'][0]-cx,v['p'][2]):g}"),('首孔方位','距 +X 轴 30°')])
        return rows
    if k in ('body','cover'):
        return [('合镗座孔','Ø52  /  Ø72  /  Ø90'),('轴线中心距','125   /   168'),('孔轴 X 坐标','0   /   125   /   293'),('合箱孔','10 × Ø11'),('定位孔','2 × Ø6'),('端盖紧固位置','18 × Ø5  简化孔'),('轴承座壁厚','25  轴向'),('结合凸缘厚度','15'),('孔坐标','见 bores.csv'),('安装面','Z = 0')]
    if k=='foot':return [('地脚孔','4 × Ø17'),('中心跨距','546 × 164'),('边距','15  /  30'),('角部圆角','R12')]
    if k=='inspection':return [('通气孔','Ø14  居中'),('紧固孔','4 × Ø6.5'),('中心跨距','116 × 84'),('角部圆角','R9')]
    return [('下底  /  上底','16  /  7'),('安装数量','正反各 3 件'),('布置 X','60  /  205  /  388'),('结合侧 Y','±94')]
def layout_sheet(n,i,views,f,p,path):
    k=category(n);name=draft.GROUPS[draft.group(n)-1][1]
    doc=ezdxf.new('R2010',setup=['linetypes'],units=4);ms=doc.modelspace()
    draft.doc=d.doc=doc;draft.ms=d.ms=ms;d.lines.clear()
    style=d.style=read(ASSETS/'a0-step.json')|T
    for layer,(color,lt,w) in style['layers'].items():doc.layers.add(layer,color=color,linetype=lt,lineweight=w)
    doc.header['$LTSCALE']=1.6;doc.appids.add('RD')
    doc.styles.add('CN',font=style['font']);doc.styles.add('LATIN',font='DejaVuSans.ttf')
    doc.dimstyles.new('RD',dxfattribs=dict(dimtxsty='LATIN',dimtxt=T['dimension'],dimasz=T['arrow'],dimblk='OPEN',dimgap=1,dimexe=1.5,dimexo=1.2,dimtad=1,dimdec=4,dimzin=8,dimdsep=46,dimtih=0,dimtoh=0))
    layout_id=f'RD-012  /  P{i:02}'
    rect(10,10,584,410,'FRAME');line(418,10,418,410,'FRAME')
    line(10,382,584,382,'TITLE')
    def label(x,y,v,size='text',col='TITLE'):text(x,y,v,size,False,col)
    label(19,396,layout_id,'heading','LEADER');label(102,396,name+'   /   '+n,'title')
    label(318,396,'零件工艺审阅图    ·    F1','heading')
    label(427,396,'尺寸与特征    /    mm','heading','LEADER')
    rows=facts(n,f,p)
    for j,(key,val) in enumerate(rows):
        y=373-j*14
        label(427,y,key,'text','DIM');label(493,y,val)
        line(423,y-7,579,y-7,'DETAIL')
    label(427,215,'工艺建议    /    待确认','heading','LEADER')
    line(418,226,584,226,'TITLE')
    for j,(tag,value) in enumerate(zip(['基准','配合','粗糙度','形位','工序'],T['proposal'][k])):
        label(427,198-j*14,tag,'text','DIM');label(458,198-j*14,value)
    line(418,129,584,129,'TITLE');label(427,118,'技术要求    /    评审项','heading','LEADER')
    for j,s in enumerate(['01    去毛刺，锐边倒钝。','02    粗糙度单位为 μm，槽高自轴线量取。','03    材料、热处理、未注公差及螺纹须另行确认。','04    仅供方案评审，未经签审不得加工。']):
        label(427,103-11*j,s,'small')
    line(418,60,584,60,'FRAME')
    label(427,47,name,'title');label(509,47,f'P{i:02}   /   25','heading','DIM')
    line(418,35,584,35,'TITLE')
    roundpart=k in ('G','spacer','cap')
    pair=roundpart or k=='rib'
    size=[(x-u,y-v) for u,v,x,y in [a['box'] for a in views]]
    if pair:
        limit=min(286/sum(a for a,b in size),249/max(b for a,b in size))
    else:limit=min(321/max(a for a,b in size),237/sum(b for a,b in size),151/max(b for a,b in size))
    scale=next(q for q in T['scales'] if q<=limit+1e-6)
    label(427,22,f'A2     比例   {scale:g} : 1','text')
    label(508,22,'单位  mm     /    REV  1.6','text')
    if pair:
        shift=(size[0][0]-size[1][0])*scale/4
        centers=[(214-((size[1][0]*scale+69)/2),215),(214+((size[0][0]*scale+69)/2),215)]
    else:
        centers=[(214,213+size[1][1]*scale/2+39),(214,213-size[0][1]*scale/2-39)]
    lab=['端面投影','A—A   轴向全剖'] if roundpart else ['外形投影','A—A   剖视']
    if k=='shaft':lab=['键槽俯视    /    左端为轴向原点','A—A   过轴线纵剖']
    if k in ('body','cover'):lab[1]+='    Z = '+('-7' if k=='body' else '+7')
    if k in ('foot','inspection'):lab[1]+='    Y = '+('-82' if k=='foot' else '0')
    if k=='rib':lab[1]+='    Z = -84'
    expected=[]
    def measure(id,a,b,base,angle=0,prefix=''):
        dim(id,*a,*b,base,angle,label=prefix+'<>')
        expected.append((id,abs(a[int(angle==90)]-b[int(angle==90)])))
    for j,(view,(cx,cy)) in enumerate(zip(views,centers)):
        u,v,x,y=view['box'];X=(u+x)/2;Y=(v+y)/2
        scalept=lambda a,b:(cx+(a-X)*scale,cy+(b-Y)*scale)
        by=cy-(y-v)*scale/2
        text(cx,by-31,lab[j],'text',True,'LEADER')
        g=1/scale
        with space('section' if j else 'face',scalept(0,0),scale):
            draft.draw_edges(dict(view,zones=[]),False,{n:1})
            for _,area,rings in view['zones']:
                h=ms.add_hatch(dxfattribs=d.at('HATCH'))
                h.set_pattern_fill('ANSI31',style=0,color=256,angle=T['hatch'][0]-45,scale=T['hatch'][1]/3.175)
                for index,ring in enumerate(rings):
                    h.paths.add_polyline_path([d.pt(*a) for a in ring],is_closed=True,flags=int(index==0))
            if roundpart or k=='shaft':
                line(u-5*g,Y,x+5*g,Y,'AXIS')
                if not j and roundpart:
                    line(X,v-5*g,X,y+5*g,'AXIS')
                    if k=='G':
                        idx=int(n[-1])-1;st=p['stages'][idx//2]
                        circle(X,Y,st['m']*st['z'][idx%2]/2,'PITCH')
                    for hole in f['cylinders']:
                        if hole['inner'] and hole['arc']>359 and hypot(hole['p'][0]-X,hole['p'][2])>1:
                            a,b=hole['p'][0],hole['p'][2];d.axis(a,b,hole['D']/2+2*g)
            if not j and k=='cap':
                bolt=next(a for a in f['cylinders'] if abs(a['D']-5.5)<EPS)
                radius=hypot(bolt['p'][0]-X,bolt['p'][2])
                circle(X,Y,radius,'PITCH')
                measure('pcd',(X,Y-radius),(X,Y+radius),(x+14*g,Y),90,'Ø')
            if not j and k in ('foot','inspection'):
                for h in f['cylinders']:
                    if h['inner']:d.axis(*h['p'][:2],h['D']/2+2*g)
            if not j:
                # Cutting-plane ends and arrows use paper-space lengths.
                if roundpart:
                    for yy,sg in ((v,-1),(y,1)):
                        q=yy+sg*10*g
                        line(X,q-4*g,X,q+4*g,'CUT')
                        line(X-10*g,q,X,q,'DIM')
                        for sign in [-1,1]:line(X,q,X-3*g,q+sign*g,'CUT')
                        text(X-15*g,q,'A','text',True,'DIM')
                else:
                    yy={'shaft':Y,'foot':-82,'inspection':0,'body':-7,'cover':7,'rib':-84}[k]
                    for xx,sg in ((u,-1),(x,1)):
                        q=xx+sg*9*g
                        line(q-3*g,yy,q+3*g,yy,'CUT')
                        line(q,yy+11*g,q,yy,'DIM')
                        for sign in [-1,1]:line(q,yy,q+sign*g,yy+3*g,'CUT')
                        text(q,yy+15*g,'A','text',True,'DIM')
                if k in ('body','cover'):
                    for h in f['cylinders']:
                        if h['inner'] and abs(h['d'][1])>.99 and h['lo']<0:
                            a,b=h['p'][0],h['p'][2]
                            if h['arc']>359:d.axis(a,b,h['D']/2+1.5*g)
                            elif h['D']>=52:line(a,b-6*g,a,b+6*g,'AXIS')
                    for m,(a,b) in enumerate([(0,125),(125,293)]):
                        measure('center'+str(m),(a,0),(b,0),(a,y+14*g))
                if k=='G':
                    st=p['stages'][(int(n[-1])-1)//2];teeth=st['z'][(int(n[-1])-1)%2]
                    rp=teeth*st['m']/2
                    measure('pitch',(X-rp,Y),(X+rp,Y),(X,y+21*g),0,'Ø')
                if not roundpart:measure('width',(u,v),(x,v),(u,v-17*g))
                if k!='G':measure('height',(u,v),(u,y),(u-16*g,v),90,'Ø' if roundpart or k=='shaft' else '')
                if k=='shaft':
                    for m,s in enumerate(f['slots']):
                        left=s['mid'][1]-s['length']/2
                        measure('slot'+str(m),(left,Y),(left+s['length'],Y),(left,y+14*g))
                if k in ('foot','inspection'):
                    a,b=(273,82) if k=='foot' else (58,42)
                    measure('pitch-x',(X-a,Y+b),(X+a,Y+b),(X,y+14*g))
                    measure('pitch-y',(X+a,Y-b),(X+a,Y+b),(x+25*g,Y),90)
            else:
                if pair:measure('axial',(u,v),(x,v),(u,v-16*g))
                elif k!='shaft':measure('depth',(u,v),(u,y),(u-16*g,v),90)
                if k in ('G','spacer'):
                    bore=p['gear_seats'][int(n[-1])-1] if k=='G' else next(a['D'] for a in f['cylinders'] if a['inner'])
                    measure('bore',(x,-bore/2),(x,bore/2),(x+15*g,0),90,'Ø')
                if k=='shaft':
                    steps=sorted([a for a in f['cylinders'] if not a['inner']],key=lambda a:a['lo'])
                    for m,c in enumerate(steps):
                        if scale*(c['hi']-c['lo'])>17:
                            measure('section'+str(m),(c['lo'],c['D']/2),(c['hi'],c['D']/2),(c['lo'],y+14*g))
    d.emit();doc.saveas(path)
    re=ezdxf.readfile(path)
    audit=re.audit();demand(not audit.errors and not audit.fixes,n+' DXF 审计失败')
    model=re.modelspace();actual=list(model.query('DIMENSION'))
    demand(len(actual)==len(expected) and len(model.query('HATCH'))==len(views[1]['zones'])>0,n+' 漏标或漏剖面')
    for (id,value),e in zip(expected,actual):
        demand(abs(e.get_measurement()/scale-value)<EPS and abs(e.override().get('dimlfac',1)-1/scale)<1e-6,'标注回读偏差 '+n)
    return re,[(n,key,ref,e.get_measurement()/scale,scale) for (key,ref),e in zip(expected,actual)]
def atlas(root,out,cache):
    p=read(root/'parameters.json');f=read(out/'features.json')
    font=cache/'NotoSansCJKsc-Regular.otf'
    cache.mkdir(exist_ok=True)
    if not font.exists():TTFont(os.getenv("RD_FONT","/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),fontNumber=2).save(font)
    fonts.font_manager.build([str(cache)])
    merged=pdf.open();rows=[];index=[]
    target=out/'parts';preview=out/'png';preview.mkdir(exist_ok=True)
    for i,n in enumerate(PARTS,1):
        path=target/(n+'.dxf')
        views=read(target/(n+'.json'))
        doc,checks=layout_sheet(n,i,views,f[n],p,path)
        rows+=checks
        doc.styles.get('CN').dxf.font=font.name
        ctx=RenderContext(doc);ctx.set_current_layout(doc.modelspace())
        def colors(layers):
            for layer in layers:layer.color=d.style['ink'].get(layer.layer.upper(),'#112738')
        ctx.set_layer_properties_override(colors)
        backend=pymupdf.PyMuPdfBackend()
        Frontend(ctx,backend,config=config.Configuration(background_policy=config.BackgroundPolicy.WHITE)).draw_layout(doc.modelspace())
        data=backend.get_pdf_bytes(layout.Page(*T['sheet']),settings=layout.Settings(fit_page=False,scale=1))
        with pdf.open(stream=data,filetype='pdf') as one:
            demand(len(one)==1,'PDF 分页异常')
            merged.insert_pdf(one)
        index.append([i,n,len(views[0]['edges']),len(views[1]['edges']),len(views[1]['zones']),len(checks)])
        print(index[-1],flush=True)
    merged.set_toc([[1,f'{i:02d}  '+n,i] for i,n in enumerate(PARTS,1)])
    merged.save(out/'workshop.pdf',deflate=True,garbage=4)
    with pdf.open(out/'workshop.pdf') as check:
        demand(len(check)==len(PARTS),'图册页数不符')
        for i,page in enumerate(check):
            page.get_pixmap(dpi=95).save(str(preview/(PARTS[i]+'.png')))
    csvfile(out/'part-dims.csv',[['名称','项目','模型或参数计算值','DXF回读','比例','偏差','判定']]+[[*r,r[3]-r[2],'通过'] for r in rows])
    csvfile(out/'sheets.csv',[['页次','零件','投影边数','剖视边数','填充分区','标注数'],*index])
    bom=list(csv.reader((root/'bom.csv').open(encoding='utf-8-sig')))[1:]
    csvfile(out/'scope.csv',[['零件','名称','图册页码或范围假设']]+[[n,name,PARTS.index('rib0_-1' if n.startswith('rib') else n)+1 if n in PARTS or n.startswith('rib') else '标准件或外购件，须核对选型'] for _,n,_,name,*_ in bom])
if __name__=='__main__':
    root,out=map(Path,sys.argv[1:3]);atlas(root,out,out.parent/'cache')
