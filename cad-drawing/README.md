# CAD Drawing Skill

用中文描述零件或装配，生成 **STEP 模型、带剖面和标注的工程图、尺寸对照表**。复核通过后，把设计保存为专用 Skill。下次改尺寸就能重新出图。

[安装](#安装) · [第一张图](#直接运行) · [批量改型](#批量改型) · [验收规则](references/audit.md) · [Agent 入口](SKILL.md)

![由三份示例 STEP 投影生成的法兰、双支座导轴总成与 L 形支架，独立比例](references/showcase.svg)

| 想画什么 | 可修改的示例 | 读图时看哪里 |
| --- | --- | --- |
| 法兰 | [6 × Ø12，分布圆 Ø110](examples/recipes/flange.json) | 孔阵起始角、中心孔、剖面留白 |
| 双支座导轴总成 | [轴径 38，支座间距 144](examples/recipes/twin-support.json) | 轴线、接触面、零件间干涉 |
| L 形支架 | [120 × 90 × 80](examples/recipes/angle-bracket.json) | 底孔间距、立孔高度、板厚 |

在已安装 Skill 的 Agent 中，可以直接说

> 用 $cad-drawing 画一个法兰。外径 150，中心孔 62，厚 18，分布圆 110，均布 6 个直径 12 的通孔，起始角 0°，尺寸单位 mm。先核对孔位和剖面，再给我工程图和可复用的法兰 Skill。

命令行内置法兰、矩形孔板、长圆孔板、L 形支架、轴套、阶梯轴、轴套装配、带槽导向座和双支座导轴总成九类中文语法。用 `python scripts/assistant.py --catalog` 查看字段。其他结构由 Agent 拆成[参数和几何特征](references/assistant.md)。必要尺寸缺失时先列出缺项。无法建模或核验的要求会阻断交付。

## 安装

使用 Codex 时，把完整的 `cad-drawing/` 放进项目的 `.agents/skills/` 或个人的 `~/.agents/skills/`。确认 `cad-drawing/SKILL.md` 可以直接访问，重新打开会话。只使用命令行时也可以直接进入本目录。

建议 Python 3.12。Linux 需要 DejaVu Sans、Noto Sans CJK SC 和 libGLU。可选安装 FreeCAD，并让 `freecadcmd` 在命令行可用。以下命令均从含有本文件的目录运行。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell 可直接用 `.venv\Scripts\python.exe` 替换下文的 `python`。使用 Agent 时也要指定装好依赖的解释器。

## 直接运行

先让程序列出七个参数。核对结果为 `READY` 后运行第二条命令。每次使用新的输出路径。

```bash
python scripts/assistant.py '法兰，外径150，中心孔62，厚18，分布圆110，均布6个直径12的通孔，起始角0°' --plan
python scripts/assistant.py '法兰，外径150，中心孔62，厚18，分布圆110，均布6个直径12的通孔，起始角0°' --out runs/flange
```

打开 `runs/flange/pending/sheet.png` 和局部视图。应看到 6 个相隔 60° 的通孔，首孔中心位于模型坐标 (55, 0) mm。核对 `dimensions.csv` 中的 Ø150、18、Ø62、Ø12、Ø110，再对照 `sections.csv` 和 `report.md` 检查剖面及填充。孔数和角度须另查模型与图面。

| 任务状态 | 下一步 |
| --- | --- |
| `BLOCKED` | 查明缺项、冲突或校验失败的原因，保留日志。 |
| `REVIEW` | 已生成待审文件。对照原始需求逐张读图。发现错漏就驳回。 |
| `PASS` | 核对 `delivery/manifest.json` 后分享本次 `delivery/`。其中含模型、两版 DXF、PDF、PNG、验收证据和 `cad-flange.zip`。 |

<details>
<summary>如何记录复核结论</summary>

按[验收清单](references/audit.md)检查。将真实观察写入环境变量 REVIEW_NOTE，或把发现的问题写入 OBSERVED_PROBLEM。根据结论只执行其中一条。

```bash
python scripts/cad.py release runs/flange --review "$REVIEW_NOTE"
python scripts/cad.py reject runs/flange --reason "$OBSERVED_PROBLEM"
```

A3 流程的路径形如 `runs/demo/flange`，预览名为 `pending/preview.png`。批处理对每个子目录单独复核。复核失败后保留原任务，更正并另建目录。工程包可能含原始需求，外发前核对内容。

</details>

## 批量改型

同一份[带槽导向座配方](examples/recipes/guide-fork.json)，换一张 [CSV 表](examples/recipes/variants.csv)就能出两款。未列出的尺寸沿用配方。

| 任务 | 总长 L | 槽宽 Slot | 孔距 Pitch |
| --- | ---: | ---: | ---: |
| narrow | 150 | 46 | 110 |
| wide | 200 | 58 | 156 |

```bash
python scripts/assistant.py --spec examples/recipes/guide-fork.json --batch examples/recipes/variants.csv --plan
python scripts/assistant.py --spec examples/recipes/guide-fork.json --batch examples/recipes/variants.csv --out runs/series
```

预检通过后再执行第二条命令。分别打开 `runs/series/narrow` 和 `runs/series/wide` 复核。任一款放行后，解压其 `cad-guide-fork.zip`，在解压后的专用 Skill 目录安装依赖，即可保留结构、重算尺寸。

```bash
python scripts/assistant.py --set L=190 --set Slot=54 --set Pitch=146 --out runs/next
```

## 已有 STEP 或需要装配图

| 任务 | 从本目录运行 |
| --- | --- |
| [STEP 投影、剖切与静态干涉](references/solid.md) | `python scripts/solid/build.py runs/sample --step examples/bearing-block.step` |
| [展开式二级减速器示例](references/engineering.md) | `python scripts/solid/build.py runs/rd012 --reducer` |
| [指定装配约束](references/verification.md) | `python scripts/solid/build.py runs/fixture --step examples/fixture.step --mates examples/fixture.json` |
| [A3 法兰与孔板，可选 STL](references/parameters.md) | `python scripts/cad.py build examples/flange.json examples/plate.json --out runs/demo` |
| [运行回归测试](references/audit.md) | `python scripts/run_tests.py` |

**适用范围**　通用配方采用 A0 第一角法，A3 单件采用第三角法。默认长度 mm、角度 °。外部 STEP 的几何投影和干涉检查无法确定全部设计配合。减速器的载荷、运动及有限元示例有专门的输入条件。当前输出用于设计复核，制造前仍需审签。暂不支持 DWG。命令行回读与 GUI 打开验证分别记录。

**v1.8.0** · [配方与本地 MCP](references/assistant.md) · [零件审阅及有限元](references/review.md) · [历版命令](references/versions.md) · [项目研读记录](references/github-learning.md)
