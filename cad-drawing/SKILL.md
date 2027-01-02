---
name: cad-drawing
description: 根据中文需求、尺寸表、草图或 STEP 生成和复核机械 CAD 图纸。用于参数化零件、装配投影、剖切标注、干涉检查、DXF 与 STEP 交付、批量改型和保存可复用的专用 Skill。含法兰、孔板、轴套、减速器与工程校核示例。
---

# CAD 绘图执行

目标是把需求转换为经过回读与预览复核的文件。用户要求出图时，实际运行生成器，交付成品和证据。只要求制定方案或检查时遵守用户范围。

每次签注前阅读 [验收范围与回归用例](references/audit.md)。核对标注的定义点、特征归属和图面覆盖。记录真实观察。任何未解决的偏差都应驳回，禁止用 release 记录否定意见或直接编辑验收清单。

## 先选入口

| 输入与目标 | 优先入口 | 适用规则 |
| --- | --- | --- |
| 新零件、装配、同族改型或保存专用 Skill | `scripts/assistant.py` | [配方与批处理](references/assistant.md)，A0 第一角法 |
| 已有 STEP，需投影、剖切或查干涉 | `scripts/solid/build.py --step` | [三维出图](references/solid.md)，保持用户模型 |
| STEP 特征识别、配合候选或零件工艺审阅 | `scripts/solid/recognize.py` 或 `review.py` | [识别与审阅](references/review.md)，后者限指定 F1 任务 |
| 展开式二级减速器示例 | `scripts/solid/build.py --reducer` | [运动与尺寸链](references/engineering.md)，载荷另读[工程计算](references/verification.md) |
| A3 法兰、孔板或其 STL | `scripts/cad.py build` | [单件参数](references/parameters.md)，A3 第三角法 |
| 指定 RD-012 C 系列二维图 | `scripts/assembly/build.py` | [装配规则](references/assembly.md)，A0 第一角法 |

先确定用途、原始模型和要求的文件格式。多项要求共同适用时合并检查。下文的 A3 参数和示例命令仅适用于 A3 单件。所有入口均须执行输入核对、重算与读图门禁。未明确图幅和基准时记录所用模板及其默认值。

## 新设计和专用 Skill

用户描述不同零件或装配、要求新建可复用 Skill 或同族改型时先读 [通用助手与建模配方](references/assistant.md)。先核实用途、基准、几何和必须交付的格式。用户只需描述意图。用 `python scripts/assistant.py --catalog` 查可用字段，单件用 `--plan` 预检，批量用 `--batch 文件.csv --plan` 逐行核对。READY 只表示预检通过，须继续建模和读图。解析不了的条款由你逐项解释和映射，切勿忽略。超出内置九类时主动将需求分解成零件、特征、约束、剖面和标注，创建独立 JSON 配方。缺失的设计条件集中列出。禁止直接拿示例数值代替需求。

确认映射后执行 scripts/assistant.py 加中文请求或 --spec 配方路径和 --out 新任务目录。此入口使用 A0 第一角法，默认 mm、度。读回 STEP、检查干涉、剖面材料区与标注，实际查看 PNG 后按门禁签注。只分发通过验收的 delivery，包含专用 Skill 压缩包。原有 STEP、专门的减速器复核、A3 二维和 STL 需求按下列相应入口执行。不同入口的图幅、示例值和交付范围不可混用。

## 装配和工程计算的附加要求

涉及识别孔、键槽、轴肩、螺纹、轴承座、自动推断约束、受载运动间距、零件图册或实体应力时先读 [特征与工艺审阅](references/review.md)。对外部 STEP 优先执行 recognize.py。仅用户接受单链圆柱件居中假设时启用 --nest。候选与实测分列。仅对已签注 RD-012 F1 使用 review.py。检查图册全部页面和网格敏感性，执行 audit_parts.py，复核签注后仅分享 reviewed 内的审阅材料。严禁将其作为生产图或全工况验证报告。

涉及空间装配、干涉、变形、载荷、强度或寿命时先读 [空间装配和工程计算](references/verification.md)。外部 STEP 配合 --mates 与约束文件求解，内置减速器使用 --reducer 和 --load-case。实际载荷及额定值缺失时，仅演示可用显式标注的模板参数。检查 analysis.pdf、sweep.json 和 19 项限值。局部求解不得宣称能自动识别全部配合，刚性包络不得当作柔性瞬态仿真。

涉及齿轮运动、装配定位、轴承或平键、尺寸链、国标样式排版时先读 [工程复核](references/engineering.md)。RD-012 F 系列内置示例须核对 engineering.json 的转速和偏差来源、实际标准件选型、尺寸链下限和运动方向。已有模型不得替换成示例。区分静态整机、无载齿形运动、制造与载荷验证，不得把项目排版检查宣称为国标认证。

三维装配、自动投影、自动剖切、自动标注或干涉检查优先读 [三维装配执行规则](references/solid.md)。已有 STEP 使用 `python scripts/solid/build.py NEW_JOB_PATH --step MODEL.step`。需要内置减速器三维示例使用 `python scripts/solid/build.py NEW_JOB_PATH --reducer`。先执行实体求交，再由 STEP 回读结果出图。检查被阻断的干涉对并保留记录，不得以简化二维图或仅包围盒检测代替。区分静态干涉与运动全周期检查。

机械装配图必须先读 [装配图执行规则](references/assembly.md)。先列零件与视图对应关系、装配尺寸链、剖切位置、填充材料区和图层，再生成完整图样。装配验收包括漏线、剖面分区、装配关系、投影对应、标注覆盖、序号与明细。只检查尺寸和文件合法性不足以放行。

仅需旧版二维 RD-012 C 系列或配合表示例时使用 `python scripts/assembly/build.py NEW_JOB_PATH --teeth Z1 Z2 Z3 Z4`。查阅装配图执行规则中的 C1、C2、C3 组合。用户未指定齿数且仅要求示例时可用默认 C1，明确记录默认齿数。其他齿数组合须新建并验证，禁止擅自取近似档。该系列采用 A0、第一角法、主图 1∶1、C 处 3∶1、中文图面。单件默认值和 build 参数不适用于此入口。逐张复核后共用 release 和 reject。新方案须补专用出图与验收，禁止把示例参数冒充用户输入。原生 DXF 的 HATCH 遇到导入警告时须同时提供经回读的线段版和矢量 PDF，分别说明验证结果。

## 1　明确输入

- 按选定入口记录原始需求、参数与映射。A3 单件先读 [参数契约](references/parameters.md)，每个改型使用一个 UTF-8 JSON 文件。对照原文确认图号、零件、定形和定位尺寸、孔型、基准、比例、单位、制造公差、技术要求和格式，区分输入、推导和模板默认值。附要求核对表，无需为已明确的要求重复询问。
- 长度默认 mm，角度默认度。以下坐标约定适用于 A3 横向第三角法单件。O 是俯视中心，底面 Z=0，+X 向右，+Y 向上，+Z 朝观察者，起始角自 +X 逆时针。使用其他基准须明确变换并验证。示例数值只供测试。
- 图像只用于识别特征和标出的尺寸。无标尺时不得测像素推断实际尺寸。缺失必要参数或互相矛盾时一次列全，标明需要确定的基准或单位，阻断依赖这些信息的出图。请求生产图且缺公差、技术要求或适用标准时先澄清。
- 锁定所选模板及版本。A3 单件使用 [A3 模板](assets/a3.json)。默认制造公差为未指定。数值校核容差绝不能写成制造公差。模板中的字段才可默认，记录到 parameters.csv。法律、行业或企业标准的符合性须有可核查的依据。
- A3 单件参数化模板支持同心通孔法兰、居中矩形通孔阵列板。遇到新结构、额外剖视、特殊公差、DWG 等需求，先按 [扩展与门禁](references/acceptance.md) 补建模、回读、证据和测试。保留用户要求，禁止简化成最相似的模板。缺少工具或无法验证时列明阻断项。

## 2　生成与重算

将本文件所在目录记为 SKILL。用已安装依赖的 Python 执行。初次使用见 [安装说明](README.md)。工作文件放在项目内新目录，保留输入和历次记录。下方为 A3 示例，SKILL 和 JOB 分别指向技能目录和工作目录。配方及 STEP 入口的任务目录就是指定的输出路径，批量任务逐件取其子目录。

```bash
python "$SKILL/scripts/cad.py" build "$JOB/part.json" --out "$JOB/run-01"
```

可在 build 后追加多个不同文件名的 JSON。按文件名逐件判断状态。改变需求后更改参数表，重新完整生成到新目录。禁止直接拖动模型、改标注数字、删除失败项或降低门槛。检查进程退出码以及每件的 gate.json。

- BLOCKED 或异常退出时只报告失败、日志、修复记录与未决项。输入缺失、几何冲突、不可用格式在建模前阻断。对支持自动排版修复的入口，初试后最多重排三轮，提前通过则停止。排版以外的错误要诊断根因，尝试有针对性的修复，每轮重新跑全量校核，记录策略和结果。相同错误的反复执行不能冒充已修复。
- REVIEW 表示脚本已通过。pending 是内部复核目录，不能对外提供。按入口检查 request.json、trace.json 或原始 STEP 和工况记录是否忠实覆盖用户要求，核对 requirements.csv、parameters.csv、layers.csv、dimensions.csv、checks.json 与 report.md，逐项检查主尺寸、阵列、基准标注和约束证据。未提供的能力不得记为通过。
- 有目标 CAD 环境且任务要求指定软件时，实际打开导出件并记录软件版本、日志或截图。无 GUI 时用解析回读、PNG 和日志，明确写“未做GUI打开验证”。用户明确要求 GUI 实验而无法执行时阻断。

A3 单件含 STEP 时，必须查看 checks.json 中的 STEP 消隐复核和 dimensions.csv 的 HLR 记录。C 系列装配图则复核 train.json、gears.csv 与标题栏、明细及各视图中的实际轮体，检查剖面边界、销位及合箱孔。该项独立通孔隐线校核限于 A3 法兰与孔板。配方和三维装配另按对应规则核对轮廓覆盖与标注。新结构先读 [源码研究与适用范围](references/github-learning.md)，超出范围必须补独立校核。

## 3　读图与放行

A3 单件实际打开 pending/preview.png。通用配方和装配图实际打开 pending/sheet.png 和各分区放大图。放大检查文字、直径符号、箭头、线型、隐藏线、中心线、引线、尺寸界线、图框、比例和标题栏。检查定形与定位信息，无重标或漏标。PDF 输出来自同一矢量图，复核其纸幅、字体转曲和线宽。有 DWG 或其他转换时逐件回读并比较预览。不能查看预览就停在 REVIEW。

发现压线、越界或证据冲突时运行 reject，记录原因，修复后在新的 run 目录重建。以下命令中的 "$JOB/run-01/part" 要替换为含 gate.json 的实际任务目录。读图问题至少尝试三轮实质修复，提前通过则停止。仍有问题只交付失败说明。禁止修改用户尺寸来避让。

```bash
python "$SKILL/scripts/cad.py" reject "$JOB/run-01/part" --reason "$OBSERVED_PROBLEM"
```

检查全部通过后，把具体观察写入 REVIEW_NOTE，包含实测特征和版面结论。只有真正看过图的 Agent 或复核者可执行以下命令。

```bash
python "$SKILL/scripts/cad.py" release "$JOB/run-01/part" --review "$REVIEW_NOTE"
```

核对 PASS、delivery/manifest.json 与文件清单。只分享本次通过的 delivery 目录，附可下载的 CAD、预览和验收材料。批次含失败项时逐项报告，整批验收要求下不得部分放行。答复写明所用默认值、精度、已做验证、未做验证、局限及重算入口。不得将脚本通过表述为取得生产批准。
