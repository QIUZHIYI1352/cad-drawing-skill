"""Grounded non-linear rigid-body mating, world frame STEP initial coordinates."""
from core import *
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

def vec(v):
    demand(isinstance(v,list) and len(v)==3 and all(type(t) in (float,int) and math.isfinite(t) for t in v),'坐标或向量无效')
    return np.array(v,dtype=float)
def unit(v):
    q=vec(v);m=np.linalg.norm(q)
    demand(m>1.e-10,'零方向')
    return q/m

def solve_poses(names,config):
    demand(set(config)=={'ground','constraints'} and config['ground'] in names,'缺少或未知固定体')
    moving=sorted(set(names)-{config['ground']})
    demand(moving and config['constraints'],'没有移动体或约束')
    cons=[]
    fields={'point':set(),'align':{'da','db'},'coaxial':{'da','db'},'plane':{'da','db','offset'}}
    for row in config['constraints']:
        mode=row.get('type');a,b=row['a'],row['b']
        demand(mode in fields and a!=b and a in names and b in names,'不支持的约束或实体名称')
        points={'pa','pb'} if mode!='align' else set()
        demand(set(row)==fields[mode]|{'a','b','type'}|points,'约束字段缺失或多余')
        u,v=(vec(row[k]) for k in ('pa','pb')) if points else (None,None)
        h,j=(unit(row[k]) for k in ('da','db')) if mode!='point' else (None,None)
        gap=row.get('offset',0)
        demand(type(gap) in (int,float) and math.isfinite(gap),'面距离无效')
        cons.append((mode,a,b,u,v,h,j,gap))
    def poses(q):
        R=Rotation.from_rotvec(q.reshape(-1,6)[:,3:]).as_matrix()
        return {config['ground']:(np.eye(3),np.zeros(3))}|{n:(r,w[:3]) for n,r,w in zip(moving,R,q.reshape(-1,6))}
    def error(q):
        f=poses(q);r=[]
        for mode,a,b,u,v,h,j,gap in cons:
            A,x=f[a];B,y=f[b]
            if mode!='align':d=(A@u+x)-(B@v+y)
            if mode=='point':r.extend(d);continue
            z=A@h;w=B@j
            r.extend((z-w)*100)
            if mode=='coaxial':r.extend(d-(d@w)*w)
            if mode=='plane':r.append(d@w-gap)
        return np.array(r)
    dof=6*len(moving)
    fit=least_squares(error,np.zeros(dof),jac='3-point',x_scale='jac',ftol=1e-13,xtol=1e-13,gtol=1e-13,max_nfev=800)
    residual=float(np.max(abs(fit.fun)))
    demand(fit.success and residual<1e-6,'约束冲突或未收敛，最大加权残差 '+str(residual))
    sv=np.linalg.svd(fit.jac,compute_uv=False)
    rank=int(np.sum(sv>sv[0]*1.e-8))
    demand(rank==dof,'欠约束或局部奇异，剩余自由度 '+str(dof-rank))
    out=poses(fit.x)
    result=dict(dof=dof,rank=rank,max_weighted_error=residual,iterations=fit.nfev,
       matrices={n:np.vstack((np.column_stack((r,t)),[0,0,0,1])).tolist() for n,(r,t) in out.items()})
    return result

def move(s,transform):
    matrix=np.array(transform)
    axis=Rotation.from_matrix(matrix[:3,:3]).as_rotvec()
    angle=np.linalg.norm(axis)
    if angle>1e-13:s=s.rotate((0,0,0),tuple(axis/angle),math.degrees(angle))
    return s.translate(tuple(matrix[:3,3]))

def place(root,path):
    original=load(root,False)
    data=read(path)
    fit=solve_poses(list(original),data)
    write(root/'mates-input.json',data)
    write(root/'poses.json',fit)
    (root/'model.step').rename(root/'unplaced.step')
    assembly=cq.Assembly(name='Solved')
    expected={}
    for n,s in original.items():
        shape=move(s,fit['matrices'][n])
        expected[n]=shape
        assembly.add(shape,name=n[4:])
    assembly.export(str(root/'model.step'))
    got=load(root,False)
    demand(list(got)==list(expected),'输出实体顺序或标识不符')
    for n,s in expected.items():
        demand(np.max(np.abs(np.array(bounds(s))-bounds(got[n])))<=EPS and abs(s.Volume()-got[n].Volume())<max(.01,s.Volume()*1e-6),'变换后回读不符 '+n)
    return fit
