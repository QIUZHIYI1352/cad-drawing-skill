# v1.6 发布复核

在仓库根目录运行 `python tools/test.py`。每组在独立进程内执行，避免绘图全局状态跨组复用。

| 入口 | 用例 |
| --- | ---: |
| scripts/test_cad.py | 7 |
| scripts/assembly/test_train.py | 3 |
| scripts/solid/test_mechanism.py | 5 |
| scripts/solid/test_pipeline.py | 4 |
| scripts/solid/tests_design.py | 5 |
| scripts/solid/test_review.py | 6 |

合计 30 项。负例会输出 BLOCKED，判断整组结果时以进程退出状态和最终 OK 为准。完整减速器的重新建模、有限元求解和人工读图须单独执行。

用 `python tools/check_release.py` 验证归档、源码与工程清单。两个压缩包均位于 downloads/。工程包的根目录日志移除了临时目录路径，base-F1 和 reviewed 两个有校验清单的目录保持原样。

- `base-F1/manifest.json` 记录示例装配体和原始图纸的逐文件 SHA-256。
- `reviewed/review-state.json` 签注范围为 REVIEW_ONLY，包含零件图、计算文件、故障测试和修复记录。
- `reviewed/parts/` 含单件 STEP 与原生填充 DXF，`reviewed/compatible/` 为兼容线段填充版。
- `auto-fixture/` 保留散放与定位后的 STEP、求解位姿和干涉检查结果。

签注只适用于随附示例。改变参数、模型、载荷或模板时，需重算并重新验收。
