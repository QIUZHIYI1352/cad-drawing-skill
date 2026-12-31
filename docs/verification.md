# v1.6 发布复核

在仓库根目录运行 `python tools/test.py`。每组在独立进程内执行，避免绘图全局状态跨组复用。

| 入口 | 用例 |
| --- | ---: |
| scripts/test_cad.py | 8 |
| scripts/assembly/test_train.py | 3 |
| scripts/solid/test_mechanism.py | 5 |
| scripts/solid/test_pipeline.py | 6 |
| scripts/solid/tests_design.py | 5 |
| scripts/solid/test_review.py | 9 |

合计 36 项。负例会输出 BLOCKED，判断整组结果时以进程退出状态和最终 OK 为准。完整减速器的重新建模、有限元求解和人工读图须单独执行。

### 本次回归范围

- 在法兰和孔板模板中，核对图层打印开关、实体可见性、中心线端点、隐藏线图元类型、原生尺寸和标注块。
- 在空路径下执行 STEP 自动装配，确认不会覆盖旧任务，误拼选项会报错。
- 模拟 FreeCAD 未写新报告、返回非零退出码及兼容版剖面无有效线段。可用 `PYTHONOPTIMIZE=1 python tools/test.py` 复查优化模式。
- 对照 `part-dims.csv` 检查 F1 图册中的尺寸编号、比例、测量值和显示文字。核对两级啮合数据与三件各两档网格的计算记录，拒绝遗漏和重复。

### 归档校验

用 `python tools/check_release.py` 验证归档、源码与工程清单。两个压缩包均位于 downloads/。工程包的根目录日志移除了临时目录路径，base-F1 和 reviewed 两个有校验清单的目录保持原样。

- `base-F1/manifest.json` 记录示例装配体和原始图纸的逐文件 SHA-256。
- `reviewed/review-state.json` 签注范围为 REVIEW_ONLY，包含零件图、计算文件、故障测试和修复记录。
- `reviewed/parts/` 含单件 STEP 与原生填充 DXF，`reviewed/compatible/` 为兼容线段填充版。
- `auto-fixture/` 保留散放与定位后的 STEP、求解位姿和干涉检查结果。

签注只适用于随附示例。改变参数、模型、载荷或模板时，需重算并重新验收。
