# CAD Drawing Skill · 机械绘图与工程验收

**v1.6 · QIUZHIYI1352**

从一组尺寸或一份 STEP 装配体出发，生成可以重新计算、打开检查和追溯来源的机械图纸。项目起点是展开式二级减速器装配图中的漏线、缺少剖面填充和尺寸标注问题。现在每次出图都要留下参数、回读结果和人工复核记录。

[下载 Skill](downloads/cad-drawing-v1.6.zip) · [下载完整减速器工程包](downloads/RD012-G1-review.zip) · [安装和使用](cad-drawing/README.md) · [验收规则](cad-drawing/SKILL.md)

![展开式二级减速器水平剖视，展示传动轴、齿轮与轴承座](docs/rd012/plan.png)

## 先看一套真实算例

RD-012 是一台展开式二级直齿减速器。示例输入功率 3 kW、转速 960 r/min、总传动比 12。装配体包含 152 个实体。图册包含 25 张 A2 零件图、99 项原生标注与 67 个剖面填充分区。

| 查看内容 | 可核对的证据 |
| --- | --- |
| [A0 装配图](docs/rd012/assembly.pdf) | 两级中心距、轴承位置、装配剖面和明细 |
| [25 页零件图册](docs/rd012/workshop.pdf) | 轴、齿轮、箱体、端盖及定位套。另见[出图范围](docs/rd012/scope.csv) |
| [标注值与 DXF 回读值](docs/rd012/part-dims.csv) | 按零件、尺寸和比例列出偏差 |
| [局部应力与啮合间距](docs/rd012/verification.pdf) | 三个零件各两档网格，两个齿轮副各 721 个相位 |

![高速级大齿轮的端面投影、轴向全剖和技术要求](docs/rd012/G2.png)

## 安装

解压 [v1.6 安装包](downloads/cad-drawing-v1.6.zip)，将整个 `cad-drawing` 目录放入项目的 `.agents/skills/` 或个人的 `~/.agents/skills/`。保留 `SKILL.md`、模板及脚本的相对位置。重新打开会话，确认 Agent 能找到 `$cad-drawing`。

命令行使用 Python 3.12。Linux 上准备 DejaVu Sans、Noto Sans CJK SC 和 libGLU。可选安装 FreeCAD 命令行以独立回读模型和图纸。以下命令均从仓库根目录执行。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r cad-drawing/requirements.txt
python tools/test.py
```

### 从法兰开始

```bash
python cad-drawing/scripts/cad.py build cad-drawing/examples/flange.json --out runs/demo
```

打开 `runs/demo/flange/pending/preview.png` 和同目录的报告，检查外径、孔阵、文字和边界。首次构建只写入待审目录。实际看图后再按[放行流程](cad-drawing/README.md#直接运行)记录结论。重算时使用新目录，保留前次记录。

### 从 STEP 推断装配

```bash
python cad-drawing/scripts/solid/recognize.py cad-drawing/examples/fixture.step runs/nested --nest
```

脚本会创建缺失的父目录。输出目录已存在时会停止，以保留原结果。此例是单孔座、衬套与光轴，明确采用轴向居中和唯一配合链。复杂装配可去掉 `--nest` 查看候选特征，随后提供明确的约束。参见[空间装配](cad-drawing/references/verification.md)。

### 复算减速器

将工程包解压到 `example-project/`，保留 `base-F1/` 原有内容和校验清单。

```bash
python cad-drawing/scripts/solid/review.py runs/review --base example-project/base-F1
```

[复核指南](cad-drawing/references/review.md)列出了材料、安装偏差、计算方法和签注要求。完整流程需要独立的工作目录和足够内存。

## 能力边界

通用 STEP 分析输出候选几何关系。工程计算和成套零件图使用本项目的 RD-012 F1 模板。示例材料、配合、螺纹和工艺要求仍需工程确认。运动检查采用准静态模型，实体有限元未证明局部峰值收敛。示例经 FreeCAD 命令行回读，未做GUI打开验证。**仅供方案评审，未经签审不得加工。**

## 项目与来源

项目由 **QIUZHIYI1352** 发起并提出绘图需求、验收标准和迭代方向，使用 Codex 辅助开发与测试。项目保留了[上游技术研读记录](cad-drawing/references/github-learning.md)和[依赖清单](cad-drawing/requirements.txt)。第三方组件遵循各自的许可证。本仓库未授予额外的开源许可。

[版本校验值](downloads/SHA256SUMS) · [复测说明](docs/verification.md)
