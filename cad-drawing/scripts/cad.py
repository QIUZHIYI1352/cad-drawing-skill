"""Generate review sets; publish only a reviewed, unchanged, complete set."""
import re
import argparse, csv, hashlib, json, os, shutil, sys, tempfile
from pathlib import Path
from datetime import datetime, timezone
from parts import parameters, design, solid, require, EPS
from drawing import draw
from checks import validate, render, freecad

BASE=Path(__file__).resolve().parents[1]
TEMPLATE=BASE/'assets/a3.json'

def unique(items):
    result={}
    for k,v in items:
        require(k not in result,'重复字段 '+k)
        result[k]=v
    return result

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def table(path,head,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(head)
        writer.writerows(rows)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(path):
    require(all(p.is_file() and not p.is_symlink() for p in path.iterdir()),'目录含异常文件')
    return {p.name:digest(p) for p in sorted(path.iterdir())}

def comparison(rows):
    def record(label,expected,actual,unit='mm'):
        diff=abs(actual-expected)
        ok=diff<=(1e-8 if unit=='deg' else EPS)
        rows.append([label,unit,expected,float(actual),float(diff),'通过' if ok else '失败'])
        require(ok,f'{label} 偏差 {diff} {unit}')
    return record

def input_tables(dest,raw,p,t):
    units={'start_deg':'deg','nx':'个','ny':'个','count':'个','scale':'1:n'}
    table(dest/'parameters.csv',['参数','值','单位','来源'],
        [[k,v,units.get(k,'mm' if type(v) in (float,int) else '-'),
          '输入' if k in raw else '模板默认'] for k,v in p.items()])
    table(dest/'layers.csv',['图层','ACI','线型','线宽 mm','文字样式','字高 mm（纸面）'],
        [[k,c,l,w/100,t['style'],str(t['text']) if k in ('TITLE','DIM') else '-']
         for k,(c,l,w) in t['layers'].items()])
    write(dest/'request.json',raw)
    write(dest/'template.json',t)
    table(dest/'requirements.csv',['确认项','内容'],[
        ['图号',p['id']],['零件',p['kind']],['输入要求',p['formats']],
        ['固定输出','DXF + PNG，STL 另附 STEP'],['模板',t['version']],
        ['单位','mm / deg'],['原点','俯视中心，底面 Z=0，右手系，+X 向右，+Y 向上'],
        ['基准','O 为中心，角度从 +X 逆时针，第三角法'],['图幅','A3 横向，比例见报告'],
        ['计算校核','1e-4 mm / 1e-8 deg'],['一般公差',p['tolerance']],['技术要求',p['note']],
        ['模板默认字段',sorted(t['defaults'].keys()-raw.keys())]])

def report(dest,stats,history,rows,p,s,t):
    write(dest/'checks.json',stats)
    write(dest/'repairs.json',history)
    table(dest/'dimensions.csv',['项目','单位','需求值','回读值','绝对偏差','判定'],rows)
    limits=['未做GUI打开验证。FreeCAD 命令行导入不验证标注外观，详见 checks.json。',
            '图纸采用英文及 DejaVu Sans，其他 CAD 的字体替换和打印设备未验证。',
            '仅限当前模板。孔系采用表格标注。公差和技术要求原文写入，未审查加工适用性。']
    if p['tolerance']=='UNSPECIFIED':
        limits.append('未指定制造公差，仅供设计审阅。')
    if 'STL' in p['formats']:
        limits.append('STL 为三角网格近似，单位按 mm 解释。精确尺寸请用 STEP 或 DXF。')
    (dest/'limitations.txt').write_text('\n'.join(limits)+'\n',encoding='utf-8')
    lines=['# '+p['id']+'　自检报告','',f'{t["version"]}　·　A3　·　1:{s}　·　mm / deg','',
        '| 判定 | 检查项 | 实测或证据 |','|---|---|---|',
        f'| 通过 | 参数与可行性 | requirements.csv、parameters.csv，模板 {t["version"]} |',
        f'| 通过 | 尺寸与坐标 | {len(rows)} 项，最大线性偏差 {max(r[4] for r in rows if r[1]=="mm"):.6g} mm，见 dimensions.csv |']
    for section,items in stats.items():
        state='未执行' if '状态' in items else '通过'
        for k,v in items.items():
            lines.append(f'| {state} | {section} · {k} | {v} |')
    lines.extend(['',f'初次生成后修复 {len(history)-1} 轮，见 repairs.json。图层见 layers.csv。',
                  '','## 限制和未决事项','',*['- '+v for v in limits],
                  '','## 出图文件','',*['- '+f.name for f in sorted(dest.iterdir())
                  if f.suffix in {'.dxf','.step','.stl','.png','.pdf'}],
                  '','## 预览复核',''])
    (dest/'report.md').write_text('\n'.join(lines)+'\n待复核，禁止交付。\n',encoding='utf-8')

def build(source,job):
    job.mkdir(parents=True,exist_ok=False)
    history=[]
    try:
        raw=read(source)
        t=read(TEMPLATE)
        p=parameters(raw,t)
        w,h,holes,_,_=design(p)
        scales=t['scales'] if p['scale']=='auto' else [p['scale']]*4
        for i,(s,gap) in enumerate(zip(scales,t['gaps'])):
            attempt={'轮次':i,'比例':f'1:{s}','标注间距_mm':gap}
            history.append(attempt)
            with tempfile.TemporaryDirectory(dir=job) as work:
                tmp=Path(work)
                rows=[]
                record=comparison(rows)
                try:
                    input_tables(tmp,raw,p,t)
                    stats={}
                    require((h+p['thickness'])/(2*s)+10<t['origin'][1]-t['front_y'],
                            '俯视与前视间距不足')
                    pr=None
                    if {'STEP','STL'} & set(p['formats']):
                        pr,stats['三维回读']=solid(p,tmp,record)
                    draw(p,t,s,gap,pr,tmp/'drawing.dxf')
                    doc,stats['DXF']=validate(tmp,p,t,s,record)
                    if pr is not None:
                        from step_projection import check_front
                        fy=(t['front_y']-t['origin'][1])*s
                        stats['STEP 消隐复核']=check_front(tmp/'model.step',doc,fy,record)
                    stats['渲染']=render(doc,tmp,t,s,'PDF' in p['formats'])
                    stats['FreeCAD']=freecad(tmp)
                    attempt['结果']='脚本通过'
                    report(tmp,stats,history,rows,p,s,t)
                    files=inventory(tmp)
                    shutil.copytree(tmp,job/'pending')
                    write(job/'gate.json',{'state':'REVIEW','files':files})
                    print('REVIEW',job/'pending/preview.png')
                    return True
                except Exception as e:
                    attempt['结果']=f'{type(e).__name__} {e}'
                    for name in ['freecad.log','freecad.json']:
                        if (tmp/name).is_file():
                            shutil.copyfile(tmp/name,job/(str(i)+'-'+name))
                    if (job/'pending').exists():
                        raise
        raise ValueError('初次生成和三轮重排均失败。'+history[-1]['结果'])
    except Exception as e:
        write(job/'repairs.json',history)
        write(job/'gate.json',{'state':'BLOCKED','reason':str(e)})
        print('BLOCKED',job,str(e),file=sys.stderr)
        return False

def release(job,note):
    gate=read(job/'gate.json')
    require(gate['state']=='REVIEW','该任务不在待复核状态')
    require(len(note.strip())>=8 and len(set(note.strip()))>=5,'须记录具体复核观察')
    require(not re.search(r'不通过|未通过|拒绝|驳回|未复核|禁止交付|不予放行|待复核|实际观察记录|替换为|\b(fail(?:ed)?|reject(?:ed)?|blocked|not approved)\b',
                          note,re.I),'签注含未通过结论或占位文字，请使用 reject 或填写真实复核记录')
    pending=job/'pending'
    require(not pending.is_symlink() and inventory(pending)==gate['files'],'复核材料已变化，禁止交付')
    require(not (job/'delivery').exists(),'禁止覆盖已有交付')
    with tempfile.TemporaryDirectory(dir=job) as work:
        dest=Path(work)/'delivery'
        shutil.copytree(pending,dest)
        require(inventory(dest)==gate['files'],'拷贝校验失败')
        reviewed=datetime.now(timezone.utc).isoformat()
        report_path=dest/'report.md'
        report_path.write_text(report_path.read_text(encoding='utf-8').replace('待复核，禁止交付。',
            f'通过　{reviewed}\n\n{note}'),encoding='utf-8')
        write(dest/'manifest.json',{'state':'PASS','review':note,'UTC':reviewed,'sha256':inventory(dest)})
        dest.rename(job/'delivery')
    write(job/'gate.json',{'state':'PASS','manifest_sha256':digest(job/'delivery/manifest.json')})
    print('PASS',job/'delivery')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    b=sub.add_parser('build')
    b.add_argument('inputs',type=Path,nargs='+')
    b.add_argument('--out',type=Path,required=True)
    reject=sub.add_parser('reject')
    reject.add_argument('job',type=Path)
    reject.add_argument('--reason',required=True)
    r=sub.add_parser('release')
    r.add_argument('job',type=Path)
    r.add_argument('--review',required=True)
    args=parser.parse_args()
    if args.action=='build':
        require(len(set(f.stem for f in args.inputs))==len(args.inputs),'批次文件名冲突')
        require(all(f.stem not in ('.','..','') and f.suffix=='.json' for f in args.inputs),'输入必须为 .json')
        results=[build(f,(args.out.resolve()/f.stem)) for f in args.inputs]
        return 0 if all(results) else 2
    if args.action=='reject':
        gate=read(args.job/'gate.json')
        require(gate['state']=='REVIEW' and args.reason.strip(),'仅能驳回待复核任务，须提供原因')
        write(args.job/'gate.json',gate|{'state':'BLOCKED','reason':args.reason})
        print('BLOCKED',args.reason)
        return 2
    release(args.job.resolve(),args.review)
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print('BLOCKED',error,file=sys.stderr)
        sys.exit(2)
