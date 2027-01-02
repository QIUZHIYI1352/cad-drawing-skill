"""Extension to a released RD-012 F1 job. Preserve the original manifest."""
from core import *
from build import sha,fc
from mechanism import ASSETS
import shutil,tempfile
def check_base(root):
    m=read(root/'manifest.json')
    demand(m['state']=='PASS' and m['sha256']=={f.name:sha(f) for f in root.iterdir() if f.name!='manifest.json'},'基础文件未放行或已变更')
    p=read(root/'parameters.json')
    demand(p['revision']=='F1' and p['drawing']=='RD-012','只支持 F1 审阅模板')
def freecad(out):
    import linework
    from book import PARTS
    pack=out/'compatible';pack.mkdir(exist_ok=True)
    results={}
    with tempfile.TemporaryDirectory(dir=out.parent) as wd:
        tmp=Path(wd)
        for n in PARTS:
            for ext,name in [('dxf','assembly.dxf'),('step','model.step')]:
                shutil.copyfile(out/'parts'/(n+'.'+ext),tmp/name)
            count=linework.expand(tmp)
            shutil.copyfile(tmp/'assembly-lines.dxf',pack/(n+'.dxf'))
            result=fc(tmp,1)
            results[n]=dict(hatch_lines=count,verification=result)
            print(n,result,flush=True)
            write(out/'freecad-parts.json',results)
def verify_geometry(root,out,items,feats):
    p=read(root/'parameters.json')
    r=read(out/'recognition.json')
    demand(r['slots']==10 and r['seats']==12 and all(len(feats['shaft'+str(i)]['shoulders'])==4 for i in range(1,4)),'F1 特征不齐')
    for n in ['body','cover']:
        cy=feats[n]['cylinders']
        for x,diam in zip([0,125,293],[52,72,90]):
            demand(len([c for c in cy if c['inner'] and abs(c['D']-diam)<EPS and abs(c['p'][0]-x)<EPS and abs(c['p'][2])<EPS and abs(c['arc']-180)<EPS])==2,'座孔位置异常')
    for i in range(4):
        f=feats['G'+str(i+1)]
        demand(any(c['inner'] and abs(c['D']-p['gear_seats'][i])<EPS for c in f['cylinders']),'齿轮孔错')
        demand(abs(f['slots'][0]['width']-p['keys'][i][0])<EPS,'键槽宽度异常')
def fault(root,out,items,cfg):
    from flexible import loaded
    bad=dict(cfg,mount_error_xz_mm=[[0,0],[0,.08],[0,0]])
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        try:loaded(root,Path(d),items,bad)
        except ValueError as e:
            if '交叠' not in str(e):raise
            write(out/'fault.json',dict(mount_error_xz_mm=bad['mount_error_xz_mm'],blocked=str(e)));return
        raise ValueError('未阻断人为安装误差')
def files(out):
    return {p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'review-state.json'}
def generate(root,job,cfg):
    from recognize import infer
    from flexible import loaded
    from book import prep,atlas
    from elasticity import study
    from stress_plot import report
    check_base(root)
    demand(set(cfg['mesh'])=={'body','shaft1','G1'} and all(len(v)==2 and 0<v[1]<v[0] for v in cfg['mesh'].values()),'每个分析对象需粗细两组网格')
    job.mkdir(parents=True,exist_ok=False)
    out=job/'pending';out.mkdir()
    write(out/'review.json',cfg)
    write(out/'source.json',dict(base=sha(root/'manifest.json'),model=sha(root/'model.step')))
    items=load(root,True)
    feats=infer(items,out)
    verify_geometry(root,out,items,feats)
    fault(root,out,items,cfg)
    loaded(root,out,items,cfg)
    from elastic_sweep import screen
    screen(root,out,items,cfg)
    study(root,out/'fem',items,cfg)
    report(out)
    prep(items,out/'parts')
    atlas(root,out,job/'cache')
    from audit_parts import verify
    write(out/'audit-parts.json',verify(out))
    freecad(out)
    write(out/'review-state.json',dict(state='PENDING',sha256=files(out)))
    print('PENDING',out)
def sign(job,note):
    out=job/'pending';m=read(out/'review-state.json')
    demand(m['state']=='PENDING' and m['sha256']==files(out),'审阅文件缺失或被修改')
    from audit_parts import verify
    demand(verify(out)==read(out/'audit-parts.json'),'二次检查失败')
    from signoff import check_note
    check_note(note,minimum=20)
    demand(not (job/'reviewed').exists(),'禁止覆盖')
    write(out/'review-state.json',dict(m,state='REVIEW_ONLY',note=note))
    out.rename(job/'reviewed')
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--base',type=Path);mode.add_argument('--sign')
    parser.add_argument('--config',type=Path,default=ASSETS/'review.json')
    a=parser.parse_args()
    if a.base:
        try:generate(a.base.resolve(),a.job.resolve(),read(a.config))
        except Exception as exc:
            print('BLOCKED',repr(exc),file=sys.stderr);raise
    else:sign(a.job.resolve(),a.sign)
