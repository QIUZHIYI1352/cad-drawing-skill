"""Produce the sheet exclusively from the projected edges and section contours."""
from core import *
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assembly'))
import drawing as d
from drawing import space,line,path,circle,arc,dim,text,rect,leader,ms,doc,tag
from math import atan2,hypot,degrees
from shapely import LineString
from collections import defaultdict
style=read(d.assets/'a0-step.json')
d.style=style
def tidy(x):return round(x,6)+0.
def center(b):return tidy(sum(b)/2)
def length(b):return tidy(b[1]-b[0])
def group(n):
    for i,(key,label) in enumerate(GROUPS):
        if n.startswith(key):return i+1
    raise ValueError(n)
GROUPS=[('body','下箱座'),('cover','上箱盖'),('foot','底板'),('rib','加强筋'),
        ('shaft1','输入轴'),('shaft2','中间轴'),('shaft3','输出轴'),
        ('G1','高速小齿轮'),('G2','高速大齿轮'),('G3','低速小齿轮'),('G4','低速大齿轮'),
        ('key','平键'),('spacer','定位套'),('inner','轴承内圈'),('outer','轴承外圈'),('ball','滚动体'),
        ('cap_','轴承端盖'),('seal','油封'),('screw','端盖螺钉'),('split','合箱螺栓'),
        ('pin','定位销'),('inspection','检查孔盖'),('lid_','盖板螺钉'),('breather','通气器'),
        ('plug','放油螺塞'),('sight','油位镜座'),('glass','视镜片')]
def pattern(n,idx,rd):
    if rd:
        if n.startswith('G'):return 'gear'+n[1:]
        for k in style['fill']:
            if n.startswith(k):return k
        if n.startswith('spacer'):return 'sleeve'
    return 'default'+str(1+idx%2)
def draw_edges(v,rd,parts):
    seen=set()
    for items,layer in [(v['edges'],'OUTLINE'),(v['hidden'],'HIDDEN')]:
        for k,*fields in items:
            if k=='P':
                pts=LineString(fields[0]).simplify(.000005).coords
                pts=[tuple(map(tidy,p)) for p in pts]
                if len(pts)>2:
                    key=min(tuple(pts),tuple(reversed(pts)))
                    if key in seen:continue
                    seen.add(key)
                    ms.add_lwpolyline([d.pt(*v) for v in pts],dxfattribs=d.at(layer))
                    continue
                fields=pts;k='L'
            if k=='L':
                a,b=[tuple(map(tidy,p)) for p in fields]
                if a==b:continue
                if rd and layer=='HIDDEN' and (a[0]!=b[0] or not any(abs(abs(a[0]-cx)-8.5)<.0001 for cx in (-78,468))):continue
                key=tuple(sorted([a,b]))
                if key not in seen:line(*a,*b,layer);seen.add(key)
            else:
                o,r,*ends=fields
                angles=[degrees(atan2(y-o[1],x-o[0]))%360 for x,y in ends]
                key=tuple(map(tidy,[*o,r,*angles]))
                if key in seen:continue
                seen.add(key)
                if k=='C':circle(*o,r,layer)
                else:arc(*o,r,*angles,layer)
    for name,area,rings in v['zones']:
        h=ms.add_hatch(dxfattribs=d.at('HATCH'))
        angle,step=style['fill'][pattern(name,list(parts).index(name),rd)]
        h.set_pattern_fill('ANSI31',style=0,color=256,angle=angle-45,scale=step/3.175)
        for i,ring in enumerate(rings):
            pts=[d.pt(*p) for p in ring]
            if math.dist(pts[0],pts[-1])<1e-7:pts.pop()
            h.paths.add_polyline_path(pts,is_closed=True,flags=1 if not i else 0)
        tag(h,name)
def table(x,y,widths,h,rows):
    y0=y-len(rows)*h
    for i in range(len(rows)+1):line(x,y-i*h,x+sum(widths),y-i*h,'TITLE')
    for i,w in enumerate(widths):
        line(x,y,x,y0,'TITLE')
        for j,row in enumerate(rows):
            text(x+w/2,y-h*(j+.5),row[i],'small',True,'TITLE','cell')
        x+=w
    line(x,y,x,y0,'TITLE')
def reducer_tables(root,parts,scale,stats):
    p=read(root/'parameters.json')
    report=read(root/'engineering-results.json')
    load=read(root/'load-case.json')
    screen=read(root/'sweep.json')
    train=read(root/'train.json')
    quantities=Counter(group(n) for n in parts)
    x,y,right,top=style['title_block']
    # Right-hand title block and bottom-up assembly schedule.
    line(695,10,695,404,'FRAME');line(695,404,right,404,'FRAME')
    line(x,y,x,top,'FRAME');line(x,top,right,top,'FRAME')
    line(x+58,y,x+58,top,'TITLE')
    for j,k in enumerate(['批准','工艺','审核','校对','制图','设计','签署']):
        yy=y+8*j
        if j:line(x,yy,x+58,yy,'TITLE')
        text(x+9,yy+4,k,'small')
    for xx in [x+18,x+38]:line(xx,y,xx,top,'TITLE')
    text(x+28,top-4,'签名','small');text(x+48,top-4,'日期','small')
    for yy in [y+15,y+37]:line(x+58,yy,right,yy,'TITLE')
    for dx in [87,120,149]:line(x+dx,y+37,x+dx,top,'TITLE')
    for xx,key,value in [(72,'图幅','A0'),(103,'比例',scale),(134,'单位','mm'),(164,'投影','第一角法')]:
        text(x+xx,y+51,key,'small');text(x+xx,y+42,value,'small')
    text(x+119,y+26,'展开式二级减速器   装配图','heading')
    text(x+92,y+7.5,'RD-012  /  '+p['revision'],'text')
    text(x+150,y+7.5,'第 1 张   共 1 张','small')
    nums=[]
    for i,(key,label) in enumerate(GROUPS,1):
        code=key.rstrip('_')
        if 8<=i<=11:
            g=p['stages'][(i-8)//2]
            code=f"m{g['m']:g}   z{g['z'][(i-8)%2]}"
        if i==12:code='GB/T 1096'
        if i in (14,15,16):code='GB/T 276 组内件'
        nums.append([i,code,label,quantities[i],'待定'])
    table(x,style['bom_top'],[18,55,58,20,29],11,[*reversed(nums),['序号','代号或规格','名称','数量','材料']])
    text(x+90,388,'明细表     /     按模型实体分组','heading')
    text(716,386,'传动参数     /     i = '+train['ratio'],'heading',False)
    table(715,374,[42,36,60,61,66],12,[['级别','模数','齿数','中心距','重合度']]+
      [[label,g['module'],' / '.join(map(str,g['teeth'])),f"{g['center']:g}",f"{g['contact']:.3f}"]
      for label,g in zip(('高速','低速'),train['stages'])])
    table(715,328,[42,55,50,50,68],12,[['轴系','轴承代号','轴颈','座孔','转速 r/min']]+
       [[label,p['bearing_codes'][i],'Ø'+str(p['shafts'][i]),'Ø'+str(p['bearings'][i][0]),f"{report['rpm'][i]:.2f}"] for i,label in enumerate(['输入','中间','输出'])])
    text(716,259,'装配与运动检查','heading',False)
    text(855,259,f"回转检查   {screen['moving_pairs']} 对",'text',False)
    table(715,248,[84,48,80,53],12,[
         ['定位校核 / 项',report['mates'], '尺寸链 / 条',report['chains']],
         ['模型实体 / 个',len(parts),'静态干涉 / 对',len(stats['clashes'])],
         ['高速级最小距离 / μm',f"{report['meshes'][0]['min_mm']*1e3:.2f}",'低速级最小距离 / μm',f"{report['meshes'][1]['min_mm']*1e3:.2f}"]])
    text(716,193,'装配技术说明','heading',False)
    notes=['1. 以输入轴与箱体宽度中面交点为基准。剖分面两销定位，合箱后复核轴承座孔同轴度。',
           '2. 水平剖面沿箱体结合面。轴、键及滚动体按不剖表达，轴承、螺纹及密封为简化结构。',
           '3. 装配前清理毛刺。检查齿侧间隙、接触斑点和轴向定位，确认无卡滞后再试运转。',
           '4. 负转速表示反向。表内最小距离取无载居中齿廓采样值，不能作为加工侧隙要求。',
           '5. 两轴承套圈及滚动体按模型列项，采购按成套轴承。平键与轴承规格见配套清单。',
           f"6. 示例功率 {load['power_kW']:g} kW，工况系数 {load['service']:g}。材料及载荷待确认，强度与寿命估算见计算书。"]
    for i,note in enumerate(notes):text(716,176-15*i,note,'text',False)
    line(715,82,980,82,'TITLE')
    text(716,64,'A－A    Z = 0 mm        /        B－B    X = 293 mm','text',False)
    text(716,41,'设计复核用      ·      未经签审不得投产','heading',False)
    text(716,23,'RD-012      /      STEP 实体投影      /      A0 横向','small',False)
def tables(root,rd,parts,ext,scale,cuts):
    n=len(parts);stats=read(root/'interference.json')
    rev='STEP';name='三维装配投影图'
    if (root/'recipe.json').is_file():
        spec=read(root/'recipe.json')
        name=spec['title']
        rev='CAD   /   '+read(Path(__file__).resolve().parents[2]/'assets/version.json')['version']
        table(930,404,[72,59,59,59],14,[['实体','X 长度','Y 长度','Z 长度']]+
           [[k[4:],*[f'{length(z):.3f}' for z in b]] for k,b in parts.items()])
        text(712,389,'设计参数    /    mm、度或数量','heading',False)
        entries=list(spec['params'].items())
        cols=2 if len(entries)>9 else 1
        for i in range(cols):
            table(711+104*i,376,[60,40],11.4,[['参数','名义值']]+
                  [[spec.get('labels',{}).get(k,k),format(v,'.8g')] for k,v in entries[9*i:9*i+9]])
        notes=['1. 依据特征配方重建，采用第一角法。','2. 基准及坐标详见特征表 operations.csv。','3. 圆柱面与实体外形已回读检查。','4. 剖面填充按实际材料边界裁切。','5. 未注公差、材料及工艺待确定。']
    elif rd:
        return reducer_tables(root,parts,scale,stats)
    else:
        table(930,404,[37,70,70,72],14,[['实体','X 长度','Y 长度','Z 长度']]+
           [[i,*[f'{length(z):.3f}' for z in b]] for i,b in enumerate(list(parts.values())[:22],1)])
        text(712,388,'模型范围    /    mm','heading',False)
        table(711,377,[32,85,85],15,[['方向','最小值','最大值']]+[[k,f'{l:.3f}',f'{h:.3f}'] for k,(l,h) in zip('XYZ',ext)])
        notes=['1. 按导入坐标系正投影，尺寸单位为 mm。','2. 剖视按切面保留侧实际材料填充。','3. 编号与完整实体明细见 bom.csv。','4. 表中最多列出前 22 个实体。','5. 标注外形及选定实体的投影跨度。']
    text(712,254,'剖切说明','heading',False)
    for i,note in enumerate(notes):text(712,240-i*12,note,'text',False)
    text(712,156,'装配检查','heading',False)
    table(711,144,[90,112],12,[
        ['A－A    /    Z',f'{cuts[0]:.3f} mm'],['B－B    /    X',f'{cuts[1]:.3f} mm'],
        ['实体数量',n],['相交体积计算',str(stats['boolean_checks'])+' 对'],['静态干涉','未检出  (> 0.000001 mm³)']])
    line(695,10,695,404,'FRAME');line(695,74,1179,74,'FRAME')
    for x in [820,1046]:line(x,10,x,74,'TITLE')
    for y in [31,52]:
        line(695,y,820,y,'TITLE');line(1046,y,1179,y,'TITLE')
    for y,a,b in [(63,'第一角法','图幅   A0'),(42,'单位   mm','比例   '+scale),(21,'设计复核用','第 1 张    共 1 张')]:
        text(757,y,a);text(1113,y,b)
    text(933,55,name,'title')
    text(933,36,'零  件  图' if n==1 else '装  配  图','heading')
    text(933,21,rev)
def rdmarks(view,parts,p,M):
    shafts=[parts['shaft'+str(i)] for i in [1,2,3]]
    xs=[center(s[0]) for s in shafts]
    a,b,c=xs
    left,right=p['mount_x']
    foot_z=tidy(parts['foot'][2][0])
    top=tidy(parts['shaft1'][1][1])
    end=-tidy(parts['shaft3'][1][0])
    rin=M['input-d']/2;rout=M['output-d']/2
    bearing=[center(parts['outer3_'+k][1]) for k in ['front','rear']]
    if view=='front':
        for x,r in zip(xs,[45,55,64]):
            line(x-r,0,x+r,0,'AXIS');line(x,-r,x,r,'AXIS')
        for x,y in [(15,-94),(416,-129)]:
            line(x-23,y,x+23,y,'AXIS');line(x,y-23,x,y+23,'AXIS')
        dim('a1',a,46,b,55,(0,93))
        dim('a2',b,55,c,64,(0,93),chain=True)
        dim('axis-height',-93,foot_z,-46,0,(-116,0),90)
        dim('mount-x',left,foot_z,right,foot_z,(0,-182))
        for x in p['mount_x']:line(x,-176,x,-148,'AXIS')
        for rec in [(1,-32,-56,-34,-113),(2,46,107,9,144),(4,205,-111,236,-136),
                    (17,110,29,76,61),(19,293,51,322,74),(20,384,18,412,55),
                    (22,160,161,126,183),(23,248,167,277,151),(24,190,174,208,194),
                    (25,416,-129,450,-94),(26,0,-101,-24,-81),(27,16,-92,47,-68)]:
            leader(*rec)
    elif view=='plan':
        for s,x in zip(shafts,xs):
            line(x,min(-118,s[1][0]-6),x,max(118,s[1][1]+6),'AXIS')
        for i,(x,y) in enumerate(zip([a,b,b,c],[-32,-32,27,27]),1):
            g=parts['G'+str(i)]
            l,h=map(tidy,g[1])
            left_gear=i in (1,3)
            q=tidy(g[0][0 if left_gear else 1])
            if left_gear:dim('width'+str(i),q,l,q,h,(q-14,0),90)
            else:
                e=ms.add_linear_dim(base=d.pt(q+12,0),p1=d.pt(q,l),p2=d.pt(q,h),angle=90,
                     location=d.pt(q+8,(l+h)/2+7),dimstyle='RD',dxfattribs=d.at('DIM'))
                e.render();tag(e.dimension,'width'+str(i))
            m=p['stages'][(i-1)//2]
            radius=m['m']*m['z'][(i-1)%2]/2
            for sign in [-1,1]:line(x+sign*radius,l-3,x+sign*radius,h+3,'PITCH')
        for x in p['mount_x']:
            for y in p['mount_y']:
                line(x-12,y,x+12,y,'AXIS');line(x,y-12,x,y+12,'AXIS')
        dim('mount-y',left,p['mount_y'][0],left,p['mount_y'][1],(-109,0),90)
        dim('bearing-span',325,bearing[0],325,bearing[1],(493,0),90)
        dim('gear-offset',parts['G2'][0][1],center(parts['G2'][1]),parts['G4'][0][1],center(parts['G4'][1]),(453,0),90)
        dim('input-length',a-rin,top-M['input-length'],a-rin,top,(-45,0),90)
        dim('input-d',a-rin,top,a+rin,top,(0,180),label='Ø<>')
        dim('key-in',-4,123,-4,123+M['key-in'],(-27,0),90)
        dim('key-out',300,-182,300,-182+M['key-out'],(340,0),90)
        path([(-84,-88),(-99,-127),(-65,-127)],'LEADER')
        text(-82,-134,'4 × Ø17 通孔','small')
        for rec in [(5,8,145,35,168),(6,118,61,137,157),(8,-21,-42,-54,-135),
                    (9,202,-30,220,-156),(10,97,27,70,140),(12,125,-34,104,-144),
                    (13,145,-60,166,-132),(14,105.5,81,103,151),(15,159,81,198,155),
                    (16,151.75,81,160,137),(21,367,104,399,156)]:
            leader(*rec)
    else:
        line(-121,0,200,0,'AXIS')
        dim('output-length',end-M['output-length'],-rout,end,-rout,(0,-82))
        dim('output-d',end,-rout,end,rout,(212,0),90,label='Ø<>')
        dim('base-depth',-M['base-depth']/2,foot_z,M['base-depth']/2,foot_z,(0,-186))
        dim('floor',112,foot_z,112,foot_z+M['floor'],(142,0),90)
        dim('case-depth',-M['case-depth']/2,132,M['case-depth']/2,132,(0,186))
        dim('flange',-113,M['flange']/2,-113,-M['flange']/2,(-139,0),90)
        for rec in [(3,36,-163,171,-134),(7,148,15,188,62),(11,-23,112,-144,140),(18,106,29,162,100)]:
            leader(*rec)
def draw(root,rd,attempt=0):
    views=read(root/'views.json')
    shift=[0,7,12,17][attempt]
    parts=views['parts']
    generated=views.get('generated',{})
    ext=views['box']
    p=read(root/'parameters.json') if rd else None
    mx,my,mz=map(center,ext)
    X,Y,Z=[tuple(map(tidy,e)) for e in ext]
    scales=[10,5,2,1,.5,.2,.1,.05,.02,.01,.005,.002,.001]
    if 'generated' in views:scales=sorted(scales+[8,6,4,3,2.5,1.5,.25,.125],reverse=True)
    s=1 if rd else next((v for v in scales if
         length(X)*v<=555 and length(Y)*v<=320 and length(Z)*v<=325),None)
    demand(s is not None,'装配超出可用图幅比例')
    if not rd:
        style['views']=dict(front=(350-mx*s,612-mz*s),plan=(350-mx*s,222-my*s),side=(922+my*s,612-mz*s))
    style['scale']=s
    scale=f'{s:g}∶1' if s>=1 else f'1∶{1/s:g}'
    rect(*style['frame'],'FRAME')
    for view in ('front','plan','side'):
        with space(view,zoom=s):
            draw_edges(views[view],rd,parts)
            if rd:rdmarks(view,parts,p,views["actual"])
            else:
                if view=='front' or ('generated' in views and view in ('plan','side')):
                    centers={}
                    for typ,*data in views[view]['edges']:
                        if typ=='C':
                            xy,r=data
                            u=tuple(map(tidy,xy))
                            centers[u]=max(r,centers.get(u,0))
                    for (x,y),r in centers.items():
                        if r*s>=3:
                            line(x-r-3/s,y,x+r+3/s,y,'AXIS')
                            line(x,y-r-3/s,x,y+r+3/s,'AXIS')
                for axis,n,bb,size in additional(views,s):
                    lo,hi=bb[axis]
                    key='span-'+str(axis)
                    if axis==0 and view=='front':
                        dim(key,lo,bb[2][1],hi,bb[2][1],(0,Z[1]+16/s))
                    if axis==1 and view=='side':
                        dim(key,-hi,bb[2][1],-lo,bb[2][1],(0,Z[1]+16/s))
                    if axis==2 and view=='side':
                        dim(key,-bb[1][0],lo,-bb[1][0],hi,(-Y[0]+20/s,0),90)
            if 'generated' in views:
                if view=='plan':
                    for x,y,r in generated.get('circles',[]):
                        circle(x,y,r,'AXIS','pcd')
                # Independent annotation lanes on the top and left sides.
                stack=Counter()
                for i,(which,axis,a,b,base,mark) in enumerate(views['generated']['dims']):
                    if view!=which:continue
                    stack[axis]+=1
                    edge=(20+shift+14*(stack[axis]-1))/s
                    lo=-Y[1] if view=='side' else X[0]
                    hi=Y[1] if view=='plan' else Z[1]
                    demand((b-a)*s>=10,'附加尺寸空间不足，需调整标注或比例')
                    if axis=='h':
                        dim('feature-'+str(i),a,base,b,base,(0,hi+edge),0,label=mark+'<>')
                    else:
                        dim('feature-'+str(i),base,a,base,b,(lo-edge,0),90,label=mark+'<>')
            if view=='front':
                dim('overall-x',X[0],Z[0],X[1],Z[0],(0,Z[0]-(22 if rd else 20)/s),label='Ø<>' if generated.get('diameter')=='x' else '<>')
                if generated.get('omit')!='z':
                    dim('overall-z',X[1],Z[0],190 if rd else X[1],Z[1],(X[1]+32/s,0),90)
                for x in [X[0]-(10 if rd else 13)/s,X[1]+14/s]:
                    z=views['z']
                    line(x,z+7/s,x,z-7/s,'CUT')
                    path([(x-1.6/s,z-3/s),(x,z-7/s),(x+1.6/s,z-3/s)],'CUT')
                    text(x,z+(15+shift)/s,'A')
            elif view=='plan':
                if generated.get('omit')!='y':
                    dim('overall-y',268 if rd else X[1],Y[0],12.5 if rd else X[1],Y[1],(X[1]+35/s,0),90,
                        label='Ø<>' if generated.get('diameter')=='y' else '<>')
                x=views['x']
                for y in ([145,-202] if rd else [Y[0]-14/s,Y[1]+14/s]):
                    u=x
                    line(u-11/s,y,u,y,'CUT')
                    path([(u-4/s,y+1.6/s),(u,y),(u-4/s,y-1.6/s)],'CUT')
                    text(u-(16+shift)/s,y,'B')
    text(45,811,'主视图','heading',False);text(720,811,'B－B    纵剖视图','heading',False)
    text(47,393,'A－A    水平剖视图','heading',False)
    if views.get('iso'):
        # Place the HLR axonometric below the component list, clear of dimensions.
        cloud=[]
        for typ,*args in views['iso']:
            if typ=='L':cloud.extend(args)
            elif typ=='P':cloud.extend(args[0])
            else:
                (a,b),r=args[:2]
                cloud.extend([(a-r,b-r),(a+r,b+r)])
        ux,uy=zip(*cloud)
        top=404-14*(len(parts)+1)-18
        size=min(198/(max(ux)-min(ux)),(top-120)/(max(uy)-min(uy)))
        origin=(1050-(max(ux)+min(ux))*size/2,(120+top)/2-(max(uy)+min(uy))*size/2)
        with space('iso',origin,size):
            draw_edges(dict(edges=views['iso'],hidden=[],zones=[]),False,parts)
        text(1050,99,'轴测参考    /    不按主图比例','heading')
    tables(root,rd,parts,ext,scale,(views['z'],views['x']))
    d.emit()
    doc.set_modelspace_vport(height=841,center=(594.5,420.5))
    from projection_checks import remove_retraced_curves
    dropped=remove_retraced_curves(ms)
    from verify import fingerprint
    write(root/'profile.json',{'fingerprint':fingerprint(doc),'retraced_removed':dropped})
    doc.saveas(root/'assembly.dxf')
    write(root/'template.json',style)
    csvfile(root/'bom.csv',[['序号','实体名称','组号','组名','X mm','Y mm','Z mm']]+
       [[i,n,group(n) if rd else i,GROUPS[group(n)-1][1] if rd else '实体',*[length(pair) for pair in b]] for i,(n,b) in enumerate(parts.items(),1)])
if __name__=='__main__':draw(Path(sys.argv[1]),sys.argv[2]=='rd',int(sys.argv[3]) if len(sys.argv)>3 else 0)
