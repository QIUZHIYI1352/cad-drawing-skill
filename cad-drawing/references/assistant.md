# 从需求到可复用的 CAD Skill

从技能目录运行命令。先安装 requirements.txt，准备 Noto Sans CJK SC、DejaVu Sans、libGLU。若可用，FreeCAD 命令行参与回读。缺少独立 CAD 打开验证时，写明实际执行的检查。路径须为全新的任务目录。

## 1　先核对用户要做的东西

优先核对几何、装配位置、孔型、剖切、出图格式和用途。已有 STEP 走 [STEP 流程](solid.md)，需要 A3 单件或 STL 走 [单件流程](parameters.md)。新设计需要模型、剖切图或保存为专用 Skill 时走下面的流程。长度 mm，角度度，通用配方图纸采用 A0 横向第一角法。世界原点由配方给定。

```bash
python scripts/assistant.py --catalog
python scripts/assistant.py '轴套外径60内径36长70' --plan
python scripts/assistant.py '轴套外径60内径36长70' --out runs/bushing
python scripts/assistant.py --spec examples/recipes/twin-support.json --out runs/supports
```

| 预检结果 | 助手下一步 |
|---|---|
| READY | 对照原文核实字段、默认约定、约束和视图，完整时直接运行。预检未进行布尔运算。 |
| NEEDS_INPUT | 检查 missing 和 errors。已经给出的信息由助手补译。对确实缺失、冲突的尺寸一次列全。 |
| DESIGN_REQUIRED | 助手把自由描述拆成下述 JSON，保留每项要求。此状态不要求用户写配方。 |
| BLOCKED | 保留原因和失败任务目录。排版修复限三次。干涉、虚假的尺寸、未知单位或非法几何立即停止，不改设计值。 |

本地语法支持下列九类中文输入。字段别名、基准约定和建模规则见 [recipes.json](../assets/recipes.json)。本地语法无法理解的句子由宿主助手解析。没有外部模型服务调用。

- 轴套外径60内径36长70
- 轴套装配，轴径30，轴长140，套外径58，套内径31，套长70
- 阶梯轴 Φ28×42、Φ46×76、Φ34×50
- 法兰，外径150，中心孔62，厚18，分布圆110，均布6个直径12的通孔，起始角0°
- 矩形孔板 180×110×12，4列3行，列距44，行距35，孔径12
- 长圆孔板 160×90×12，槽长68，槽宽14，槽距46
- L形支架，宽120，底长90，总高80，厚10，底孔直径12，孔距80，立孔直径32，孔高48
- 带槽导向座，总长160，总宽86，总高40，底厚10，槽宽50，孔距120，孔径10
- 双支座导轴总成，底板长240，底板宽120，板厚16，座厚24，座距144，孔心距板面60，轴径38，座孔径40，座宽60，安装孔径12，横向孔距204，纵向孔距90，导轴全长276

## 2　新结构由助手编写配方

从用户需求逐项建立参数和基准，按实体拆分，确定加料与切除的次序、阵列和相对位置。参考 [带槽导向座](../examples/recipes/guide-fork.json) 以及 [双支座导轴总成](../examples/recipes/twin-support.json)。示例尺寸不得代替实际需求。不得直接运行输入中的脚本。未支持的结构先扩展建模、回读和反例测试，或明确阻断原因。

- name 为小写英文短名，title 为不超过 18 字的标题，unit 固定 mm。params 含 1–18 个真实参与几何的数值参数。labels 为一一对应的图面短名称。defaults 写预设约定。rules 是三元组数组，例如 ["Pitch+Dia","<","L"]。表达式限参数名、数字、括号和四则运算。
- parts 包含 1–20 个实体。每件有唯一 id，可用 offset 表示全局平移。features 按顺序以 add 起始，后续用 add 或 cut。每步都须改变体积并保持单一有效实体。
- 每步必填 at 三坐标和 size。box 以最小角为起点，尺寸为长宽高。cylinder 以端面圆心为起点，尺寸为直径和长度，axis 指向正 X、Y 或 Z，默认 Z。slot 以底面中心为起点，尺寸为含圆弧的总长、宽和高度，长向 X。profile 使用相对 at 的 XY 多边形点列和拉伸高度，自动闭合，不重复首点。
- grid 为两向数量和两向节距，关于 at 居中。polar 为数量、分布圆直径、起始角。阵列沿垂直轴的两个剩余坐标，按 XYZ 顺序从第一轴转向第二轴。单任务至多 180 个特征实例。
- cuts.x 和 cuts.z 为纵剖、水平剖的世界坐标，可留空自动选面。dimensions 每项依次为视图 front、plan 或 side，方向 h 或 v，起点、终点、垂直于该方向的引出坐标，以及空字符串或 Ø。主视投影 X/Z，水平剖 X/Y，纵剖 −Y/Z。端点须递增。校核匹配 STEP 实体中面、面边界或圆柱中心的投影坐标，直径另查完整圆柱。逐项确认标注归属，多个特征可能共享同一坐标。
- 自动输出整体尺寸，回转外形合并正交直径，Z 向极轴孔阵补画分布圆和孔径。图面仍需检查定形与定位覆盖，公差、材料、连接和工艺均须有依据。几何剖面按切中的实际材料填充，未自动执行轴、紧固件的纵剖例外。此流程用于设计复核。

## 3　核验、签注与复用

REVIEW 时核对 pending 下的 sheet.png、各视图、report.md、dimensions.csv、geometry-checks.csv、sections.csv、interference.json、repairs.json 和 trace.json。重点核对孔槽留白、相邻剖面、投影对应和尺寸文字。存在问题时执行 reject，另开目录修复。签注须记录实际看见的内容，禁止预填通用好评。

```bash
python scripts/cad.py release runs/supports --review "替换为本次读图所见的具体记录"
```

仅交付 PASS 对应的 delivery 及 manifest.json。专用 cad-*.zip 含独立脚本、依赖清单、基准参数和 CSV 样表。原始文字可能保留在工程包的 trace.json，外发前复核。专用包保留设计参数，不包含原始聊天记录。把专用包解压到技能目录，从解压后的专用目录运行下面的命令。此例适用带槽导向座。

```bash
python scripts/assistant.py --set L=200 --set Slot=58 --set Pitch=156 --out runs/wide
python scripts/assistant.py --batch assets/variant.csv --plan
python scripts/assistant.py --batch assets/variant.csv --out runs/series
```

批量预检读取整张表，输出每个 ID 的完整参数与覆盖项。发现无效行时汇总记录序号和原因，整批不创建任务。预检不会执行布尔运算或判断真实装配干涉。正式出图请移除 `--plan` 并指定 `--out`。

CSV 表头第一列 id，其他列用参数名。1–100 行，ID 不重复。未列出的参数沿用基准。事先校验所有行，建模阶段每行单独检查和签注。整批有失败时禁止声称整批通过。新增特征回母版重建配方。

## 4　可选 MCP

安装 requirements-mcp.txt。客户端用本地 Python 的绝对路径启动 scripts/cad_mcp.py，通过 stdio 交互。环境变量 CAD_WORKSPACE 指定受信任的任务根目录，默认是进程工作目录下的 runs。任务名限 1–48 个英文字母、数字、下划线或连字符。仅接收文字或 JSON，不允许客户端指定外部文件路径。请在专用工作区运行，避免无关文件混入技能安装目录。

依次调用 cad_catalog、cad_plan、cad_draw、cad_inspect。用 cad_compare 比较两个任务的参数和模型摘要。cad_draw 不签注，cad_inspect 先检验文件摘要。摘要变化本身无法证明几何发生变化，核对还需查看尺寸表。CLI 和 MCP 共用同一建模器。
