from core import *
import ezdxf
def negative(root,rd):
    from verify import dimension_rows,fingerprint,verify_compat,edge
    proof=[]
    def expect(name,f):
        try:f()
        except ValueError as exc:proof.append([name,'已阻断',str(exc)[:180]])
        else:raise ValueError('漏检 '+name)
    a=cq.Solid.makeBox(10,10,10)
    def test(x):return clash({'A':a,'B':a.translate((x,0,0))})
    test(10);test(10.1)
    expect('平移至 0.1 mm 穿透',lambda:test(9.9))
    expect('实体完全包容',lambda:clash({'A':a,'B':cq.Solid.makeBox(1,1,1,(1,1,1))}))
    v=read(root/'views.json')
    scale=read(root/'template.json')['scale']
    expected=v['actual'] if rd else measurements({},v,False,scale)
    def original():return ezdxf.readfile(root/'assembly.dxf')
    sig=read(root/'profile.json')['fingerprint']
    for kind in ['DIMENSION','HATCH','LINE[layer=="OUTLINE"]']+(['LINE[layer=="HIDDEN"]','LINE[layer=="LEADER"]'] if rd else []):
        d=original();ms=d.modelspace()
        ms.delete_entity(ms.query(kind)[0])
        if kind=='DIMENSION':expect('漏标',lambda:dimension_rows(d,expected,scale))
        else:expect('删除 '+kind,lambda:demand(fingerprint(d)==sig,'投影记录不一致'))
    d=original()
    e=d.modelspace().query('DIMENSION')[0]
    e.dxf.defpoint3=e.dxf.defpoint3+ezdxf.math.Vec3(.002,.002,0)
    expect('尺寸点偏移',lambda:dimension_rows(d,expected,scale))
    compat=ezdxf.readfile(root/'assembly-lines.dxf')
    m=compat.modelspace();segs=m.query('LINE[layer=="HATCH"]')
    spans=[edge(e.dxf.start,e.dxf.end) for e in segs]
    m.delete_entity(segs[0])
    expect('兼容图少一根剖面线',lambda:verify_compat(compat,spans,original()))
    return proof
