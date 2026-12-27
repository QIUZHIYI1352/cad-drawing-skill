"""Quasi-static loaded pitch-cycle clearance. Fixed transmission phase, mm."""
from motion import *
from scipy.interpolate import CubicSpline

def offsets(root):
    rows=np.loadtxt(root/'beam.csv',delimiter=',',skiprows=1)
    result=[]
    for i in range(3):
        a=rows[rows[:,0]==i+1]
        _,idx=np.unique(a[:,1],return_index=True)
        result.append(CubicSpline(a[idx,1],a[idx,3:5],extrapolate=False))
    return result

def pair(curves,errors,i,y,width,C):
    # Compare middle to the whole face using extrema of interpolated relative offset.
    def diff(t):return curves[i+1](t)-curves[i](t)+errors[i+1]-errors[i]
    center=diff(y)
    lo,hi=y-width/2,y+width/2
    knots=np.unique([lo,hi,*[a for c in curves[i:i+2] for a in c.x if lo<a<hi]])
    sp=CubicSpline(knots,diff(knots)-center,bc_type=((1,curves[i+1](lo,1)-curves[i](lo,1)),(1,curves[i+1](hi,1)-curves[i](hi,1))))
    ext=[lo,hi,*[t for roots in sp.derivative().roots(extrapolate=False) for t in roots if lo<=t<=hi]]
    variation=np.linalg.norm(np.max(np.abs(sp(ext)),axis=0))
    v=center+[C,0]
    return float(np.linalg.norm(v)),float(np.arctan2(v[1],v[0])),float(variation),center.tolist()

def loaded(root,out,items,config):
    p=read(root/'parameters.json')
    err=np.array(config['mount_error_xz_mm'],dtype=float)
    demand(err.shape==(3,2) and np.isfinite(err).all(),'安装误差应为三对有限数')
    curves=offsets(root);dat=solve(p)['datums']
    summary=[];details=[['级','采样','主动角°','从动角°','中面离散间距 mm']]
    for i,stage in enumerate(p['stages']):
        C=dat[i+1]-dat[i]
        length,angle,drift,offset=pair(curves,err,i,stage['y'],min(stage['width']),C)
        R=np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
        # Rotate both profiles into the displaced line-of-centres frame.
        profiles=[read_profile(items[f'G{2*i+j+1}'],dat[i+j])@R for j in range(2)]
        rows,stats=scan(profiles,*stage['z'],length,read(root/'engineering.json')['intervals_per_pitch'],(-1)**i)
        margin=stats['polygon_lower_bound_mm']-drift
        demand(margin>0,'齿宽方向漂移超过离散余量')
        details.extend([[i+1,*row] for row in rows])
        summary.append(dict(stage=i+1,center=length,dxz=offset,angle_rad=angle,face_variation=drift,
                 margin_mm=margin,unloaded=read(root/'motion.json')['meshes'][i]['min_mm'],**stats))
        print(summary[-1],flush=True)
    csvfile(out/'loaded-phases.csv',details)
    write(out/'loaded.json',summary)
    return summary
if __name__=='__main__':
    root,out=map(Path,sys.argv[1:3])
    loaded(root,out,load(root,True),read(ASSETS/'review.json'))
