from pathlib import Path
import sys,ezdxf
from ezdxf.render.hatching import hatch_entity
def expand(out):
    doc=ezdxf.readfile(out/'assembly.dxf')
    ms=doc.modelspace()
    total=0
    for h in list(ms.query('HATCH')):
        n=0
        for a,b in hatch_entity(h,jiggle_origin=False):
            if (a-b).magnitude<1e-6:continue
            ms.add_line(a,b,dxfattribs={'layer':'HATCH'})
            n+=1
        assert n>0,h
        ms.delete_entity(h)
        total+=n
    doc.saveas(out/'assembly-lines.dxf')
    again=ezdxf.readfile(out/'assembly-lines.dxf')
    assert not again.audit().has_errors and len(again.modelspace().query('LINE[layer=="HATCH"]'))==total
    return total
if __name__=='__main__':print(expand(Path(sys.argv[1])))
