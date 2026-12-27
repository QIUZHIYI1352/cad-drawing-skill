"""RD012 gear families. Keep the shaft locations and recompute both stages."""
from fractions import Fraction
from math import cos, sin, radians, pi, sqrt
from pathlib import Path
import json

ASSETS = Path(__file__).resolve().parents[2]/'assets'
PROFILES = {(20,80,24,72): 'C1', (25,75,24,72): 'C2', (25,75,27,69): 'C3'}
_active = None

def configure(teeth=None):
    global _active
    p=json.loads((ASSETS/'RD012.json').read_text())
    z=tuple(teeth) if teeth is not None else tuple(z for s in p['stages'] for z in s['z'])
    if len(z)!=4 or any(type(t) is not int or t<18 for t in z):
        raise ValueError('两级外啮合直齿轮需要四个整数齿数，当前模板每轮至少 18 齿')
    for i,s in enumerate(p['stages']):
        s['z']=list(z[2*i:2*i+2])
        if sum(s['z'])*s['m']/2 != (125,168)[i]:
            raise ValueError('改变了箱体中心距，需要重新设计轴位与视图')
    if z not in PROFILES:
        raise ValueError(f'此齿数组合尚无审阅过的出图版本，可用组合 {list(PROFILES)}')
    if _active and _active['revision']!=PROFILES[z]:
        raise RuntimeError('每个变型使用独立进程，避免跨任务图层和绘图状态污染')
    p['revision']=PROFILES[z]
    _active=p
    return p

def current():
    return _active or configure()

def analyse(p):
    """Unshifted cylindrical spur gears, standard full-depth addendum."""
    phi=radians(p['pressure'])
    total=Fraction(1)
    results=[]
    for i,stage in enumerate(p['stages']):
        z1,z2=stage['z']
        m=stage['m']
        a=m*(z1+z2)/2
        ratio=Fraction(z2,z1)
        total*=ratio
        pitch=[m*z for z in (z1,z2)]
        tip=[d+2*m for d in pitch]
        root=[d-2.5*m for d in pitch]
        base=[d*cos(phi) for d in pitch]
        path=sum(sqrt(t*t-b*b)/2 for t,b in zip(tip,base))-a*sin(phi)
        contact=path/(pi*m*cos(phi))
        # Check the actual key seat and the rim behind the web.
        bore=p['gear_seats'][2*i]
        key_height=p['keys'][2*i][1]
        if root[0]/2 <= bore/2+key_height/2 or root[1]/2 <= (83.5,104.5)[i]:
            raise ValueError('齿根与键槽或轮缘相交')
        if contact<=1:
            raise ValueError('理论端面重合度不足')
        results.append(dict(teeth=[z1,z2],module=m,center=a,ratio=str(ratio),pitch=pitch,
                            base=base,tip=tip,root=root,contact=contact,clearance=.25*m))
    return dict(ratio=str(total),decimal=float(total),stages=results)

def pair(values):
    return ' / '.join(f'{v:g}' for v in values)
