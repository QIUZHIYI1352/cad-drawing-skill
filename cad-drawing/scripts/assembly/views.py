from sections import *
def cap(x,od,i):
    r=od/2
    for a in [r+12,r-2]:circle(x,0,a)
    circle(x,0,r+6,'AXIS')
    if i==2:
        for a in [32.5,25,5]:circle(x,0,a)
        arc(x,0,6,20,290)
        rect(x-7,20,x+7,25,'HIDDEN')
    else:
        circle(x,0,r-3,'HIDDEN')
    for j in range(6):
        u,v=(r+6)*cos(j*pi/3+pi/6),(r+6)*sin(j*pi/3+pi/6)
        bolt(x+u,v,4.8)
    axis(x,0,r+19)
def front():
    rect(-93,-171,483,-153)
    for x in P['mount_x']:
        for h in [-8.5,8.5]:line(x+h,-171,x+h,-153,'HIDDEN')
        line(x,-176,x,-148,'AXIS')
    for x in (L,R):line(x,-153,x,-15)
    for x in (60,205,388):
        path([(x-7,-153),(x-5,-150),(x-5,-18),(x-8,-15)])
        path([(x+7,-153),(x+5,-150),(x+5,-18),(x+8,-15)])
        line(x-5,-124,x+5,-124,'DETAIL')
    for x in (L,R):line(x,15,x,T-25)
    # Upper cover webs and machined seats above split.
    for x in (60,205,388):
        path([(x-9,15),(x-6,23),(x-4,65),(x+4,65),(x+6,23),(x+9,15)],'DETAIL')
        line(x-5,54,x+5,54,'DETAIL')
    for x in P['flange_x']:
        path([(x-13,-15),(x-11,-27),(x+11,-27),(x+13,-15)],'DETAIL')
    # Local sump breakout and visible arcs of the immersed wheel.
    section([(225,-149),(227,-153),(224,-158),(226,-163),(221,-171),(360,-171),
        (357,-163),(361,-157),(358,-149)],'case','DETAIL')
    path([(225,-149),(218,-136),(222,-124),(214,-115),(219,-97),(231,-91),
        (250,-85),(266,-92),(281,-88),(309,-85),(326,-90),(349,-85),
        (375,-95),(372,-114),(365,-125),(370,-140),(358,-149)],'DETAIL')
    # Clip each arc at the local break boundary.
    boundary=[(225,-149),(218,-136),(222,-124),(214,-115),(219,-97),(231,-91),
        (250,-85),(266,-92),(281,-88),(309,-85),(326,-90),(349,-85),
        (375,-95),(372,-114),(365,-125),(370,-140),(358,-149)]
    for radius,layer in [(G[3][4],'OUTLINE'),(G[3][3],'PITCH'),(G[3][5],'DETAIL'),(103,'OUTLINE')]:
        angles=[]
        for (x,y),(u,v) in zip(boundary,boundary[1:]):
            a,b=u-x,v-y
            z=a*a+b*b;q=(x-293)*a+y*b
            disc=q*q-z*((x-293)**2+y*y-radius**2)
            if disc>=0:
                for sign in [-1,1]:
                    t=(-q+sign*sqrt(disc))/z
                    if 0<=t<=1:angles.append(degrees(atan2(y+t*b,x+t*a-293))%360)
        if len(angles)!=2:raise ValueError('局部剖视边界无法裁切齿轮')
        arc(293,0,radius,*sorted(angles),layer)
    line(293,-90,293,-140,'AXIS')
    line(225,-94,372.4,-94,'OIL')
    for x in (243,271,315,348):
        for i in range(3):line(x-4+i,-141-1.5*i,x+4-i,-141-1.5*i,'OIL')
    for x,aa in [(L+25,90),(R-25,0)]:arc(x,T-25,25,aa,aa+90,'OUTLINE')
    for x in (L+14,R-14):
        line(x,-149,x,-15,'HIDDEN')
        line(x,15,x,T-25,'HIDDEN')
    for x,a in [(L+25,90),(R-25,0)]:arc(x,T-25,11,a,a+90,'HIDDEN')
    line(L+25,T-14,69,T-14,'HIDDEN')
    line(322,T-14,R-25,T-14,'HIDDEN')
    line(L+25,T,R-25,T)
    # Broken-out inspection port with gasket, sectioned lid, vent and retaining screws.
    for a,b in [(69,140),(240,322)]:
        rect(a,143,b,157,'OUTLINE','lid')
    for a,b in [(119,140),(240,261)]:rect(a,157,b,158,'DETAIL','gasket')
    for a,b in [(119,183),(197,261)]:rect(a,158,b,164,'OUTLINE','plate')
    for x in (129,251):
        hexside(x,164,5.5,4.5)
        line(x,145,x,172,'AXIS')
        for q in (-1,1):line(x+q*3,150,x+q*3,164,'HIDDEN')
    for q in [-1,1]:
        x=190
        section([(x+q*3,153),(x+q*7,153),(x+q*7,164),(x+q*10,164),
                 (x+q*10,171),(x+q*5,171),(x+q*5,175),(x+q*3,175)],'cap')
        rect(x+q*9,173,x+q*12,177,'OUTLINE','plate')
    rect(178,177,202,179,'OUTLINE','plate')
    line(190,149,190,185,'AXIS')
    path([(69,143),(66,139),(72,136),(67,132),(90,128),(130,131),(143,125),
          (186,128),(235,121),(255,127),(297,125),(320,133),(318,138),(322,143)],'DETAIL')
    # Service window and oil level.
    circle(15,-94,18);circle(15,-94,14,'DETAIL');circle(15,-94,11,'DETAIL')
    oil(4,-94,26)
    axis(15,-94,21)
    bolt(416,-129,12);circle(416,-129,14,'DETAIL');axis(416,-129,18)
    for x in X:line(x,-60 if x==293 else -50,x,64,'AXIS')
    for s in [-1,1]:
        edge=L-10
        for x,(od,bw) in zip(X,P['bearings']):
            rad=od/2+12.5
            dx=sqrt(rad**2-15**2)
            line(edge,s*15,x-dx,s*15)
            edge=x+dx
        line(edge,s*15,R+10,s*15)
    for x in (L-10,R+10):line(x,-15,x,15)
    edge=L-10
    for i,(x,(od,bw)) in enumerate(zip(X,P['bearings'])):
        r=od/2+12.5
        line(edge,0,x-r,0,'DETAIL')
        edge=x+r
        cap(x,od,i)
        ang=degrees(asin(15/r))
        for a in [0,180]:arc(x,0,r,a-ang,a+ang)
    line(edge,0,R+10,0,'DETAIL')
    for x in P['flange_x']:
        rect(x-10,15,x+10,17,'DETAIL')
        hexside(x,17,9,6)
        for k in [-5,5]:line(x+k,-12,x+k,15,'HIDDEN')
        line(x,-18,x,27,'AXIS')
    # Bolt-on feet and dimensions. Extension lines at midshaft share one line.
    dim('a1',X[0],65,X[1],65,(0,91),label='<>±0.03')
    dim('a2',X[1],65,X[2],65,(0,91),chain=True,label='<>±0.04')
    dim('mount-x',-78,-176,468,-176,(0,-186))
    dim('length',-93,-171,483,-171,(0,-199))
    dim('height',483,-171,202,179,(511,0),90)
    dim('axis-z',-93,-171,-75,0,(-114,0),90)
    dim('case-x',L,134,R,134,(0,193))
    for x in (-91,490):
        text(x,12,'A','heading')
        line(x-6,0,x+6,0,'CUT');line(x,0,x,-13,'CUT')
        path([(x-1.8,-8),(x,-13),(x+1.8,-8)],'CUT')
    for x,v in zip([a-7 for a in X],['I','II','III']):text(x,73,v,'heading')
    # Component references outside the housing.
    for spec in [(1,-41,-84,-87,-110),(2,-37,102,-89,116),(21,-12,-14,-90,-27),
        (26,0,-32,-87,-63),(27,-56,20,-90,47),(29,154,161,107,208),
        (30,195,168,217,208),(33,251,166,265,208),(31,417,-130,490,-101),
        (32,11,-87,-87,-137),(22,330,-21,484,-54)]:leader(*spec)
def side():
    # Section B-B along output shaft. +Y projects to the left.
    rect(-112,-171,112,-153,'OUTLINE','case')
    rect(-94,-153,94,-149,'OUTLINE','case')
    for q in [-1,1]:
        def slab(a,b,c,d,k):rect(q*a,b,q*c,d,'OUTLINE',k)
        slab(69,-149,94,-45,'case')
        slab(69,45,94,132,'lid')
        # Tangential representation of rounded upper corners.
        pts=[(q*94,132)]+[(q*(69+25*cos(t*pi/16)),132+25*sin(t*pi/16)) for t in range(1,9)]
        pts+=[(q*69,143),(q*69,132)]
        section(pts,'lid')

        for j in [-1,1]:line(q*82+j*8.5,-171,q*82+j*8.5,-153,'HIDDEN')
        line(q*82,-176,q*82,-150,'AXIS')
    rect(-69,143,69,157,'OUTLINE','lid')
    rect(-55,157,55,164,'DETAIL')
    rect(-12,164,12,179,'DETAIL')
    line(0,161,0,183,'AXIS')
    group=Axial(2,True)
    group.shaft();group.bearing(-1);group.bearing(1);group.cap(1);group.cap(-1);group.gear(3)
    oil(-68,-94,68)
    for x in [-60,-48,11,25,37,49,61]:
        for i in [0,1,2]:line(x-3,-98-i*3,x+3,-98-i*3,'OIL')
    dim('mount-y',-82,-176,82,-176,(0,-186))
    dim('base-y',-112,-171,112,-171,(0,-196))
    dim('body-y',-94,132,94,132,(0,193))
    dim('shaft-out',112,-33,190,-25,(0,-65))
    dim('out-d',190,-25,190,25,(212,0),90,label='Ø<>k6')
    dim('gear4-width',-51,G[3][4],-3,G[3][4],(0,136))
    dim('floor',112,-171,94,-153,(141,0),90)
    dim('oil-level',112,-171,69,-94,(162,0),90)
    for spec in [(5,160,6,192,60),(9,-26,113,-148,120),(12,-81,35,-154,71),
                 (19,-61,28,-158,44),(24,107,29,168,63),(25,-94.5,-52,-165,-109),
                 (16,-29,27,-175,-65)]:leader(*spec)
def plana():
    plan()
    dim('reach',318,-190,12.5,174,(518,0),90)
    dim('in-d',-12.5,174,12.5,174,(0,184),label='Ø<>k6')
    dim('shaft-in',-25,112,-12.5,174,(-56,0),90)
    dim('in-key',-4,123,-4,166,(-37,0),90)
    dim('out-key',300,-182,300,-122,(334,0),90)
    dim('slot-out',286,-182,300,-182,(0,-201))
    dim('bearing-span',-26,-81,-26,81,(-112,0),90)
    dim('gear1-width',-G[0][4],-51,-G[0][4],-13,(-39,0),90)
    dim('gear2-width',X[1]+G[1][4],-49,X[1]+G[1][4],-15,(244,0),90)
    dim('gear3-width',X[1]-G[2][4],1,X[1]-G[2][4],53,(58,0),90)
    dim('stage-offset',419,-32,X[2]+G[3][4],27,(438,0),90)
    line(260,-32,423,-32,'AXIS')
    line(X[2]+G[3][4],27,430,27,'AXIS')
    for spec in [(3,-8,139,-25,158),(4,120,60,105,151),(6,-19,-44,-72,-140),
        (7,73,-32,53,-143),(8,91,34,73,152),(10,-20,-81,-43,-151),
        (11,153,81,187,152),(13,2,-34,7,-145),(14,126,-30,114,-156),
        (15,129,20,151,159),(17,-15,68,-30,131),(18,145,-64,163,-151),
        (20,30,101,46,147),(23,15,107,25,161),(28,367,104,394,149)]:
        leader(*spec)
    text(-80,162,'输入轴  I','text')
    text(363,-171,'输出轴  III','text')
    text(115,184,'中间轴  II','text')
    text(-84,-181,'4 × Ø17  通孔','text')
    path([(-78,-88),(-101,-126),(-101,-175),(-66,-175)],'LEADER')
    text(237,-183,'A－A','heading')
    # Section direction for the aligned side view.
    for y in (135,-188):
        line(270,y,280,y,'CUT')
        path([(276,y-1.6),(280,y),(276,y+1.6)],'CUT')
        text(264,y,'B','heading')
