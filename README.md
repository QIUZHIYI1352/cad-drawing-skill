# CAD Drawing Skill

**用中文描述一个零件，拿到可复核的工程图。下一次改尺寸，复用同一份设计。**

v1.8.0 · [安装与试跑](#安装与试跑) · [九类中文输入](cad-drawing/references/assistant.md) · [STEP 装配](cad-drawing/references/solid.md) · [验收与测试](docs/verification.md) · [Skill 目录](cad-drawing/)

![用项目自带 STEP 投影绘制的法兰、双支座导轴总成和 L 形支架。各图独立缩放。](cad-drawing/references/showcase.svg)

> 用 $cad-drawing 画一个带槽导向座。总长 160，总宽 86，总高 40，底厚 10，槽宽 50，孔距 120，孔径 10，单位 mm。核对孔位和剖面，保存为可复用的 Skill。

这条请求使用[带槽导向座配方](cad-drawing/examples/recipes/guide-fork.json)。槽沿长度方向贯通，两个安装孔关于底面中心对称。程序按参数建模、回读 STEP、投影剖切，再比较图上尺寸和实体。复核放行后，交付目录包含模型、两版 DXF、PDF、PNG、尺寸对照表和专用 Skill。

| 从哪里开始 | 能得到什么 |
| --- | --- |
| [零件尺寸](cad-drawing/README.md#直接运行) | 轴套、阶梯轴、法兰、两种孔板、L 形支架和带槽导向座 |
| [装配关系](cad-drawing/examples/recipes/twin-support.json) | 轴套装配或双支座导轴总成，附实体干涉检查 |
| [现有 STEP](cad-drawing/references/solid.md) | 正投影、实体剖切、标注和干涉对清单 |
| [同族改型](cad-drawing/README.md#批量改型) | CSV 逐行预检、批量重算、每款独立复核 |
| [其他结构](cad-drawing/references/assistant.md) | 由宿主 Agent 拆解几何特征。无法核验的要求明确阻断 |

## 安装与试跑

以下命令适用于装有 Git 与 Python 3.12 的 Linux 环境。第一步仅拉取 Skill 和仓库根文件，跳过历史工程包。已经有完整仓库时，从仓库根目录直接运行预检命令。

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/QIUZHIYI1352/cad-drawing-skill.git
cd cad-drawing-skill
git sparse-checkout set cad-drawing tools
```

**先试参数。** 查看支持的字段、核对一件设计和两款改型。这三个例子只用 Python 标准库，不启动 CAD 内核，也不创建图纸。

```bash
python3 cad-drawing/scripts/assistant.py --catalog
python3 cad-drawing/scripts/assistant.py '带槽导向座，总长160，总宽86，总高40，底厚10，槽宽50，孔距120，孔径10' --plan
python3 cad-drawing/scripts/assistant.py --spec cad-drawing/examples/recipes/guide-fork.json --batch cad-drawing/examples/recipes/variants.csv --plan
```

**再出图。** 安装 DejaVu Sans、Noto Sans CJK SC 和 libGLU。可选安装 FreeCAD 用于命令行回读。预检状态为 READY 后运行以下命令。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r cad-drawing/requirements.txt
python cad-drawing/scripts/assistant.py '带槽导向座，总长160，总宽86，总高40，底厚10，槽宽50，孔距120，孔径10' --out runs/guide
```

**检查结果。** 打开 `runs/guide/pending/sheet.png`。在 A－A 剖面检查两孔是否留白、120 mm 尺寸界线是否从两个孔心引出。在 B－B 剖面检查 50 mm 槽宽和 10 mm 底厚，再对照 `dimensions.csv` 和 `report.md`。只有按[读图规则](cad-drawing/README.md#直接运行)签注得到 PASS 后才能交付。每次重算使用新目录。

**安装到 Agent。** 将完整的 `cad-drawing/` 复制到项目的 `.agents/skills/` 或个人的 `~/.agents/skills/`，让 Agent 使用装好依赖的解释器。也可以在仓库根目录运行 `python3 tools/check_release.py --write cad-drawing-v1.8.0.zip` 生成仅含当前 Skill 的安装包。

## 从一台减速器开始

项目起点是展开式二级减速器的漏线、缺少剖面填充和标注问题。一次复核中，图上的地脚孔距读数为 164 mm，两条尺寸界线却都偏离孔心 78 mm。现在程序同时核对尺寸读数、定义点与投影几何。[复核方法和边界](cad-drawing/references/audit.md)

```bash
python cad-drawing/scripts/solid/build.py runs/rd012 --reducer
```

内置 RD-012 使用 3 kW、960 r/min、总传动比 12 的演示工况。152 个实体参与静态干涉检查。选型、载荷和材料须由工程人员确认。专用[运动与强度复核](cad-drawing/references/verification.md)及[工艺图册与有限元](cad-drawing/references/review.md)限指定模型和工况。图纸用于方案评审，制造前需独立审签。命令行回读和 GUI 打开验证分开记录。

<details>
<summary>历史减速器图册与归档 · v1.6</summary>

![历史 RD-012 水平剖视图](docs/rd012/plan.png)

[历史装配图](docs/rd012/assembly.pdf) · [25 页工艺图册](docs/rd012/workshop.pdf) · [局部应力计算](docs/rd012/verification.pdf) · [范围说明](docs/rd012/scope.csv) · [历史校验值](downloads/SHA256SUMS)

这些文件只用于追溯旧版，当前出图请使用上面的命令。旧版下载包及历史图纸未随本次代码更新。

</details>

## 开发与验证

```bash
python tools/test.py
python tools/check_release.py
```

[独立打包和复测](docs/verification.md) · [本地 MCP](cad-drawing/references/assistant.md) · [Agent 执行规则](cad-drawing/SKILL.md) · [上游项目研读](cad-drawing/references/github-learning.md)

项目由 **QIUZHIYI1352** 发起并提出绘图需求、验收标准和迭代方向，使用 Codex 辅助开发与测试。第三方组件遵循各自的许可证。本仓库未授予额外的开源许可。
