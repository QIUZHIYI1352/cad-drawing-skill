"""RD-012 screening: ideal rigid spur drive, two-plane beam FEM and rolling fatigue."""
from core import *
from sweep import shaft_steps
from mechanism import ASSETS,solve
import numpy as np
from scipy.linalg import solve as linear_solve

def valid(cfg):
    ref=read(ASSETS/'load-case.json')
    demand(set(cfg)==set(ref) and isinstance(cfg['source'],str) and cfg['source'].strip(),'载荷配置字段或来源缺失')
    demand(set(cfg['dynamic_N'])==set(ref['dynamic_N']),'轴承动载荷代号不全')
    for n,v in [*cfg.items(),*cfg['dynamic_N'].items()]:
        if n not in ('source','dynamic_N'):
            demand(type(v) in (float,int) and math.isfinite(v) and v>0,'输入应为有限正值 '+n)
    demand(cfg['poisson']<.5 and cfg['ultimate_MPa']>=cfg['yield_MPa'] and
           min(cfg[k] for k in ['service','bend_factor','torsion_factor'])>=1,'材料或系数无效')

def beam(sections,support,loads,E):
    """N, mm. Each node has transverse displacement and slope in two uncoupled planes."""
    ys=sorted({v for a,b,d in sections for v in (a,b)}|set(support)|set(loads))
    n=len(ys);K=np.zeros((n*2,n*2));F=np.zeros((n*2,2));members=[]
    for j,(a,b) in enumerate(zip(ys,ys[1:])):
        h=b-a
        dia=next(d for u,v,d in sections if u<=a and b<=v)
        mat=E*math.pi*dia**4/(64*h**3)*np.array([[12,6*h,-12,6*h],[6*h,4*h*h,-6*h,2*h*h],
                  [-12,-6*h,12,-6*h],[6*h,2*h*h,-6*h,4*h*h]])
        K[2*j:2*j+4,2*j:2*j+4]+=mat
        members.append((a,b,dia,mat))
    for y,f in loads.items():F[ys.index(y)*2]=f
    fixed=[2*ys.index(y) for y in support]
    free=np.delete(np.arange(n*2),fixed)
    D=np.zeros_like(F)
    D[free]=linear_solve(K[np.ix_(free,free)],F[free],assume_a='pos')
    reaction=(K@D-F)[fixed]
    # Independent rigid equilibrium about the two bearing center planes
    ref=np.array([sum((s-y)*np.array(f)/(s-r) for y,f in loads.items())*-1
                  for r,s in (support,support[::-1])])
    balance=np.max(abs(reaction-ref))
    demand(balance<1e-5,'支反力与静力平衡不符')
    points=[]
    for j,(a,b,dia,mat) in enumerate(members):
        h=b-a
        local=D[2*j:2*j+4];q=mat@local
        # cubic Hermite interpolant. Find extrema of squared two-plane deflection.
        u,s,v,t=local
        coef=np.array([u,h*s,3*(v-u)-h*(2*s+t),2*(u-v)+h*(s+t)])
        poly=sum(np.convolve(c,c) for c in coef.T)
        roots=np.polynomial.polynomial.polyroots(np.polynomial.polynomial.polyder(poly))
        samples=sorted(set(np.linspace(0,1,17))|{float(k.real) for k in roots if abs(k.imag)<1e-9 and 0<k.real<1})
        for f in samples:
            y=a+h*f;w=np.array([1,f,f*f,f**3])@coef
            moment=np.linalg.norm((1-f)*q[1]-f*q[3])
            points.append([float(y),dia,float(w[0]),float(w[1]),float(np.linalg.norm(w)),float(moment),.5*(a+b)])
    return points,reaction,float(balance)

def compute(p,study,sections,cfg):
    valid(cfg)
    E=cfg['E_MPa'];alpha=math.radians(p['pressure'])
    demand(p['pressure']==20,'Lewis 系数仅适用于本模板 20° 标准直齿')
    rpm=list(map(abs,study['rpm']))
    torque=[cfg['power_kW']*cfg['service']*60e6/(math.tau*n) for n in rpm]
    loads=[{}, {}, {}];meshes=[]
    for i,g in enumerate(p['stages']):
        z1,z2=g['z'];m=g['m'];w=min(g['width'])
        r1,r2=m*z1/2,m*z2/2
        ft=torque[i]/r1;fr=ft*math.tan(alpha)
        demand(abs(ft*r2-torque[i+1])<1e-5,'扭矩传递不平衡')
        loads[i][g['y']]=[-fr,(-1)**(i+1)*ft]
        loads[i+1][g['y']]=[fr,(-1)**i*ft]
        lewis=[ft/(w*m*math.pi*(.154-.912/z)) for z in (z1,z2)]
        Req=math.sin(alpha)*r1*r2/(r1+r2)
        Eeq=E/(2*(1-cfg['poisson']**2))
        pressure=math.sqrt(ft/math.cos(alpha)*Eeq/(math.pi*w*Req))
        meshes.append(dict(Ft_N=ft,Fr_N=fr,root_MPa=lewis,contact_MPa=pressure))
    results=[];bearings=[];checks=[];lines=[]
    def gate(name,value,limit,lower=True):
        demand(math.isfinite(value),'校核值非有限 '+name)
        ok=value>=limit if lower else value<=limit
        checks.append([name,float(value),'>=' if lower else '<=',limit,'通过' if ok else '失败'])
    for i,g in enumerate(meshes):
        gate('第%d级 Lewis 弯曲 MPa'%(i+1),max(g['root_MPa']),cfg['lewis_limit_MPa'],False)
        gate('第%d级 节点赫兹压强 MPa'%(i+1),g['contact_MPa'],cfg['hertz_limit_MPa'],False)
    for i,ds in enumerate(sections):
        sup=[-p['bearing_y'],p['bearing_y']]
        points,react,err=beam(ds,sup,loads[i],E)
        tx=[p['stages'][0]['y'],p['stages'][1]['y']]
        start,end=[(tx[0],p['ends'][0][1]),tuple(tx),(p['ends'][2][0],tx[1])][i]
        rows=[]
        for y,d,ux,uz,w,moment,mid in points:
            tau=cfg['torsion_factor']*16*torque[i]/(math.pi*d**3) if start<=mid<=end else 0.
            sig=cfg['bend_factor']*32*moment/(math.pi*d**3)
            vm=math.hypot(sig,math.sqrt(3)*tau)
            usage=sig/cfg['endurance_MPa']+math.sqrt(3)*tau/cfg['ultimate_MPa']
            rows.append([y,d,ux,uz,w,moment/1000,sig,tau,vm,usage])
            lines.append([i+1,*rows[-1]])
        stress=max(rows,key=lambda r:r[8]);fat=max(rows,key=lambda r:r[9])
        delta=max((r for r in rows if sup[0]<=r[0]<=sup[1]),key=lambda r:r[4])
        result=dict(axis=i+1,design_torque_Nm=torque[i]/1000,loads=loads[i],balance_N=err,
            bending_Nm=max(r[5] for r in rows),vm_MPa=stress[8],critical_y=stress[0],critical_d=stress[1],
            safety_yield=cfg['yield_MPa']/stress[8],safety_goodman=1/fat[9],fatigue_y=fat[0],
            span_deflection_mm=delta[4],span_peak_y=delta[0],whole_deflection_mm=max(r[4] for r in rows))
        results.append(result)
        gate(f'轴{i+1} 屈服安全系数',result['safety_yield'],cfg['yield_min'])
        gate(f'轴{i+1} Goodman 安全系数',result['safety_goodman'],cfg['goodman_min'])
        gate(f'轴{i+1} 跨内挠度 mm',delta[4],cfg['max_span_deflection_mm'],False)
        for j,vec in enumerate(react):
            P=float(np.linalg.norm(vec));code=p['bearing_codes'][i];C=cfg['dynamic_N'][code]
            demand(P>1e-7,'轴承载荷为零')
            life=1e6/(60*rpm[i])*(C/P)**3
            bearings.append(dict(axis=i+1,code=code,y=sup[j],Rx=float(vec[0]),Rz=float(vec[1]),P_N=P,C_N=C,L10h=life))
            gate(f'轴{i+1} '+('前' if j==0 else '后')+'轴承 L10h',life,cfg['L10h_min'])
    return dict(shafts=results,bearings=bearings,meshes=meshes,checks=checks,sections=sections),lines

def guard(data):
    bad=[n for n,v,o,lim,state in data['checks'] if state!='通过']
    demand(not bad,'工况超过设定限值 '+str(bad))

def evaluate(root,p,study,items):
    x=solve(p)['datums']
    ds=[shaft_steps(items['shaft'+str(i+1)],x[i]) for i in range(3)]
    cfg=read(root/'load-case.json')
    result,lines=compute(p,study,ds,cfg)
    write(root/'strength.json',result)
    csvfile(root/'beam.csv',[['轴','Y mm','直径 mm','X 挠度 mm','Z 挠度 mm','合挠度 mm','弯矩 N·m','弯曲 MPa','扭剪 MPa','von Mises MPa','Goodman 利用率'],*lines])
    csvfile(root/'load-checks.csv',[['项目','计算值','关系','示例限值','判定'],*result['checks']])
    csvfile(root/'bearings.csv',[list(result['bearings'][0])]+[list(r.values()) for r in result['bearings']])
    guard(result)
    return result
