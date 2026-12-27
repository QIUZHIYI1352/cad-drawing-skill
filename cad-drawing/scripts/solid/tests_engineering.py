from mechanism import *
from motion import read_profile,scan
import ezdxf

def injected(root,items):
    p=read(root/'parameters.json');cfg=read(root/'engineering.json')
    logs=[]
    def reject(label,fn,expected):
        try:fn()
        except ValueError as e:
            demand(expected in str(e),str(e))
            logs.append([label,'已阻断',str(e)[:160]])
        else:raise ValueError('漏检 '+label)
    reject('矛盾的中心距',lambda:solve(p,[('强制偏移',{1:1},126)]),'约束冲突')
    reject('滚动轴承偏移 0.002 mm',lambda:mates(p,items|{'inner1_rear':items['inner1_rear'].translate((.002,0,0))}),'同轴')
    reject('键长公差超限',lambda:chains(p,items,cfg|{'symmetric_mm':cfg['symmetric_mm']|{'key_length':7}}),'余量不足')
    reject('轴承错配',lambda:select(p|{'bearing_codes':['6206','6207','6210']}),'轴承内径')
    reject('未收录规格',lambda:lookup('key','A99x99x99'),'未收录')
    a,b=p['stages'][0]['z']
    pair=[read_profile(items['G1'],0),read_profile(items['G2'],125)]
    reject('从动轮错开半齿',lambda:scan(pair,a,b,125,720,1,math.pi/b),'交叠')
    d=ezdxf.readfile(root/'assembly.dxf');ms=d.modelspace()
    ms.delete_entity(next(e for e in ms.query('TEXT') if e.dxf.text=='批准'))
    reject('签审栏缺项',lambda:check_layout(d,read(root/'template.json')),'标题栏缺项')
    return logs

if __name__=='__main__':
    root=Path(sys.argv[1])
    print(check_layout(ezdxf.readfile(root/'assembly.dxf'),read(root/'template.json')))
    print(injected(root,load(root,True)))
