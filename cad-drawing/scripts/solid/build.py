"""Build a reviewed-only STEP assembly dossier. Keep failures out of delivery."""
from core import *
from projection import project
import argparse,tempfile,subprocess,os,shutil,hashlib
HERE=Path(__file__).resolve().parent
def run(file,*args):
    subprocess.run([sys.executable,str(HERE/file),*map(str,args)],check=True)
def fc(root,n):
    exe=shutil.which('freecadcmd') or shutil.which('FreeCADCmd')
    if not exe:return '环境中未检测到 FreeCAD，采用解析回读和预览。'
    # A batch reuses the work directory. Require a fresh result for this part.
    report=root/'freecad.json'
    report.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as home,(root/'freecad.log').open('wb') as f:
        result=subprocess.run([exe,str(HERE/'fc_check.py')],env={**os.environ,'HOME':home,
             'CAD_CHECK_DIR':str(root),'EXPECTED_N':str(n)},stdout=f,stderr=subprocess.STDOUT,
             stdin=subprocess.DEVNULL,timeout=240)
    log=(root/'freecad.log').read_text(errors='replace')
    demand(result.returncode==0 and report.is_file(),'FreeCAD 运行失败或未生成本次报告，详见 freecad.log')
    data=read(report)
    demand(data['ok'] and data['DXF_shapes'] and data['STEP_solids']==n and 'Unsupported DXF features' not in log,'FreeCAD 读入异常 '+str(data))
    return f"FreeCAD 命令行复核 STEP 的 {n} 个实体和兼容 DXF 的 {data['DXF_shapes']} 个形状。"
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def build(args):
    job=args.job.resolve()
    job.mkdir(parents=True,exist_ok=False)
    custom=getattr(args,'recipe',None)
    rd=not (args.step or custom)
    fixes=[]
    with tempfile.TemporaryDirectory(dir=job) as work:
        root=Path(work)
        try:
            fit=None
            if custom:
                from compose import construct,compare,round_envelope
                demand(not any([args.mates,args.teeth,args.render,args.load_case,args.engineering,args.x is not None,args.z is not None]),'参数配方不能混用装配命令')
                spec=read(custom)
                refs,recipe=construct(spec,root)
                args.x,args.z=[recipe['cuts'].get(k) for k in ('x','z')]
            elif rd:
                demand(not args.mates,"--mates 适用于外部 STEP")
                demand(args.x is None and args.z is None,'内置装配的切面固定，改切面请使用 --step')
                from mechanism import ASSETS
                write(root/'engineering.json',read(args.engineering or ASSETS/'engineering.json'))
                from strength import valid
                cfg=read(args.load_case or ASSETS/'load-case.json')
                valid(cfg)
                write(root/'load-case.json',cfg)
                run('reducer.py',root,*(args.teeth or []))
            else:
                demand(not args.teeth and not args.render and not args.engineering,'--engineering、--teeth 和 --render 仅适用于内置减速器')
                demand(not args.load_case,'外部 STEP 不能复用减速器工况')
                shutil.copyfile(args.step,root/'model.step')
                if args.mates:
                    from spatial import place
                    fit=place(root,args.mates)
            items=load(root,rd)
            print('STEP',len(items),flush=True)
            stats=clash(items,root)
            print('interference',stats,flush=True)
            views=project(items,root,rd,args.z,args.x)
            if custom:
                samples=compare(items,refs,root,recipe)
                from projection import hlr
                if len(items)<=8:views['iso']=hlr(list(items.values()),'iso')
                views['generated']=dict(title=spec['title'],params=spec['params'],dims=recipe['dimensions'],
                    circles=[c[:3] for c in recipe['circles']],**round_envelope(recipe,views['box']))
                write(root/'views.json',views)
            if rd:
                from model_checks import check_model
                check_model(root,items,views)
                from motion import analyse_job
                study=analyse_job(root,items)
                write(root/'engineering-results.json',study)
                from strength import evaluate
                from sweep import sweep
                swept=sweep(root,items,p:=read(root/'parameters.json'),study)
                strength=evaluate(root,p,study,items)
                print('Review',swept['moving_pairs'],len(strength['checks']),flush=True)
                from load_report import report
                report(root)
            else:
                write(root/'parameters.json',dict(name=spec['title'] if custom else args.step.name,unit='mm',box=views['box'],
                        cut_x=views['x'],cut_z=views['z'],sha256=sha(root/'model.step')))
            from verify import audit
            from tests_solid import negative
            for attempt in range(4):
                run('draft.py',root,'rd' if rd else 'external',attempt)
                run('plot.py',root)
                try:
                    checks=audit(root,rd)
                    break
                except ValueError as problem:
                    if not custom or not str(problem).startswith(('[(', '越界','投影曲线压字','剖面压字')):
                        raise
                    fixes.append(dict(attempt=attempt,reason=str(problem)[:200],
                                      action='移动剖切符号和尺寸线' if attempt<3 else '阻断'))
                    write(root/'repairs.json',fixes)
                    if attempt==3:raise
            failures=negative(root,rd)
            if custom:checks['feature_checks']=samples
            if rd:
                from mechanism import check_layout
                import ezdxf
                checks['layout']=check_layout(ezdxf.readfile(root/'assembly.dxf'),read(root/'template.json'))
                from tests_engineering import injected
                failures.extend(injected(root,items))
                from tests_design import negative_design
                failures.extend(negative_design(p,study,cfg,strength))
                checks['rotating']=swept['moving']
                checks['screened_pairs']=swept['moving_pairs']
                checks['strength_checks']=len(strength['checks'])
            elif fit:
                checks['spatial_rank']=fit['rank']
                checks['spatial_error']=fit['max_weighted_error']
            write(root/'negative-tests.json',failures)
            checks['FreeCAD']=fc(root,len(items))
            write(root/'checks.json',checks)
            if args.render:
                from preview import preview
                demand(shutil.which('blender'),'未找到 Blender')
                preview(root,items)
            params=read(root/'parameters.json')
            style=read(root/'template.json')
            csvfile(root/'parameters.csv',[['参数','值']]+list(params.items()))
            csvfile(root/'requirements.csv',[['项目','采用值','来源'],['模型',params.get('revision',params.get('name')),'RD-012 示例' if rd else ('参数配方' if custom else '输入 STEP')],
                  ['单位','mm','STEP 归一化'],['原点','STEP 世界坐标系','输入模型'],['图幅与投影','A0 第一角法','模板 '+style['version']],
                  ['A-A Z',views['z'],'箱体结合面' if rd else '自动中面' if args.z is None else '指定值'],
                  ['B-B X',views['x'],'输出轴中心' if rd else '自动中面' if args.x is None else '指定值']])
            if custom:
                csvfile(root/'parameters.csv',[['参数','值','说明']]+[[k,v,'recipe.json'] for k,v in spec['params'].items()])
                with (root/'requirements.csv').open('a',encoding='utf-8',newline='') as fh:
                    csv.writer(fh).writerows([['建模约定',d] for d in spec.get('defaults',[])])
            dropped=read(root/'profile.json')['retraced_removed']
            if dropped:
                fixes.append(dict(action='删除与完整投影曲线重合的子曲线',count=dropped))
            checks['plot_verified']=True
            write(root/'repairs.json',fixes)
            model_note=('RD-012 标准直齿演示。纵剖时轴、键、滚动体及部分紧固件保留外观，结合面不填充。主视隐线仅保留地脚孔。螺纹、轴承滚道、密封与齿根过渡简化，未建保持架、润滑系统细节和制造公差。' if rd else
                       '通用 STEP 模式。按几何切面显示所有被剖实体。未推断零件功能、配合和紧固件剖切例外。标注为整体外形和选定实体的投影跨度。')
            detail=''
            if custom:
                model_note=spec['title']+'。配方和建模约定见 recipe.json，特征序号及坐标见 operations.csv。'
                detail=f"共 {samples} 项源几何与 STEP 回读比较，含实体外形、体积及适用的圆柱面。尺寸详见 geometry-checks.csv。图面仅覆盖外形与指定尺寸。未核定加工公差、材料及工艺。"
            if fit:
                detail=f"原始模型见 unplaced.step。按 mates-input.json 约束定位后再验证。空间刚体求解共 {fit['dof']} 个自由度，局部雅可比矩阵秩 {fit['rank']}，最大加权残差 {fit['max_weighted_error']:.3g}。见 poses.json。" 
            if rd:
                detail=f"""## 工程复核

- 工况为 {cfg['power_kW']:g} kW，工况系数 {cfg['service']:g}。示例额定动载荷、许用应力和材料参数见 load-case.json。19 项预筛见 analysis.pdf 和 load-checks.csv。三根阶梯轴跨内最大挠度 {max(s['span_deflection_mm'] for s in strength['shafts']):.5f} mm，六只轴承中最短基本额定寿命 {min(b['L10h'] for b in strength['bearings']):,.0f} h。这些计算不构成生产许可或实际寿命承诺。
- {swept['moving']} 个运动实体，涉及 {swept['moving_pairs']} 对零件。固定轴刚性回转包络、同组相对位置和两级啮合分别检查。未检出超过阈值的包络冲突。未包含变形、偏心和装配误差。见 sweep.json 和 sweep-pairs.csv。

- 轴系定位方程求解后，对 STEP 执行 {study['mates']} 项同轴、轴向位置、键和滚动体定位检查。见 constraints.json 和 mates.csv。
- {study['chains']} 条最坏情况尺寸链见 chains.csv，组成环和偏差见 chain-terms.csv。演示值来源见 engineering.json，未经实物或制造公差确认。
- 三轴转速分别为 {', '.join(f'{n:g}' for n in study['rpm'])} r/min。输入轴转 {study['turns']} 圈后标记回到初始位置。motion.html 可拖动查看角度，motion.csv 记录三轴角度。
- 每对齿轮按一个齿距周期取 {study['meshes'][0]['samples']} 个位置。STEP 外轮廓离散后，两级采样最小距离分别为 {study['meshes'][0]['min_mm']:.6f}、{study['meshes'][1]['min_mm']:.6f} mm。该计算使用无载、理想匀速、居中的直齿轮横截面。它不代表加载后的接触、侧隙或整机连续无干涉。见 mesh-clearance.csv。
- 图幅、标题栏及明细表参考 GB/T 14689、GB/T 10609.1 和 GB/T 10609.2。仅检验项目模板中的几何和必填栏位，未逐条核对标准。签审栏留空。标准件仅使用基本尺寸，见 catalog.csv。"""
            (root/'report.md').write_text(f"""# 三维装配出图复核

{model_note}

{detail}

- 模型摘要 SHA-256 为 `{sha(root/'model.step')}`。世界坐标 mm，主视从 −Y 看，水平剖面 Z = {views['z']:g} 保留下方，纵剖面 X = {views['x']:g} 保留右侧。图纸比例 {style['scale']:g} 倍。
- 实体 {len(items)} 个，共 {stats['pairs']} 对。排除不相交包围盒后执行 {stats['boolean_checks']} 对实体求交，未发现公共体积大于 {VOLUME:g} mm³ 的零件对。见 intersection.csv 和 interference.json。静态检查不覆盖装配顺序、动态响应或制造公差。
- 两次剖切共 {checks['zones']} 个材料区。回读闭合边界、孔洞和面积，复核 {checks['lines']} 根兼容版剖面线。曲线离散用于填充和部分非圆投影，名义弦偏差 0.000035 mm。面积对照见 sections.csv。
- {checks['dimensions']} 个原生尺寸与 STEP 实测值比较，最大偏差 {checks['max_error_mm']:.3g} mm，数值校核限 0.0001 mm。显示值保留至多三位小数。见 dimensions.csv。文字框 {checks['labels']} 个，未检出文字碰撞或越框。字体 Noto Sans CJK SC，PDF 文字已转曲。
- DXF 双版均回读，审计无错误或自动修复。{checks['FreeCAD']} 未做GUI打开验证。请用 assembly-lines.dxf 查看兼容版，编辑填充用 assembly.dxf。两份 DXF 为纸面布局，提取实际尺寸时须注意视图比例。
- 故障注入 {len(failures)} 项，全部阻断。见 negative-tests.json。自动校核仅覆盖此处列明的项目，本图限设计复核，不能据此直接投产。

## 预览复核

待复核，禁止交付。
""")
            files={f.name:sha(f) for f in root.iterdir()}
            shutil.copytree(root,job/'pending')
            write(job/'gate.json',dict(state='REVIEW',files=files))
            print('REVIEW',job/'pending')
        except Exception as e:
            for k in ['repairs.json','sweep.json','load-checks.csv','strength.json','load-case.json','poses.json','interference.json','intersection.csv','freecad.json','freecad.log','render.log']:
                if (root/k).exists():shutil.copyfile(root/k,job/k)
            write(job/'gate.json',dict(state='BLOCKED',reason=str(e)))
            raise
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('job',type=Path)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--step',type=Path)
    src.add_argument('--recipe',type=Path)
    src.add_argument('--reducer',action='store_true')
    parser.add_argument('--teeth',type=int,nargs=4)
    parser.add_argument('--mates',type=Path)
    parser.add_argument('--load-case',type=Path)
    parser.add_argument('--engineering',type=Path)
    parser.add_argument('--render',action='store_true')
    for k in ('x','z'):parser.add_argument('--'+k,type=float)
    try:build(parser.parse_args())
    except Exception as e:print('BLOCKED',e,file=sys.stderr);sys.exit(2)
