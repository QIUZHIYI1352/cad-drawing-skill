from views import *
def gear_code(i):
    stage=P['stages'][i//2]
    return f"m{stage['m']:g}   z{stage['z'][i%2]}"
def gear_table():
    return [[label, f"{g['module']:g}", pair(g['teeth']), pair(g['pitch']),
             pair(P['stages'][i]['width']), f"{g['center']:g}"]
            for i,(label,g) in enumerate(zip(('高速级','低速级'),TRAIN['stages']))]
BOM=[
('下箱座及底脚','RD-01','HT250',1),('上箱盖','RD-02','HT250',1),
('输入轴 I','RD-03','45',1),('中间轴 II','RD-04','45',1),('输出轴 III','RD-05','45',1),
('高速小齿轮',gear_code(0),'40Cr',1),('高速大齿轮',gear_code(1),'45',1),
('低速小齿轮',gear_code(2),'40Cr',1),('低速大齿轮',gear_code(3),'45',1),
('深沟球轴承','6205   25×52×15','GCr15',2),('深沟球轴承','6207   35×72×17','GCr15',2),
('深沟球轴承','6210   50×90×20','GCr15',2),
('普通平键','A 8×7×32','45',1),('普通平键','A 12×8×28','45',1),
('普通平键','A 12×8×45','45',1),('普通平键','A 16×10×40','45',1),
('输入轴隔套组','RD-17','45',1),('中间轴隔套组','RD-18','45',1),('输出轴隔套组','RD-19','45',1),
('输入透盖','RD-20','HT200',1),('闷盖','按轴承座配套','HT200',4),('输出透盖','RD-22','HT200',1),
('骨架油封','25×37×9','NBR',1),('骨架油封','50×65×9','NBR',1),
('调整垫片组','按端盖配套','钢片',6),('端盖螺钉','M5×25','8.8 级',36),
('合箱螺栓组件','M10','8.8 级',10),('定位销','Ø6','45',2),
('检查孔盖及垫片','RD-29','组合件',1),('通气器','M14×1.5','组合件',1),
('放油螺塞及垫圈','M16×1.5','组合件',1),('油位视镜','Ø36','组合件',1),
('检查孔盖螺钉','M6×20','8.8 级',4)]
def grid(xs,top,h,rows,sz='small',group='row'):
    bottom=top-len(rows)*h
    for x in xs:line(x,bottom,x,top,'TITLE')
    for i in range(len(rows)+1):line(xs[0],top-h*i,xs[-1],top-h*i,'TITLE')
    for i,row in enumerate(rows):
        for j,(a,b,v) in enumerate(zip(xs,xs[1:],row)):
            text((a+b)/2,top-h*(i+.5),v,sz,True,'TITLE',group+str(i)+'-'+str(j))
def tables():
    line(689,10,689,412,'FRAME')
    line(937,76,937,412,'FRAME')
    line(689,76,1179,76,'FRAME')
    grid([937,959,1036,1105,1132,1179],412,336/34,
         [['序号','零件名称','图号或规格','数量','材料 / 等级']]+
         [[i+1,n,code,q,m] for i,(n,code,m,q) in reversed(list(enumerate(BOM)))],group='bom')
    grid([689,727,758,794,844,892,937],273,11,
          [['传动级','模数','齿数','分度圆直径','齿宽','中心距'],
           *gear_table()],group='train')
    grid([689,734,793,857,937],234,10.5,
          [['轴系','轴承内圈 / 轴颈','轴承座孔','轮毂孔 / 轴座'],
           ['输入轴','Ø25 k6','Ø52 H7','Ø30 H7/k6'],
           ['中间轴','Ø35 k6','Ø72 H7','2 × Ø40 H7/k6'],
           ['输出轴','Ø50 k6','Ø90 H7','Ø55 H7/k6']],group='fits')
    text(701,180,'装配技术要求','heading',False)
    notes=['1.  装配前清洗箱体、油道与零件，去除毛刺及型砂，核对配合尺寸。','2.  以两定位销对正剖分面。合箱螺栓分次对角拧紧，合箱后检查轴承座孔。','3.  轴承压装力须作用在配合套圈上。按实测间隙选配调整垫片，留出热伸长余量。','4.  检查齿侧间隙、齿面接触斑点及轴向定位。手动盘车，转动应平稳、无卡滞。','5.  油封唇口朝向箱内。静止油面以视镜中心为示意基准，试运转前复核浸油深度。','6.  选定油品后再试车。检查温升、噪声、振动及各密封面，记录实测结果。']
    for i,v in enumerate(notes):text(701,165-11.5*i,v,'small',False)
    text(701,88,'设计示例    配合与材料为拟选值，待复核载荷和寿命后定版。','text',False)
    for x in (834,971,1105):line(x,10,x,76,'TITLE')
    for y in (32,54):line(689,y,971,y,'TITLE');line(1105,y,1179,y,'TITLE')
    for x in (733,878):line(x,10,x,76,'TITLE')
    for x,title,value,y in [(689,'传动型式','两级外啮合直齿',65),(689,'总传动比','i = '+TRAIN['ratio'],43),(689,'压力角','20°',21),
                            (834,'图样类别','装配设计示例',65),(834,'投影方法','第一角法',43),(834,'尺寸单位','mm',21)]:
        text(x+22,y,title,'text');text(x+92,y,value,'text')
    text(1038,57,'展开式二级减速器','title')
    text(1038,37,'装  配  图','heading')
    text(1038,20,'RD-012     /     REV. '+P['revision'],'text')
    for y,v in [(65,'比例   1∶1'),(43,'图幅   A0'),(21,'第 1 张    共 1 张')]:text(1142,y,v)
def detail():
    # Enlarged outboard shoulder, bearing and seal in radial section.
    text(701,400,'C    输出轴端部放大','heading',False)
    text(898,400,'3∶1','heading')
    with space('detail',(520,215),3):
        r=25;R=45
        rect(69,45,94,57,'OUTLINE','lid')
        rect(94,45,95,57,'DETAIL','gasket')
        rect(67,25,71,31,'DETAIL','sleeve')
        for pts,k in [([(71,25.8),(71.8,25),(90.2,25),(91,25.8),(91,30.8),(85.96,30.8),(81,28.7),(76.04,30.8),(71,30.8)],'inner'),
                      ([(71,44.2),(71.8,45),(90.2,45),(91,44.2),(91,39.2),(85.96,39.2),(81,41.3),(76.04,39.2),(71,39.2)],'outer')]:
            sign=1 if k=='inner' else -1
            pts=pts[:5]+[(a,r) for r,a in groove(35,81,5.84,sign)][::-1]+pts[8:]
            section(pts,k)
        circle(81,35,5.84,'OUTLINE','ball')
        axis(81,35,7.4)
        for x in (74.3,87.7):rect(x-.475,33.75,x+.475,36.25,'DETAIL')
        section([(91,42),(91,45),(95,45),(95,57),(105,57),(105,45),(107,43),(111,43),(112,42),(112,32.5),(102,32.5),(102,26),(98,26),(98,42)],'cap')
        section([(102,25.5),(104,25.5),(106,28),(108,28),(109,25),(111,25.5),(111,32.5),(102,32.5)],'seal')
        circle(104,27.5,1,'DETAIL')
        path([(60,29),(66,29),(67,28),(67,25),(121,25)])
        path([(60,29),(60.7,26),(59.5,23),(60,21),(121,21),(120.2,23),(121,25)],'DETAIL')
        line(76,51,110,51,'AXIS')
        for y in (48.5,53.5):line(80,y,105,y,'HIDDEN')
        path([(80,48.5),(78.5,51),(80,53.5)],'HIDDEN')
        rect(105,47,110,55,'DETAIL')
        for y in (49,53):line(105,y,110,y,'DETAIL')
        dim('seal-od-radial',112,25,112,32.5,(119,0),90)
        dim('cap-flange',95,57,105,57,(0,61))
    text(702,316,'轴肩','small',False)
    text(888,347,'油封','text')
    path([(845,303),(872,337),(888,337)],'LEADER')
    text(910,368,'M5','text')
    path([(849,368),(902,368)],'LEADER')
def draw():
    rect(*style['frame'],'FRAME')
    with space('front'):front()
    with space('plan'):plana()
    with space('side'):side()
    text(49,814,'主视图','heading',False)
    text(742,814,'B－B    输出轴纵剖视图','heading',False)
    text(48,395,'水平全剖视图','heading',False)
    text(772,488,'静油面','text')
    path([(755,495),(793,495),(865,518)],'LEADER')
    circle(1016,652,31,'LEADER')
    path([(1040,672),(1068,707),(1085,707)],'LEADER')
    text(1078,714,'C','heading')
    detail();tables();emit()
    doc.set_modelspace_vport(height=841,center=(594.5,420.5))
    return doc
