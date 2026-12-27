from core import *
def check_model(root,items,views):
    p=read(root/'parameters.json')
    m=views['actual']
    centers=[sum(bounds(items['shaft'+i])[0])/2 for i in '123']
    checks=[]
    def check(n,want,got):
        demand(abs(want-got)<=EPS,n)
        checks.append([n,want,got,abs(want-got)])
    for i,g in enumerate(p['stages']):
        check('center'+str(i+1),g['m']*sum(g['z'])/2,centers[i+1]-centers[i])
        for j,z in enumerate(g['z']):
            k=str(1+2*i+j)
            gear=items['G'+k]
            tips=[e for e in gear.Edges() if e.geomType()=='CIRCLE' and abs(e.radius()-(z+2)*g['m']/2)<EPS]
            check('G'+k+' teeth',z,len(tips)/2)
            check('G'+k+' width',g['width'][j],m['width'+k])
            check('G'+k+' Y',g['y'],sum(bounds(gear)[1])/2)
            for e in tips:
                o=e.arcCenter()
                demand(math.hypot(o.x-centers[i+j],o.z)<EPS,'齿轮与轴不同心')
    for i,(x,y) in enumerate(p['locating_pins'],1):
        for a,q in enumerate([x,y]):check('pin'+str(i)+'xy'[a],q,sum(bounds(items['pin'+str(i)])[a])/2)
    for i,x in enumerate(p['mount_x']):
        for j,y in enumerate(p['mount_y']):
            tool=cq.Solid.makeCylinder(12.4,165,(x,y,-150))
            for name in ['cover','body']:
                demand(not common(items[name],tool).Solids(),'地脚孔上方被遮挡')
    for name,nom in [('overall-x',576),('overall-y',364),('overall-z',350),('axis-height',171),
        ('mount-x',546),('mount-y',164),('bearing-span',162),('gear-offset',59),
        ('input-d',25),('output-d',50),('input-length',62),('output-length',78),
        ('key-in',43),('key-out',60),('base-depth',224),('floor',18),('case-depth',188),('flange',30)]:
        check(name,nom,m[name])
    csvfile(root/'model-checks.csv',[['名称','设计','STEP 实测','绝对偏差'],*checks])
