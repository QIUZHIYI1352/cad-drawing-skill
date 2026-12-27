# v1.5　空间装配与工程计算

## 入口与验证范围

所有命令从 Skill 根目录执行。首次使用先安装 requirements.txt 及 Noto Sans CJK SC。使用新的任务目录。外部 STEP 走空间装配入口，内置 F 系列减速器走专用载荷、运动复核入口。两套流程都保留 CAD 回读、预览和人工签注步骤。

```bash
python scripts/solid/tests_design.py
python scripts/solid/build.py runs/fixture --step examples/fixture.step --mates examples/fixture.json
python scripts/solid/build.py runs/F1 --reducer --load-case assets/load-case.json --engineering assets/engineering.json
```

外部 STEP 不提供 --mates 时保留输入位置。含未知机构、斜齿、轴向载荷、变速工况或需要设计签审时，必须补充对应模型、标准和证据。

## 空间装配

示例的 fixture.step 中轴与衬套初始位置、方向均与座体不同。将座体固定，另外两个实体各有三个位移和三个旋转自由度。fixture.json 中 ground 和约束的 a、b 使用导入后的名称。名称为三位导入序号、下划线及 STEP 叶节点名，多实体零件按实体拆分。所有点是初始 STEP 世界坐标，单位 mm，方向向量非零。写入的矩阵按列向量作用，先旋转后平移。

| type | 所需字段（另有 a、b） | 约束 |
|---|---|---|
| point | pa、pb | 两个点重合 |
| align | da、db | 两个方向同向，反向时先翻转一个输入向量 |
| coaxial | pa、pb、da、db | 有向轴线同轴，允许沿轴滑动、绕轴转动 |
| plane | pa、pb、da、db、offset | 法向同向，A 点减 B 点在 B 法向上的投影为 offset |

向量以三个数的数组表示。求解器从输入姿态出发，采用旋转向量参数化与非线性最小二乘。方向差乘 100 mm 归一化。最大加权残差须低于 0.000001，且局部雅可比矩阵满列秩，否则阻断。数值求解不能保证全局唯一，精确反向等奇异初值需检查。轴对称件仍须指定时钟方向才能完全定位。结果包含 unplaced.step、mates-input.json、poses.json 和 model.step。检查导入后实体数量、包围盒、体积、静态干涉及投影。STEP 只保存定位结果，重新求解须保留 JSON。

## F 系列回转检查

152 个实体包含 80 个固定件与 72 个运动件。逐对分类见 sweep.json 和 sweep-pairs.csv。固定件及刚性同组相对位置沿用静态结果，包括理想等间隔球组。不同轴系用轴向范围、径向包络筛查。分段轴的轴径由 STEP 圆柱面提取，齿轮按齿顶圆柱，键按最大回转半径，滚动体取环形圆柱包络。可能与静止件相交的回转包络再做布尔运算。包络冲突会被阻断，包络包含部分空隙，不能仅凭包络重叠判定实物必撞。两对啮合轮另用齿距周期和邻帧位移上界。仅适用本装配的零件命名、拓扑、固定轴心及简化轴承。未联立弹性、偏心、公差或热变形。

## 载荷配置和计算约定

复制 assets/load-case.json，明确在 source 中注明功率、材料、厂商额定动载荷及阈值来源，输入转速在 engineering.json。所有数值都为模板演示假设。若缺实际参数，限示例使用。P 为 kW，n 为 r/min，K 为工况系数。计算采用 N、mm、MPa。

- 传动效率假设 100%。各轴设计扭矩 T = 60 × 10⁶ × K × P / (2π |n|)，单位 N·mm。切向力 Ft = T / r，径向力 Fr = Ft tan α。两啮合点分别作用于齿宽中面，不考虑自重、轴向力和外接皮带轮载荷。
- 轴按名义实心阶梯圆截面，两轴承中心简支。Euler–Bernoulli 梁单元分别求两个横向平面，节点设在变径、支承和齿轮作用点。用三次 Hermite 形函数合成挠度并求跨内极值，端部悬臂的峰值另列于 strength.json。独立平衡反力差须小于 0.00001 N。
- 弯曲应力为 32 Kb M/(π d³)，扭剪应力为 16 Kt T/(π d³)。屈服安全系数取屈服强度除以 von Mises 等效应力。疲劳按全反复弯曲、稳态扭转，Goodman 利用率为弯曲应力除以修正疲劳极限，加上 √3 倍扭剪应力除以抗拉强度。安全系数取最大利用率倒数。未计局部孔槽柔度和三维应力集中。
- 标准 20° 直齿传动按较窄齿宽 b。Lewis 齿根弯曲取 Ft/[πbm(0.154−0.912/z)]。赫兹压力取 √[Fn E'/(πbR')]，Fn = Ft/cos α，同材质 E' = E/[2(1−ν²)]，R' = r1 r2 sin α/(r1+r2)。仅作简化单齿筛查，未按完整齿轮承载能力标准计算。
- 球轴承按纯径向载荷，等效动载荷为合支承反力。L10h = 10⁶(C/P轴承)³/(60 |n|)。此为 90% 可靠度基本额定寿命。未修正润滑、污染、温度、游隙与载荷谱。不可据此给出整机寿命承诺。

核对 analysis.pdf 三页、beam.csv、bearings.csv、strength.json 及 load-checks.csv。19 项限值仅为本示例的筛选条件。超过限值时保留检查数据并阻断 CAD 交付。禁止为过关调低设计需求。

## 离线对比

在实际复核并放行以后生成单独的工况对比页，输出到新文件。

```bash
python scripts/solid/compare.py runs/F1/delivery cases.html
```

工具首先核对交付清单摘要。按固定几何和线性静载假设，定义载荷倍率 q = 功率倍率 / 转速倍率。挠度和齿根应力乘 q，赫兹压力乘 √q，安全系数除以 q，寿命除以 q³ 和转速倍率。页面不更新 CAD。选定新工况后必须重新构建，不能据交互预览签发图纸。
