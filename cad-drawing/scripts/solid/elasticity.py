"""Linear isotropic Tet4 on actual STEP solids. Units N, mm, MPa."""
from core import *
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

def mesh(path,h):
    import gmsh as g
    g.initialize()
    try:
        for key,val in {'General.Terminal':0,'General.NumThreads':1,'Mesh.MeshSizeMax':h,
                        'Mesh.MeshSizeMin':h*.34,'Mesh.MeshSizeFromCurvature':18,
                        'Mesh.MeshSizeExtendFromBoundary':0,'Mesh.Algorithm3D':1}.items():
            g.option.setNumber(key,val)
        g.model.occ.importShapes(str(path));g.model.occ.synchronize()
        demand(len(g.model.getEntities(3))==1,'仅接受单实体')
        g.model.mesh.generate(3)
        ids,x,_=g.model.mesh.getNodes()
        ind=np.full(int(ids.max())+1,-1)
        ind[ids]=np.arange(len(ids))
        def cells(k,n):
            _,data=g.model.mesh.getElementsByType(k)
            a=ind[data].reshape(-1,n);demand(a.size and a.min()>=0,'单元无效')
            return a
        return x.reshape(-1,3),cells(4,4),cells(2,3)
    finally:g.finalize()

def solve(x,t,f,fixed,E,nu):
    demand(E>0 and -1<nu<.5 and np.any(fixed) and np.linalg.norm(f)>0,'边界或材料无效')
    J=x[t[:,1:]]-x[t[:,:1]]
    det=np.linalg.det(J);demand(det.min()>1e-10,'非正体积')
    v=det/6
    D=np.linalg.inv(J)
    grad=np.concatenate([-D.sum(2,keepdims=True),D],axis=2)
    B=np.zeros((len(t),6,12))
    for k,(i,j) in enumerate([(0,0),(1,1),(2,2),(0,1),(1,2),(0,2)]):
        B[:,k,i::3]=grad[:,j]
        if i!=j:B[:,k,j::3]=grad[:,i]
    mu=E/(2*(1+nu));C=np.diag([2*mu]*3+[mu]*3);C[:3,:3]+=2*mu*nu/(1-2*nu)
    k=B.transpose(0,2,1)@(C@B)*v[:,None,None]
    dof=(3*t[:,:,None]+np.arange(3)).reshape(-1,12)
    I,J=np.broadcast_arrays(dof[:,:,None],dof[:,None,:])
    K=coo_matrix((k.ravel(),(I.ravel(),J.ravel())),shape=(x.size,)*2).tocsr()
    del k,I,J
    mask=~fixed.ravel();u=np.zeros(x.size)
    demand(not np.any(f[fixed]),'载荷与支撑重叠')
    u[mask]=spsolve(K[mask][:,mask],f.ravel()[mask])
    res=K@u-f.ravel()
    eq=np.linalg.norm(res[mask])/np.linalg.norm(f)
    bal=np.linalg.norm(np.where(fixed,res.reshape(-1,3),0).sum(0)+f.sum(0))
    demand(eq<1e-7 and bal<1e-4 and u@f.ravel()>0,'有限元平衡失败')
    sig=(C@B@u[dof][:,:,None])[:,:,0]
    a,b,c,*_=sig.T
    vm=np.sqrt(((a-b)**2+(b-c)**2+(c-a)**2)/2+3*(sig[:,3:]**2).sum(1))
    return u.reshape(-1,3),vm,v,dict(residual=float(eq),imbalance_N=float(bal),energy_Nmm=float(.5*u@f.ravel()))

def task(root,out,items,n,h,cfg):
    path=out/(n+'.step')
    items[n].exportStep(str(path))
    x,t,tri=mesh(path,h)
    A,B,C=x[tri].transpose(1,0,2)
    area=np.linalg.norm(np.cross(B-A,C-A),axis=1)/2
    X,Y,Z=((A+B+C)/3).T;r=np.hypot(X,Z)
    i,j,k=x.T;rad=np.hypot(i,k)
    params=read(root/'parameters.json')
    shaft=read(root/'strength.json')['shafts'][0]
    y0=params['stages'][0]['y'];fx,fz=shaft['loads'][str(y0)]
    fix=np.zeros_like(x,dtype=bool);f=np.zeros_like(x)
    if n=='body':
        b=read(root/'strength.json')['bearings'][0]
        fx,fz=-b['Rx'],-b['Rz']
        fix[k<k.min()+1e-5]=True
        R=params['bearings'][0][0]/2
        loaded=(np.abs(r-R)<1.1)&(Z<-R*.35)&(Y<-69)&(Y>-94)&(np.abs(np.hypot(A[:,0],A[:,2])-R)<.001)&(np.abs(np.hypot(B[:,0],B[:,2])-R)<.001)&(np.abs(np.hypot(C[:,0],C[:,2])-R)<.001)
    elif n=='G1':
        fix[rad<15.001]=True
        # positive Z working flank at X>0, near pitch circle
        loaded=(X>23)&(X<26.8)&(Z>0)&(Z<3)&(np.abs(Y-y0)<18.9)&(np.ptp(x[tri,1],axis=1)>1e-5)
    else:
        fix[(j>=-88.5)&(j<=-73.5)]=True
        fix[(j>=73.5)&(j<=88.5),::2]=True
        loaded=(np.abs(Y-y0)<16)&(Z>6)&(r>14.6)&(r<15.01)
    demand(loaded.sum()>=4 and np.sum(fix)>9,'网格未覆盖指定边界')
    np.add.at(f,tri[loaded],(area[loaded]/area[loaded].sum())[:,None,None]*np.array([fx,0,fz])/3)
    E=cfg['case_E'] if n=='body' else cfg['steel_E']
    u,vm,v,info=solve(x,t,f,fix,E,cfg['nu'])
    err=abs(v.sum()/items[n].Volume()-1)
    demand(err<.04,'网格体积误差')
    X,Y,Z=x[t].mean(1).T
    zones={'body':{'座孔':(abs(np.hypot(X,Z)-26)<12)&(Y<-60)},
      'shaft1':{'轴肩':(abs(Y+13)<3)&(np.hypot(X,Z)>11),'键槽':(abs(X)<6)&(Z>8)&(abs(Y-y0)<18)},
      'G1':{'齿根':(X>20)&(X<23.55)&(abs(Z)<5)}}[n]
    reg={}
    for name,sel in zones.items():
        demand(sel.sum()>3,'局部单元过少')
        reg[name]=dict(count=int(sel.sum()),peak=float(vm[sel].max()),p95=float(np.percentile(vm[sel],95)))
    tag=n+'-'+str(h)
    np.savez_compressed(out/(tag+'.npz'),points=x,tets=t,triangles=tri,force=f,fixed=fix,u=u,vm=vm)
    stats=dict(name=n,h=h,E=E,nu=cfg['nu'],nodes=len(x),elements=len(t),vol_err=float(err),force=f.sum(0).tolist(),
        patch_mm2=float(area[loaded].sum()),umax=float(np.linalg.norm(u,axis=1).max()),max_MPa=float(vm.max()),regions=reg,**info)
    write(out/(tag+'.json'),stats);print(stats,flush=True)
    return stats

def study(root,out,items,cfg):
    out.mkdir(exist_ok=True)
    stats=[task(root,out,items,n,h,cfg) for n,hs in cfg['mesh'].items() for h in hs]
    write(out/'results.json',stats)
if __name__=='__main__':
    root,out=map(Path,sys.argv[1:3])
    study(root,out,load(root,True),read(Path(__file__).resolve().parents[2]/'assets'/'review.json'))
