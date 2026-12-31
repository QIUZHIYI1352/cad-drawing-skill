# 各版本入口与示例命令

以下命令均从 [Skill 根目录](../README.md) 运行。不同版本的图幅、参数和验证能力分别适用于各自入口。

## v1.7　通用 CAD 助手

```bash
python -m pip install -r requirements.txt
python scripts/assistant.py '矩形孔板 180×110×12，4列3行，列距44，行距35，孔径12' --out runs/plate
python scripts/assistant.py --spec examples/recipes/guide-fork.json --out runs/guide
```

先检查 pending/sheet.png、report.md、剖面与尺寸表，再执行签注。通过后在 delivery 找到 STEP、两版 DXF、PDF、PNG、校核证据和专用 Skill。七类内置中文语法之外，宿主助手可按几何特征组合新配方。需要跨项目复用时解压生成的专用包，安装依赖并修改参数。[使用说明、CSV 与本地 MCP](assistant.md)

原有 A3 法兰和孔板入口支持可选 STL、STEP 及矢量 PDF。以下版本说明均针对各自入口。

## v1.6　STEP 特征、装配推断、变形干涉、零件审阅图与实体有限元

见 [执行方法、模板范围与复核要求](review.md)。示例命令从当前目录运行，输出路径不能预先存在。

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

使用前先安装依赖和字体。[空间装配和工程计算](verification.md) 说明约束输入、工况参数、建模假设、检查与离线对比页。通用入口可用有向同轴、点、面及方向约束定位刚体。RD-012 F 系列另附三页 analysis.pdf、19 项工况校核及回转包络分组证据。示例不替代制造审签。

## v1.4　减速器运动与装配复核

```bash
python scripts/solid/test_mechanism.py
python scripts/solid/build.py runs/kinematics --reducer
```

E 系列在三维出图基础上提供可交互的 motion.html、装配定位检查、极值尺寸链、标准件选型表和参考国标样式的 A0 标题栏与明细表。运行前先安装依赖及 Noto Sans CJK 简体中文字体。参数、限制及放行流程见 [工程复核](engineering.md)。外部 STEP 仍走通用投影与静态干涉流程。

## v1.3　从完整 STEP 装配出图

新增 [三维装配执行规则](solid.md)。安装依赖后，可直接用自带的 STEP 或内置参数模型测试。默认执行静态干涉检查、主视消隐、两个真实剖切、原生标注、双版 DXF、PDF、PNG 及回读校核。

```bash
python scripts/solid/test_pipeline.py
python scripts/solid/build.py runs/sample --step examples/bearing-block.step
python scripts/solid/build.py runs/assembly --reducer
```

内置减速器可追加 --render 输出开盖图，需另装 Blender。通用 STEP 可用 --x 和 --z 指定切面，自动标注覆盖外形及部分实体跨度。通用入口不会自动推断设计配合和紧固件剖切例外。通用入口仅做静态干涉检查，不验证运动全周期或强度。构建只进入 REVIEW，查看预览和报告后按执行规则放行。

## v1.2 的变化

- 法兰与孔板生成 STEP 时，增加独立消隐投影检查，逐条对照 DXF 前视图的通孔隐藏线。
- 减速器开放同箱体三组齿数变型，修正定位销孔位数量，新增剖面逐行检查和图表核对。每套装配图自动执行 17 项故障注入。
- [GitHub 研读记录](github-learning.md) 列出参考源码、适用范围和测试入口。

## 中文装配图

RD-012 C 系列提供 A0 展开式二级减速器装配图、主视局部剖、A－A 水平全剖、B－B 输出轴纵剖、C 处放大、明细和配合表。使用说明、字体要求和执行边界见 [装配图执行规则](assembly.md)。

```bash
python scripts/assembly/test_train.py
python scripts/assembly/build.py runs/C1
python scripts/assembly/build.py runs/C2 --teeth 25 75 24 72
python scripts/assembly/build.py runs/C3 --teeth 25 75 27 69
```

默认 C1 为 20、80、24、72 齿，传动比 12。C2、C3 总传动比分别为 9 和 23/3。每个目录是独立任务。请查看生成目录下的 pending/sheet.png 和四个局部 PNG，再按说明复核放行。需要 FreeCAD 查看剖面时打开 RD012-C-lines.dxf。已装过旧版 的用户先备份自定义内容，再用完整目录更新。
