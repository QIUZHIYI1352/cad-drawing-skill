"""A3 vector engineering review. Read computed results only, never retype values."""
from core import *
import pymupdf as pdf
from fontTools.ttLib import TTFont
from io import BytesIO
import os
def rgb(v):return tuple(q/255 for q in bytes.fromhex(v))
navy,blue,green,amber,muted,rule,pale,white=map(rgb,['102D43','225CAB','007A70','B55016','476479','C9D9DE','EFF5F6','FFFFFF'])
def report(root):
    data=read(root/'strength.json');cfg=read(root/'load-case.json')
    mech=read(root/'engineering-results.json');param=read(root/'parameters.json')
    sweep=read(root/'sweep.json')
    v=data['shafts'];br=data['bearings'];gears=data['meshes']
    series=list(csv.reader((root/'beam.csv').open(encoding='utf-8-sig')))[1:]
    stream=BytesIO()
    from fontTools import subset
    raw=TTFont(os.getenv("RD_FONT","/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),fontNumber=2)
    sub=subset.Subsetter(options=subset.Options(retain_gids=True))
    sub.populate(text=Path(__file__).read_text()+''.join(map(chr,range(32,127))))
    sub.subset(raw)
    raw.save(stream)
    buf=stream.getvalue();font=pdf.Font(fontbuffer=buf)
    doc=pdf.open();W,H=420*72/25.4,297*72/25.4
    l,r=51,W-51;span=r-l
    def fill(x,y,w,h,color):
        pg.draw_rect(pdf.Rect(x,y,x+w,y+h),color=None,fill=color)
    def line(x,y,u,z,col=rule,w=.7):
        pg.draw_line((x,y),(u,z),color=col,width=w)
    def txt(x,y,s,size=14,col=navy,limit=None,right=False):
        s=str(s)
        demand(all(font.has_glyph(ord(k)) for k in s),s)
        if limit:size=min(size,limit/font.text_length(s,fontsize=1))
        demand(size>=9,'报告字号过小 '+s)
        if right:x-=font.text_length(s,fontsize=size)
        demand(x>10 and x+font.text_length(s,fontsize=size)<W-9 and 10<y<H-12,'报告越界 '+s)
        pg.insert_text((x,y),s,fontsize=size,fontname='CN',color=col)
    def page(i,title,right):
        nonlocal pg
        pg=doc.new_page(width=W,height=H)
        pg.insert_font(fontname='CN',fontbuffer=buf)
        fill(l,38,7,48,green)
        txt(l+21,52,'RD-012   /   '+param['revision']+'     ·     展开式二级减速器',13,muted)
        txt(l+20,88,title,28);txt(r,82,right,16,green,535,True)
        line(l,108,r,108,navy,1.2)
        line(l,788,r,788)
        txt(l,812,'计算示例    /    供设计复核    ·    材料、额定载荷和限值待确认，未经签审不得用于投产',12,muted)
        txt(r,812,f'{i:02}    /    03',13,navy,None,True)
    def table(y,head,rows,widths,h=33):
        for k,row in enumerate([head,*rows]):
            fill(l,y,span,h,navy if k==0 else pale if k%2 else white)
            x=l
            for j,(a,b) in enumerate(zip(row,widths)):
                b=b*span/sum(widths)
                txt(x+10 if j==0 else x+b-10,y+h*.64,a,13,white if k==0 else navy,b-19,j>0)
                x+=b
            y+=h
        line(l,y,r,y)
    titles=['输入轴','中间轴','输出轴']
    def f(k):return f'{k:,.2f}'
    pg=None
    page(1,'三轴受力与弯曲变形',f"示例输入   {cfg['power_kW']:g} kW     /     {mech['rpm'][0]:g} r/min     /     工况系数 {cfg['service']:g}")
    peak=max(v,key=lambda s:s['span_deflection_mm'])
    weak=min(v,key=lambda s:s['safety_goodman'])
    txt(l,144,f"跨内挠度最大的是{titles[peak['axis']-1]}，峰值 {peak['span_deflection_mm']*1000:.2f} μm。{titles[weak['axis']-1]}的疲劳安全系数最低，为 {weak['safety_goodman']:.2f}。",18,navy,span)
    table(166,['轴系','转速 r/min','设计扭矩 N·m','最大弯矩 N·m','等效应力 MPa','屈服安全系数','疲劳安全系数','跨内挠度 μm'],
        [[titles[i],f(mech['rpm'][i]),f(s['design_torque_Nm']),f(s['bending_Nm']),f(s['vm_MPa']),f(s['safety_yield']),f(s['safety_goodman']),f(s['span_deflection_mm']*1000)] for i,s in enumerate(v)],[85,110,128,128,125,112,112,125])
    txt(l,337,'两支承之间的挠度曲线',18)
    txt(r,337,'横轴为轴向坐标 Y（mm）    /    纵轴为合挠度（μm）',13,muted,None,True)
    sy=param['bearing_y']
    ymax=math.ceil(peak['span_deflection_mm']*1000/4)*4
    for i,col in enumerate([blue,amber,green]):
        left=l+34+i*(span+20)/3;w=(span-40)/3-47
        txt(left,374,titles[i],16,col)
        txt(left+w,374,f"峰值 Y = {v[i]['span_peak_y']:.2f}",12,muted,None,True)
        xy=lambda y,dy:(left+(y+sy)*w/(2*sy),538-132*dy/ymax)
        for a in range(5):
            y=538-33*a;line(left,y,left+w,y)
            txt(left-7,y+4,f'{a*ymax/4:g}',11,muted,None,True)
        for a in [-sy,0,sy]:
            u,z=xy(a,0);txt(u-8,558,a,11,muted)
        points=[xy(float(row[1]),float(row[5])*1000) for row in series if int(row[0])==i+1 and -sy<=float(row[1])<=sy]
        pg.draw_polyline(points,color=col,width=2.4)
        u,z=xy(v[i]['span_peak_y'],v[i]['span_deflection_mm']*1000)
        pg.draw_circle((u,z),3.4,fill=col,color=col)
    txt(l,603,'计算边界',18)
    notes=[f"轴段直径由 STEP 圆柱面提取。轴承中心 Y = ±{sy} mm 作为简支点，两个横向平面分别用欧拉梁单元求解。图中不含悬臂段。",
           f"线弹性实心圆轴，E = {cfg['E_MPa']:g} MPa。弯曲与扭转应力系数分别为 {cfg['bend_factor']:g}、{cfg['torsion_factor']:g}。屈服、抗拉及修正疲劳极限分别假设为 {cfg['yield_MPa']:g}、{cfg['ultimate_MPa']:g}、{cfg['endurance_MPa']:g} MPa。",
           "等效应力按 von Mises 组合。旋转弯曲为全反复应力，扭矩为稳态均值，采用修正 Goodman 关系筛查。键槽、孔和圆角未做局部网格分析。",
           f"示例下限为屈服安全系数 {cfg['yield_min']:g}、疲劳安全系数 {cfg['goodman_min']:g}，跨内挠度上限 {cfg['max_span_deflection_mm']*1000:g} μm。两平面反力与独立静力平衡解的最大差为 {max(s['balance_N'] for s in v):.2e} N。"]
    for j,s in enumerate(notes):txt(l,636+34*j,s,14,muted,span)
    page(2,'齿轮受力与轴承寿命','标准直齿    /    无轴向力    /    传动效率按 100%')
    txt(l,145,'两级啮合力与齿面校核',18)
    table(161,['传动级','齿数','切向力 N','径向力 N','小轮齿根 MPa','大轮齿根 MPa','节点赫兹压强 MPa'],
          [[['高速级','低速级'][i],' / '.join(map(str,param['stages'][i]['z'])),f(s['Ft_N']),f(s['Fr_N']),*map(f,s['root_MPa']),f(s['contact_MPa'])] for i,s in enumerate(gears)],[106,116,123,123,130,130,178])
    txt(l,290,f"Lewis 简化弯曲与节圆节点线接触模型。取较窄齿宽、单齿对承载，假设齿根和接触压强限值分别为 {cfg['lewis_limit_MPa']:g}、{cfg['hertz_limit_MPa']:g} MPa。",14,muted,span)
    txt(l,341,'轴承支反力与基本额定寿命',18)
    txt(r,341,'前侧 Y 为负，后侧 Y 为正    /    载荷单位 N',13,muted,None,True)
    def label(b):return titles[b['axis']-1]+('前侧' if b['y']<0 else '后侧')
    table(363,['位置','代号','X 反力','Z 反力','等效动载荷 P','假设额定动载荷 C','L10h 小时'],
          [[label(b),b['code'],f(b['Rx']),f(b['Rz']),f(b['P_N']),f"{b['C_N']:,}",f"{b['L10h']:,.0f}"] for b in br],
          [134,92,118,120,160,172,145],34)
    minimum=min(br,key=lambda b:b['L10h'])
    fill(l,630,span,54,pale)
    txt(l+15,664,f"最低估算值    /    {label(minimum)}    {minimum['code']}      {minimum['L10h']:,.0f} h        ·        示例目标 {cfg['L10h_min']:,} h",17,green,span-30)
    txt(l,720,'球轴承按 L10h = 1,000,000 × (C/P)^3 / (60 × |n|) 计算，n 的单位为 r/min。C 为工况文件中的假设值，需用实际厂家数据替换。',14,muted,span)
    txt(l,753,'基本额定寿命对应一组同类轴承的 90% 可靠度。结果不含润滑、污染、温升、预紧和变载修正，不能用作整机寿命或更换周期。',14,muted,span)
    page(3,'回转包络与干涉筛查',f"实体 {sweep['entities']} 个    /    运动件 {sweep['moving']} 个    /    总计 {sweep['total']:,} 对")
    txt(l,145,f"涉及运动件的 {sweep['moving_pairs']:,} 对零件中，当前刚性模型未检出包络冲突。",18)
    explanation={'固定件':'沿用 STEP 初始位置的实体求交结果。','同组刚体':'同一轴系同步转动，或同一轴承内等间隔公转的球组，组内相对距离不变。',
                 '回转包络互检':'比较不同轴系的轴向区间与径向边界。球体用环形包络，轴用分段圆柱。',
                 '回转包络对固定件':'按固定件包围盒粗筛，对潜在重叠区域用实体布尔求交。',
                 '齿廓周期':'两只相互啮合的齿轮按齿数比联动，在一个齿距中逐相位检查外齿轮廓。'}
    table(169,['处理方式','零件对数','判断依据'],[[k,f"{sweep['methods'][k]:,}",explanation[k]] for k in explanation],[181,118,789],39)
    txt(l,446,'两级啮合的无载横截面检查',18)
    table(469,['传动级','采样位置数','最小距离 μm','最大帧间修正 μm','离散轮廓下界 μm'],
          [[['高速级','低速级'][i],g['samples'],f(1000*g['min_mm']),f(1000*g['displacement_bound_mm']),f(1000*g['polygon_lower_bound_mm'])] for i,g in enumerate(mech['meshes'])],[150,145,175,205,203],34)
    for j,s in enumerate(['相邻采样间距用两轮外缘到最近采样位的最大相对位移修正。仅针对离散刚性轮廓，结果不代表制造侧隙或受载接触。',
            '刚性检查假设固定轴心、理想轴承公转和无变形。应力计算单独进行，不会把梁的挠度直接叠加到啮合间距。',
            '密封、滚道和紧固件为简化结构。筛查不验证制造误差、冲击振动、装配顺序及热态工况。包络交叠需另作诊断。']):
        txt(l,617+37*j,s,14,muted,span)
    txt(l,751,'复核数据    /    sweep-pairs.csv    ·    mesh-clearance.csv    ·    beam.csv    ·    bearings.csv    ·    load-case.json',13,green,span)

    doc.save(root/'analysis.pdf',garbage=4,deflate=True)
    doc.close()
    with pdf.open(root/'analysis.pdf') as result:
        demand(len(result)==3 and all(len(page.get_text())>300 for page in result),'报告输出异常')
        result[0].get_pixmap().save(root/'analysis.png')
if __name__=='__main__':report(Path(sys.argv[1]))
