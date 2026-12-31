# CAD 参数化绘图与验收　v1.7.1

适用于支持 SKILL.md、能运行 Python 并查看本地图片的 Agent。安装依赖后，从当前技能目录运行。

[验收范围和回归测试](references/audit.md) · 全量复测运行 `python scripts/run_tests.py`。

## v1.7　通用 CAD 助手

```bash
python -m pip install -r requirements.txt
python scripts/assistant.py '矩形孔板 180×110×12，4列3行，列距44，行距35，孔径12' --out runs/plate
python scripts/assistant.py --spec examples/recipes/guide-fork.json --out runs/guide
```

先检查 pending/sheet.png、report.md、剖面与尺寸表，再执行签注。通过后在 delivery 找到 STEP、两版 DXF、PDF、PNG、校核证据和专用 Skill。七类内置中文语法之外，宿主助手可按几何特征组合新配方。需要跨项目复用时解压生成的专用包，安装依赖并修改参数。[使用说明、CSV 与本地 MCP](references/assistant.md)

原有 A3 法兰和孔板入口支持可选 STL、STEP 及矢量 PDF。以下版本说明均针对各自入口。

## v1.6　STEP 特征、装配推断、变形干涉、零件审阅图与实体有限元

见 [执行方法、模板范围与复核要求](references/review.md)。示例命令从当前目录运行，输出路径不能预先存在。

```bash
python scripts/solid/test_review.py
python scripts/solid/recognize.py examples/fixture.step runs/nested --nest
python scripts/solid/review.py runs/G1 --base base-F1
```

第三条命令读取配套工程包中的 base-F1 目录。也可指定自己的已签注 RD-012 F1 基础任务。输出 25 页 A2 工艺审阅图册、单件 STEP 与 DXF、两级带偏差齿廓复核、扩张包络复核和三个零件的双网格计算。此流程仅用于方案审阅。通用 STEP 使用 recognize.py 分析候选几何，复杂装配仍需指定约束。

## v1.5　六自由度装配、回转干涉、强度与轴承寿命

```bash
python scripts/solid/tests_design.py
python scripts/solid/build.py runs/F1 --reducer
python scripts/solid/build.py runs/fixture --step examples/fixture.step --mates examples/fixture.json
```

使用前先安装依赖和字体。[空间装配和工程计算](references/verification.md) 说明约束输入、工况参数、建模假设、检查与离线对比页。通用入口可用有向同轴、点、面及方向约束定位刚体。RD-012 F 系列另附三页 analysis.pdf、19 项工况校核及回转包络分组证据。示例不替代制造审签。

## v1.4　减速器运动与装配复核

```bash
python scripts/solid/test_mechanism.py
python scripts/solid/build.py runs/kinematics --reducer
```

E 系列在三维出图基础上提供可交互的 motion.html、装配定位检查、极值尺寸链、标准件选型表和参考国标样式的 A0 标题栏与明细表。运行前先安装依赖及 Noto Sans CJK 简体中文字体。参数、限制及放行流程见 [工程复核](references/engineering.md)。外部 STEP 仍走通用投影与静态干涉流程。

## v1.3　从完整 STEP 装配出图

新增 [三维装配执行规则](references/solid.md)。安装依赖后，可直接用自带的 STEP 或内置参数模型测试。默认执行静态干涉检查、主视消隐、两个真实剖切、原生标注、双版 DXF、PDF、PNG 及回读校核。

```bash
python scripts/solid/test_pipeline.py
python scripts/solid/build.py runs/sample --step examples/bearing-block.step
python scripts/solid/build.py runs/assembly --reducer
```

内置减速器可追加 --render 输出开盖图，需另装 Blender。通用 STEP 可用 --x 和 --z 指定切面，自动标注覆盖外形及部分实体跨度。通用入口不会自动推断设计配合和紧固件剖切例外。通用入口仅做静态干涉检查，不验证运动全周期或强度。构建只进入 REVIEW，查看预览和报告后按执行规则放行。

## v1.2 的变化

- 法兰与孔板生成 STEP 时，增加独立消隐投影检查，逐条对照 DXF 前视图的通孔隐藏线。
- 减速器开放同箱体三组齿数变型，修正定位销孔位数量，新增剖面逐行检查和图表核对。每套装配图自动执行 17 项故障注入。
- [GitHub 研读记录](references/github-learning.md) 列出参考源码、适用范围和测试入口。

## 中文装配图

RD-012 C 系列提供 A0 展开式二级减速器装配图、主视局部剖、A－A 水平全剖、B－B 输出轴纵剖、C 处放大、明细和配合表。使用说明、字体要求和执行边界见 [装配图执行规则](references/assembly.md)。

```bash
python scripts/assembly/test_train.py
python scripts/assembly/build.py runs/C1
python scripts/assembly/build.py runs/C2 --teeth 25 75 24 72
python scripts/assembly/build.py runs/C3 --teeth 25 75 27 69
```

默认 C1 为 20、80、24、72 齿，传动比 12。C2、C3 总传动比分别为 9 和 23/3。每个目录是独立任务。请查看生成目录下的 pending/sheet.png 和四个局部 PNG，再按说明复核放行。需要 FreeCAD 查看剖面时打开 RD012-C-lines.dxf。已装过旧版 的用户先备份自定义内容，再用完整目录更新。

## 安装

1. 解压后保留完整的 cad-drawing 目录结构。使用 Codex 时可将它放到项目的 `.agents/skills/cad-drawing/` 或个人的 `~/.agents/skills/cad-drawing/`，确认目录下直接包含 SKILL.md。重新打开会话使其被发现。其他客户端按其技能目录约定放置。
2. 准备 Python 3.12、DejaVu Sans 字体及可写工作目录。以下命令在 cad-drawing 目录运行。需要在该虚拟环境中运行 Agent 的绘图命令，或将命令中的 python 换成虚拟环境的解释器绝对路径。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/test_cad.py
```

Windows PowerShell 可使用 `.venv\Scripts\python.exe` 直接运行 pip 和绘图脚本。已实测环境为 Linux、Python 3.12、ezdxf 1.4.5、CadQuery 2.7.0 和 FreeCAD 1.0.0。FreeCAD 为可选的第二道导入验证，需单独安装并使 freecadcmd 可执行。未安装时日志会注明。测试包含预期的 BLOCKED 输出，以末尾 unittest 的 OK 和退出码为准。

## 调用示例

> 用 $cad-drawing 画一件 FL-120 法兰。外径 120，厚 14，中心通孔直径 46，在直径 90 的节圆上均布 8 个直径 10 的通孔，起始角 22.5°。单位 mm，公差 +/-0.10 mm，备注 REMOVE BURRS。请给 DXF、STEP、STL、PDF、PNG 和验收报告。

> 用 $cad-drawing 批量生成 PL-180 和 PL-200 两块矩形孔板。两块板宽分别为 180 和 200，均高 110、厚 12。居中 4 列 3 行，横向间距 44，纵向间距 35，通孔直径 12。单位 mm，公差 ISO 2768-m，备注 BREAK SHARP EDGES。生成 DXF 和 PNG，逐件复核。

## 直接运行

```bash
python scripts/cad.py build examples/flange.json examples/plate.json --out runs/v1
```

生成后打开 `runs/v1/flange/pending/preview.png` 和 report.md，逐项对照原始输入。对孔板做同样检查。没有复核前请勿分发 pending 文件。实际查看后再执行如下命令，替换引号内的文字。每个变型单独执行。

```bash
python scripts/cad.py release runs/v1/flange --review "填写实际核对的尺寸、孔位、文字和图框观察结果"
```

复核失败用 `reject` 配合 `--reason` 写明问题。已发布文件在各自的 delivery 目录，清单为 manifest.json。build 成功只表示待复核，release 成功才表示放行。失败返回码为 2。为避免混入旧图，同名任务目录禁止覆盖。再次改型请更换输出目录。

故障演示可以运行 `python scripts/cad.py build examples/blocked.json --out runs/negative`。孔距外边界为 −2 mm，预期阻断，无 CAD 文件。参数和业务前置错误直接阻断。生成或排版失败时先初试，再做最多三轮修复，若仍失败则不发布。

## 范围

[参数契约](references/parameters.md) 列出全部字段和默认值。[验收与扩展](references/acceptance.md) 说明实际校核项、阈值与扩展办法。当前不含 DWG、任意复杂零件自动建模或任意中文排版。自动脚本不操作 GUI。没有实际 GUI 记录时，必须声明“未做GUI打开验证”。样例的尺寸、公差与技术要求仅作演示。
