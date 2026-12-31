from pathlib import Path
import sys,shutil,os,subprocess,tempfile,hashlib,json,csv
import argparse
from train import configure,analyse
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='展开式二级减速器装配图')
    parser.add_argument('job',type=Path)
    parser.add_argument('--teeth',type=int,nargs=4,metavar=('Z1','Z2','Z3','Z4'))
    args=parser.parse_args()
    try:
        configure(args.teeth)
    except ValueError as err:
        parser.error('BLOCKED '+str(err))
from audit import validate,require
from drawing import style,P
from sheet import BOM,draw
from compat import expand
from crops import export
from tests import run
here=Path(__file__).resolve().parent
def save(f,data):f.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def table(f,items):
    with f.open('w',encoding='utf-8-sig',newline='') as fp:csv.writer(fp).writerows(items)
def freecad(out):
    exe=shutil.which('freecadcmd') or shutil.which('FreeCADCmd')
    if not exe:return '未检测到 FreeCAD，采用解析回读和预览检查。'
    answers=[]
    for name in ['RD012-C.dxf','RD012-C-lines.dxf']:
        log=out/(name+'.log')
        report=out/(name+'.json')
        report.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as home,log.open('wb') as f:
            result=subprocess.run([exe,str(here/'fc.py')],env={**os.environ,'CAD_CHECK_DIR':str(out),'CAD_FILE':name,'HOME':home},
                stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=120)
        require(result.returncode==0 and report.is_file(),'FreeCAD 运行失败或未生成本次报告 '+name)
        info=json.loads(report.read_text())
        require(info.get('ok') and info['DXF_shapes']>0,'FreeCAD 导入失败 '+name)
        warning=log.read_text(errors='replace')
        if 'Unsupported DXF features' in warning:
            require(name=='RD012-C.dxf' and "Entity type 'HATCH'" in warning and warning.count('Entity type ')==1,'存在不支持图元，查看导入日志')
            answers.append(f"{name} 导入 {info['DXF_shapes']} 个形状。当前 FreeCAD 命令行导入器跳过 HATCH，请使用兼容版。")
        else:answers.append(f"{name} 导入 {info['DXF_shapes']} 个形状，未报告不支持的图元。")
    return ' '.join(answers)
def build(job):
    job.mkdir(parents=True,exist_ok=False)
    try:
        with tempfile.TemporaryDirectory(dir=job) as tmp:
            out=Path(tmp)
            train=analyse(P)
            draw().saveas(out/'RD012-C.dxf')
            expand(out)
            subprocess.run([sys.executable,str(here/'plot.py'),str(out)],check=True)
            export(out)
            rows,stats=validate(out)
            stats['FreeCAD']=freecad(out)
            trials=run(out)
            save(out/'negative-tests.json',trials)
            save(out/'checks.json',stats)
            save(out/'parameters.json',P)
            save(out/'train.json',train)
            table(out/'gears.csv',[['齿轮','齿数','模数','分度圆 mm','齿顶圆 mm','齿根圆 mm','基圆 mm','理论端面重合度']]+
                  [[f'G{2*i+j+1}',g['teeth'][j],g['module'],g['pitch'][j],g['tip'][j],
                    g['root'][j],g['base'][j],g['contact']] for i,g in enumerate(train['stages']) for j in range(2)])
            save(out/'template.json',style)
            save(out/'repairs.json',['改为两个对角定位销，核对明细数量与图面','展开相邻零件剖面并增加轴承内外圈、滚道、密封与键槽',
                '补画轮辐减重孔背后的可见边、油池局部剖和螺孔末端','移动相交引线、轴名和尺寸文字并断开键槽处轴轮廓',
                '为跳过 HATCH 的读图程序增加逐条回读的裁切线版本'])
            table(out/'dimensions.csv',[['视图','尺寸代号','示例 mm','实测 mm','偏差 mm','判定']]+rows)
            table(out/'bom.csv',[['序号','名称','图号 / 规格','拟选材料','数量']]+[[i+1,*item] for i,item in enumerate(BOM)])
            table(out/'layers.csv',[['图层','ACI','线型','线宽 mm']]+[[k,c,l,w/100] for k,(c,l,w) in style['layers'].items()])
            table(out/'requirements.csv',[['要求','采用值','来源'],['对象','展开式二级圆柱齿轮减速器','用户要求'],
                ['修订','标注、剖面、漏线、明细及装配表达',P['revision']],['出图','A0 横向，第一角法，1:1，C 处 3:1，mm','设计示例'],
                ['零点','输入轴轴线与箱体宽度中面的交点，X 朝向输出轴，Y 向输入轴伸，Z 向上','A 版'],
                ['生产条件','缺少转矩、转速、工作制、寿命等，暂不定版','未提供']])
            table(out/'parameters.csv',[['项目','取值','来源']]+[[k,v,'演示设计'] for k,v in P.items()])
            (out/'report.md').write_text(f"""# RD-012 {P["revision"]} 版　二维装配图复核

A0 横向，第一角法，单位 mm。主图 1∶1，C 处 3∶1。图面坐标按各视图布置。机构原点在输入轴与箱宽中面交点。传动比 {train["stages"][0]["ratio"]} × {train["stages"][1]["ratio"]} = {train["ratio"]}。齿轮尺寸及无变位理论端面重合度见 gears.csv。中心距 125、168 mm。两级齿轮中心面相距 59 mm。

优先查看 RD012-C.pdf。编辑剖面选 RD012-C.dxf，填充不可见时选 RD012-C-lines.dxf。两份 DXF 的中文字体为 Noto Sans CJK，PDF 文字已转曲。plan.png、side.png、front.png 与 detail.png 为局部放大阅读用图。

| 检查 | 结果与依据 |
|---|---|
| 尺寸与图幅 | {len(rows)} 个原生尺寸按视图倍率复算，最大绝对偏差 {max(r[4] for r in rows):.3g} mm，数值校核上限 0.0001 mm，见 dimensions.csv |
| 剖面 | {stats['hatched']} 个闭合 ANSI31 填充，沿各条扫描线用多边形交点独立核查材料区间。兼容版逐端点比较 {stats['clipped']} 根裁切线 |
| 标注 | {stats['labels']} 个文字框检查，未检出越界、文字相交或文字压线。{len(BOM)} 个序号逐项对应明细与指引线，未检出编号引线互相穿越 |
| 漏线 | 直线、圆、圆弧、剖面区域、文字与尺寸块同预览复核后锁定的本版清单比对。此项能发现审阅版本之后的更改，不证明所有设计特征均已定义 |
| 图表一致性 | 核对两对齿轮的齿根、参数表和明细，复算标题栏传动比，核对轴承位置、4 个地脚孔、10 个合箱孔及 2 个对角定位销 |
| 文件 | 两份 DXF 经 ezdxf 解析，审计 0 错误、0 自动修复。PDF 纸幅与线宽检查通过 |
| 故障注入 | {len(trials)} 项负例全部阻断，见 negative-tests.json |

{stats['FreeCAD']} 未做GUI打开验证。

## 变更和限制

相较 B 版，已修正定位销图表数量不符，传动参数、轮体及标题栏随选定齿数组合重算。没有对应的减速器 STEP。轴承滚道、螺纹、油封、齿轮啮合及局部投影按装配图简化表达。端盖等按组列项，采购前须拆分。材料、公差、配合、油位和技术要求均为方案示例。输入转矩、转速、工况、寿命与润滑条件待定，未做全运动、强度、寿命、公差链及制造性验证。不得凭本图直接投产。

## 预览复核

待复核，禁止交付。
""",encoding='utf-8')
            files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
            shutil.copytree(out,job/'pending')
            save(job/'gate.json',dict(state='REVIEW',files=files))
            print('REVIEW',job/'pending')
    except Exception as e:
        save(job/'gate.json',dict(state='BLOCKED',reason=str(e)))
        raise
if __name__=='__main__':
    build(args.job.resolve())
