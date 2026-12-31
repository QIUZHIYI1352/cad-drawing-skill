# GitHub 项目研读记录

## v1.7.1　让读者可以复现第一张图

- [CadQuery 快速入门](https://cadquery.readthedocs.io/en/latest/quickstart.html)和 [build123d](https://github.com/build123d/build123d) 把建模步骤和可见结果放在一起。本项目用三份自带配方的 STEP 投影制作示例图，读者可对照尺寸和模型。三张图的缩放比例各自独立。
- [Anthropic Skills](https://github.com/anthropics/skills) 将任务入口和详细参考资料分开。[Vercel Skills](https://github.com/vercel-labs/skills) 展示了如何从一条命令进入使用流程。这里将入口选择表放入 [SKILL.md](../SKILL.md)，[快速上手](../README.md) 用法兰说明预检、出图、复核与复用，再用两行 CSV 演示改型。

以上为文档组织方式的参考。示例配方、插图与验收数据均来自本项目。

## v1.2　源码研读与改动

本次查看了下方四个项目的源码，其中 CadQuery、ezdxf 还查看了相应测试。以下仅记录参考方法和本地实现范围。没有把上游源码打包，也没有据此宣称实现了完整 TechDraw 或齿轮设计功能。

## 一　从实体检查漏线

FreeCAD TechDraw 将可见边、隐藏边和轮廓分开处理，并区分投影几何与后加标注。CadQuery 的 HLR 实现和测试给出投影方向、局部 X 轴以及不同观察方向的验证方法。

在 `scripts/step_projection.py` 中，重新打开本次导出的 STEP，用 Open CASCADE 的精确消隐算法投影到 XZ，显式固定观察方向和横轴。分别收集可见与隐藏的轮廓和硬边，合并重合侧影。将边数、X 和上下端 Z 同回读 DXF 对照，误差限 0.0001 mm。当前 CadQuery 2.7.0 环境使用 OCP 接口。

`scripts/test_cad.py` 对孔板检查 8 条独立隐线，对法兰检查 10 条。改移一条隐线 0.002 mm 和删除一条隐线会分别触发失败。此检查只用于生成 STEP 的轴向通孔零件。减速器目前没有同版 STEP，不能使用此结果为装配视图背书。

## 二　用独立方法检查材料填充

ezdxf 的 hatching 实现与凹多边形、含孔边界测试说明，填充必须验证每段有效区间。旧版原生图和线段版使用同一裁切函数，双份相等仍可能同错。

本版在 `scripts/assembly/section_checks.py` 将剖面边界旋转到填充方向，逐行计算交点并按奇偶规则配对，对比裁切线的两端，再由 audit.py 比较另一份 DXF 的实际线段。tests.py 特别构造 U 形材料，让错误线跨过凹槽，另测整行消失。当前合同限定单闭环、直边、连续 ANSI31。多环岛屿与圆弧边界需扩展算法后才能接入。

## 三　把齿数变化传递到图纸

FreeCAD Gears 将齿形输入与派生几何分开。这里独立实现标准直齿、零变位方案，用模数和齿数推算各圆直径、中心距和理论端面重合度。按有理数保存传动比。见 `scripts/assembly/train.py` 和 `test_train.py`。

RD-012 中的轮体、参数表、明细及标题栏同步重算，另从 DXF 检查齿根位置、中心距、文字和装配件孔位。上一版明细与技术要求写了两枚定位销，水平剖视却有四个销位。现保留对角两处并逐项核对。固定箱体只开放 C1、C2、C3。此处不生成完整渐开线齿面，也没有进行承载能力或寿命设计。

## 阅读记录

下表为读取时的文件对象 SHA。分支链接会随上游更新，文件 SHA 不代表整个仓库的提交号。

| GitHub 文件 | Blob SHA |
|---|---|
| [src/Mod/TechDraw/App/GeometryObject.cpp](https://github.com/FreeCAD/FreeCAD/blob/main/src/Mod/TechDraw/App/GeometryObject.cpp#L170-L237) | `e69c66bb93f98b2831f0a127aa3353d07691279d` |
| [src/Mod/TechDraw/App/DrawViewPart.cpp](https://github.com/FreeCAD/FreeCAD/blob/main/src/Mod/TechDraw/App/DrawViewPart.cpp) | `1d25c80986df76e62d67d80062701800e1cf397c` |
| [cadquery/occ_impl/shapes.py](https://github.com/CadQuery/cadquery/blob/master/cadquery/occ_impl/shapes.py) | `873dc71b9da0674060c1aa3b371af7a506ad5952` |
| [tests/test_free_functions.py](https://github.com/CadQuery/cadquery/blob/master/tests/test_free_functions.py#L1847-L1883) | `8e07bf7674c2b919be7e6f2e112d1853d13ef707` |
| [src/ezdxf/render/hatching.py](https://github.com/mozman/ezdxf/blob/master/src/ezdxf/render/hatching.py) | `a9c7d448cd7598e59daf45c75d08816d44429242` |
| [tests/test_07_render/test_715_hatching.py](https://github.com/mozman/ezdxf/blob/master/tests/test_07_render/test_715_hatching.py#L174-L213) | `50d13df696f7c04ff58a6e65b70efe257e15a2ce` |
| [pygears/involute_tooth.py](https://github.com/looooo/freecad.gears/blob/master/pygears/involute_tooth.py) | `1b9fa3e79c07dee5ecb7573a8a3f64e04bcf881a` |
| [pygears/computation.py](https://github.com/looooo/freecad.gears/blob/master/pygears/computation.py) | `22b96a42059dcba20ef4394c869b3d935ca021a8` |

## v1.7　需求解析与工具分工

从 [原帖](https://x.com/LiuGuang710820/status/2137751240813736434) 找到 [Maiyulao CAD](https://github.com/daugf2527/maiyulao-cad)。阅读了 README、docs/agent_requirements.md、docs/drawing-edit-plan.md 和 docs/ENTITY_REPLAY.md。借鉴了自然语言由助手处理、几何动作由确定性工具执行、执行后重新检查实际结果的分工。实现独立编写，没有拷贝该项目源码或捆绑其安装包。

这里将特征与约束存为 JSON。CLI 和 stdio MCP 共同调用 plan 与 run。每次改型新建任务，实体回读后再投影，图纸和专用 Skill 都写入校验记录。当前只比较本工具任务的参数和文件摘要，未实现对任意在用 DWG 的实体编辑。
