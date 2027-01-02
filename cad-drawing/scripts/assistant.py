"""中文 CAD 请求、参数复用与批量出图入口。仅处理数据，不执行用户提供的代码。"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from zipfile import ZipFile, ZIP_DEFLATED

BASE = Path(__file__).resolve().parents[1]
SAVED = BASE/'assets'/'saved.json'
LIBRARY = BASE/'assets'/'recipes.json'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(items):
    seen={}
    for key,v in items:
        require(key not in seen, '重复字段 '+key)
        seen[key]=v
    return seen


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)


def write(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(raw):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC',raw)).lower()


def decimal(text):
    require(re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)',text) is not None,'数值无效 '+text)
    return float(text) if '.' in text else int(text)


def catalog():
    if SAVED.exists():
        spec=read(SAVED)
        return {spec['name']:dict(title=spec['title'],parameters=spec['params'],
                                  labels=spec.get('labels',{}))}
    return {k:dict(names=v['names'],fields=v['fields']) for k,v in read(LIBRARY).items()}


def parse(request):
    """Bounded local grammar. The host agent translates free-form requests to recipes."""
    require(0<len(request)<=2000,'请提供简短描述')
    lib=read(LIBRARY)
    t=normalize(request)
    t=re.sub(r'^(?:(?:请|帮我|给我|我想要|画|生成|做|设计|建模|绘制|一个|一件|一张|个|的|出|来|一下|[,:]))+','',t)
    names=sorted(((normalize(n),k) for k,v in lib.items() for n in v['names']),key=lambda a:-len(a[0]))
    matched=next(((n,k) for n,k in names if t.startswith(n)),None)
    if not matched:
        return dict(state='DESIGN_REQUIRED',unparsed=request,
                    action='由助手拆解为几何特征，不能替换为近似模板。',families=list(lib))
    prefix,key=matched
    entry=lib[key]
    fields=entry['fields']
    t=t[len(prefix):]
    if key in ('grid-plate','slotted-plate'):
        t=re.sub(r'^(?:[,、:]|尺寸|为|长宽厚)*([0-9.]+)[x×*]([0-9.]+)[x×*]([0-9.]+)(?:mm|毫米)?',r'长\1,宽\2,厚\3,',t)
        t=re.sub(r'(?:孔距|中心距)([0-9.]+)[x×*]([0-9.]+)',r'列距\1,行距\2,',t)
    if key=='stepped-shaft':
        m=re.fullmatch(r'[,、:]?(?:从左到右)?(?:[øφ]?([0-9.]+)[x×*]([0-9.]+)[,、;]){2}[øφ]?([0-9.]+)[x×*]([0-9.]+)(?:mm|毫米)?',t)
        if m:
            t=','.join(k.lower()+'='+v for k,v in zip(fields,re.findall('[0-9.]+',t)))
    if key=='flange':
        t=re.sub(r'均布(\d+)(?:个|颗)?(?:通孔|孔)',r'孔数\1,',t)
    t=re.sub(r'([0-9]+)列',r'列数\1,',t)
    t=re.sub(r'([0-9]+)行',r'行数\1,',t)
    if key=='flange':
        t=re.sub(r'均布(\d+)(?:个|颗)?(?:直径|[øφ])([0-9.]+)(?:mm|毫米)?(?:的)?(?:通孔|孔)?',r'孔数\1,孔径\2,',t)
    tags=sorted([(normalize(a),k) for k,v in fields.items() for a in [k,*v]],key=lambda a:-len(a[0]))
    values={}
    sources={}
    errors=[]
    while t:
        t=re.sub(r'^(?:[,;、:。]+|单位(?:为)?(?:mm|毫米)|(?:请)?(?:出图|保存为skill|生成skill)|(?:导出|输出)?(?:dxf|step|png|pdf)|和|及|并|的|用|/|\+)+','',t)
        if not t:break
        for token,k in tags:
            if not t.startswith(token):continue
            m=re.match(re.escape(token)+r'(?:为|是|=|:)?[øφ]?([+-]?\d+(?:\.\d+)?)(mm|毫米|°|度|个)?',t)
            if not m:continue
            unit=m.group(2)
            allowed=('度','°') if k=='Angle' else (('个',) if k in ('NX','NY','N') else ('mm','毫米'))
            if unit and unit not in allowed:errors.append('单位不匹配 '+m[0])
            v=decimal(m.group(1))
            if k in values and v!=values[k]:errors.append('参数冲突 '+fields[k][0])
            values[k]=v
            sources[k]=m[0]
            t=t[len(m[0]):]
            break
        else:
            chunk=re.split('[,;、。]',t,1)[0]
            errors.append('未解释 '+chunk)
            t=t[len(chunk):]
    missing=[v[0] for k,v in fields.items() if k not in values]
    spec=entry['model']|{'params':values}
    return dict(state='NEEDS_INPUT' if missing or errors else 'READY',missing=missing,errors=errors,
                evidence=sources,fields=fields,recipe=spec)


def customize(spec,overrides):
    require(type(overrides) is dict,'覆盖参数须为对象')
    unknown=overrides.keys()-spec['params'].keys()
    require(not unknown,'未知参数 '+str(sorted(unknown)))
    return spec|{'params':spec['params']|overrides}


def plan(request=None,spec=None,override=None):
    require(not (request and spec is not None),'文字和配方选其一')
    if SAVED.exists():
        require(not request and spec is None,'专用 Skill 仅接受参数改型，新增特征请使用母版')
        spec=read(SAVED)
    if spec is not None:
        result=dict(state='READY',recipe=spec)
    else:
        result=parse(request or '')
    if result['state']=='NEEDS_INPUT' and override:
        fields=result['fields']
        require(not override.keys()-fields.keys(),'覆盖参数含未知字段')
        result['recipe']['params'].update(override)
        result['missing']=[v[0] for k,v in fields.items() if k not in result['recipe']['params']]
        if not result['missing'] and not result['errors']:
            result['state']='READY'
    if result['state']=='READY':
        result['recipe']=customize(result['recipe'],override or {})
        validate(result['recipe'])
    return result


def validate(spec):
    # Scope the path change so the two independent drawing modules never collide.
    sys.path.insert(0,str(BASE/'scripts'/'solid'))
    try:
        from compose import expand
        return expand(spec)
    finally:
        sys.path.pop(0)


def pack(root, spec):
    """The generated skill depends on installed packages, never on the parent checkout."""
    name='cad-'+spec['name']
    params=list(spec['params'])
    path=root/(name+'.zip')
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        folder=Path(tmp)/name
        folder.mkdir()
        for sub in ['scripts','assets']:
            allowed={'.py'} if sub=='scripts' else {'.json','.html'}
            for src in (BASE/sub).rglob('*'):
                if (src.is_symlink() or src.suffix not in allowed or not src.is_file()
                    or src.name in {'recipes.json','saved.json','cad_mcp.py','run_tests.py'}
                    or src.name.startswith('test_') or src.name.startswith('.')):
                    continue
                target=folder/src.relative_to(BASE)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,target)
        shutil.copyfile(BASE/'requirements.txt',folder/'requirements.txt')
        write(folder/'assets'/'saved.json',spec)
        (folder/'assets'/'variant.csv').write_text('id,'+','.join(params)+'\nbase,'+
             ','.join(str(v) for v in spec['params'].values())+'\n',encoding='utf-8-sig')
        # Keep untrusted request text and user documents out of instructions and archives.
        title=spec['title']
        content=f"""---
name: {name}
description: 生成{title}的参数变型、STEP、含剖视与标注的 DXF、PDF、PNG 及回读证据。需要重算该类型时使用。
---

# {title}

在当前技能根目录运行。先读 assets/saved.json 中的基准尺寸和建模约定。长度为 mm，角度为度。可调整字段为 {', '.join(params)}。将用户给出的尺寸映射到字段，未改动的字段沿用基准并明确列出。超出本族结构的需求交回通用助手处理。

安装依赖后，用 python scripts/assistant.py --plan 查看参数。生成基准图运行 python scripts/assistant.py --out runs/first 。改型使用 --set 参数名=数值，可重复。批量使用 --batch variants.csv，首列 id，其余列使用参数名。请使用新的输出路径。

遇到 BLOCKED 或 NEEDS_INPUT 时先核查原因。REVIEW 阶段必须检查 pending/sheet.png、剖面、尺寸和 report.md。按用户授权复核后执行 python scripts/cad.py release 任务路径 --review "实际观察记录" 。只交付 delivery 中带校验清单的文件。未做 GUI 打开验证时如实说明，不承诺生产适用性。
"""
        (folder/'SKILL.md').write_text(content,encoding='utf-8')
        with ZipFile(path,'w',ZIP_DEFLATED) as z:
            for f in sorted(folder.rglob('*')):
                if f.is_file():
                    z.write(f,f.relative_to(tmp))
        with ZipFile(path) as z:
            require(z.testzip() is None and json.loads(z.read(name+'/assets/saved.json'))==spec,
                    '技能包回读失败')
    return path


def provenance(base,changes):
    return dict(before={k:base[k] for k in changes if k in base},changed=changes,
                saved_sha256=digest(SAVED) if SAVED.is_file() else None)


def run(spec,job,source=None):
    job=job.resolve()
    job.mkdir(parents=True,exist_ok=False)
    require(not job.is_symlink(),'目标路径不允许软链接')
    try:
        validate(spec)
        with tempfile.TemporaryDirectory(dir=job) as tmp:
            stage=Path(tmp)
            model=stage/'input.json'
            write(model,spec)
            work=stage/'work'
            proc=subprocess.run([sys.executable,str(BASE/'scripts/solid/build.py'),str(work),
                     '--recipe',str(model)],capture_output=True,text=True,timeout=480)
            (job/'build.log').write_text(proc.stdout+proc.stderr,encoding='utf8')
            if not (work/'gate.json').is_file():
                lines=(proc.stderr or proc.stdout).strip().splitlines()
                why=lines[-1][:400] if lines else '没有诊断输出'
                raise ValueError(f'出图进程退出码 {proc.returncode}，未写入门禁记录。{why}。详见 build.log')
            gate=read(work/'gate.json')
            if proc.returncode or gate['state']!='REVIEW':
                for proof in ['interference.json','intersection.csv','freecad.json','repairs.json']:
                    if (work/proof).is_file():shutil.copyfile(work/proof,job/proof)
                raise ValueError(gate.get('reason','生成失败'))
            pending=work/'pending'
            require(gate['files']=={f.name:digest(f) for f in pending.iterdir()},'出图后文件已改变')
            skill=pack(pending,spec)
            trace=dict(version=read(BASE/'assets/version.json')['version'],source=source or {},defaults=spec.get('defaults',[]),
                       recipe=digest(pending/'recipe.json'),step=digest(pending/'model.step'),
                       dxf=digest(pending/'assembly.dxf'),skill=skill.name,skill_sha256=digest(skill))
            write(pending/'trace.json',trace)
            gate['files']={f.name:digest(f) for f in pending.iterdir()}
            pending.rename(job/'pending')
            write(job/'gate.json',gate)
            return dict(state='REVIEW',job=str(job),skill=skill.name,parts=len(spec['parts']),
                        preview='pending/sheet.png',parameters=spec['params'])
    except Exception as exc:
        write(job/'gate.json',dict(state='BLOCKED',reason=str(exc)))
        raise


def plan_batch(spec,path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        fields=reader.fieldnames or []
        require(fields and fields[0]=='id' and len(set(fields))==len(fields) and len(fields)>1,'CSV 需 id 和唯一参数列')
        rows=list(reader)
    require(1<=len(rows)<=100,'批次限 1 到 100 行')
    ids=set()
    planned=[]
    errors=[]
    for line,row in enumerate(rows,2):
        key=row.pop('id')
        try:
            require(key and re.fullmatch('[a-zA-Z0-9_-]{1,48}',key) and key.lower() not in ids,'批次 ID 重复或无效')
            ids.add(key.lower())
            require(None not in row and all(row.values()),'CSV 列缺失或多余')
            changes={k:decimal(v.strip()) for k,v in row.items()}
            variant=customize(spec,changes)
            validate(variant)
            planned.append((key,variant,changes))
        except (ValueError,ArithmeticError) as exc:
            errors.append(f'第 {line} 行 ({key}) {exc}')
    require(not errors,'；'.join(errors))
    return planned


def batch(spec,path,output,*,preview=False,source=None):
    planned=plan_batch(spec,path)
    if preview:
        return dict(state='READY',count=len(planned),results=[
            dict(id=key,parameters=variant['params'],changes=changes)
            for key,variant,changes in planned])
    output.mkdir(parents=True,exist_ok=False)
    results=[]
    for key,variant,changes in planned:
        try:
            results.append(run(variant,output/key,dict(batch_id=key,base=source or {},**provenance(spec['params'],changes))))
        except Exception as e:
            results.append(dict(state='BLOCKED',id=key,reason=str(e)))
    status='REVIEW' if all(r['state']=='REVIEW' for r in results) else 'BLOCKED'
    result=dict(state=status,results=results)
    write(output/'batch.json',result)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('request',nargs='?')
    ap.add_argument('--spec',type=Path)
    ap.add_argument('--plan',action='store_true',help='预检单件或整份 CSV，不创建出图任务')
    ap.add_argument('--catalog',action='store_true',help='查看支持的类型和参数')
    ap.add_argument('--batch',type=Path)
    ap.add_argument('--set',action='append',default=[])
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    if args.catalog:
        require(not any([args.request,args.spec,args.plan,args.batch,args.set,args.out]),'--catalog 请单独使用')
        print(json.dumps(catalog(),ensure_ascii=False,indent=2))
        return 0
    changed=unique([(k,decimal(v)) for k,v in (s.split('=',1) for s in args.set)])
    require(not (args.plan and args.out),'预检不写出文件，请移除 --out')
    original=read(args.spec) if args.spec else None
    result=plan(args.request,original,changed)
    if result['state']=='READY' and (args.batch or not args.plan):
        require(args.out or args.plan,'请指定 --out 新目录，或使用 --plan 仅核对需求')
        spec=result['recipe']
        base=read(SAVED) if SAVED.is_file() else original or parse(args.request)['recipe']
        source=dict(request=args.request,evidence=result.get('evidence'),
                    **provenance(base['params'],changed))
        if args.batch:
            result=batch(spec,args.batch,args.out,preview=args.plan,source=source)
        else:
            result=run(spec,args.out,source)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['state'] in ('READY','REVIEW') else 2


if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print(json.dumps(dict(state='BLOCKED',reason=str(exc)),ensure_ascii=False),file=sys.stderr)
        sys.exit(2)
