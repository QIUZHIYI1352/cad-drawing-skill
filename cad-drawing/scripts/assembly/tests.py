import ezdxf,sys,json
from pathlib import Path
if __name__=='__main__':
    from train import configure
    params=json.loads((Path(sys.argv[1])/'parameters.json').read_text())
    configure([n for stage in params['stages'] for n in stage['z']])
from audit import verify_fixed,verify_compat,meta,layout
def run(out):
    def original():return ezdxf.readfile(out/'RD012-C.dxf')
    base=original()
    _,strokes,_=verify_fixed(base)
    passed=[]
    def expect(what,func):
        try:func()
        except ValueError as err:
            passed.append(dict(test=what,result='已阻断',evidence=str(err)[:160]))
        else:raise ValueError('漏检 '+what)
    for desc,query in [
       ('擦除箱体轮廓','LINE[layer=="OUTLINE"]'),('移除隐藏线','LINE[layer=="HIDDEN"]'),
       ('删除原生剖面','HATCH'),('删除原生尺寸','DIMENSION'),('移除引线','LINE[layer=="LEADER"]')]:
        d=original();m=d.modelspace()
        m.delete_entity(m.query(query)[0])
        expect(desc,lambda:verify_fixed(d))
    for key in ['ball','bom1-1','id1']:
        d=original();m=d.modelspace();e=next(e for e in m if meta(e)[1]==key)
        if key=='ball':m.delete_entity(e)
        else:e.dxf.text='X'
        expect({'ball':'轴承缺球','bom1-1':'明细名称错误','id1':'序号不符'}[key],lambda:verify_fixed(d))
    d=ezdxf.readfile(out/'RD012-C-lines.dxf');m=d.modelspace()
    m.delete_entity(m.query('LINE[layer=="HATCH"]')[0])
    expect('兼容图漏一根剖面线',lambda:verify_compat(d,strokes,base))
    d=original();t=d.modelspace().query('TEXT')
    t[0].translate(*(t[1].dxf.align_point-t[0].dxf.align_point))
    expect('文字重叠',lambda:layout(d,out.parent/'cache'))
    for name,key in [('漏定位销','pin'),('轴承滚动体偏移','ball'),('错写齿数','train1-2'),
                     ('配合表漏项','fits1-1'),('错写传动比',None)]:
        d=original();m=d.modelspace()
        e=next(e for e in m if meta(e)[1]==key) if key else next(e for e in m.query('TEXT') if e.dxf.text.startswith('i ='))
        if key=='ball':e.translate(.002,0,0)
        elif key in ('pin','fits1-1'):m.delete_entity(e)
        else:e.dxf.text='i = 99' if not key else '22 / 78'
        expect(name,lambda:verify_fixed(d))
    from section_checks import section_coverage
    polygon=[(0,0),(8,0),(8,8),(6,8),(6,3),(2,3),(2,8),(0,8)]
    strokes=[((0,0),(8,0)),((0,2),(8,2)),((0,4),(2,4)),((6,4),(8,4)),((0,6),(2,6)),((6,6),(8,6))]
    section_coverage(polygon,strokes,0,2)
    expect('剖面跨过凹槽',lambda:section_coverage(polygon,strokes[:2]+[((0,4),(8,4))]+strokes[4:],0,2))
    expect('剖面缺一行',lambda:section_coverage(polygon,strokes[:-2],0,2))
    return passed
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),ensure_ascii=False,indent=1))
