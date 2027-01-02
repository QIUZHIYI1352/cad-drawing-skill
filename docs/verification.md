# v1.8.0 复测与发布

在仓库根目录运行以下命令。根目录测试和独立 Skill 共享 `cad-drawing/scripts/run_tests.py`。每组在独立进程中执行，一组失败就返回非零状态。

```bash
python tools/test.py
python tools/check_release.py
```

| 测试内容 | Skill 中的入口 | 用例 |
| --- | --- | ---: |
| A3 出图、回读和签注 | scripts/test_cad.py | 9 |
| 中文输入、配方、阵列和批处理 | scripts/test_assistant.py | 15 |
| 二维传动 | scripts/assembly/test_train.py | 3 |
| 机械传动与尺寸链 | scripts/solid/test_mechanism.py | 5 |
| STEP 装配、剖切和干涉 | scripts/solid/test_pipeline.py | 4 |
| 载荷与空间约束 | scripts/solid/tests_design.py | 5 |
| 特征、定位、变形和单元验证 | scripts/solid/test_review.py | 6 |
| 投影、定义点和 PDF 一致性 | scripts/solid/test_projection_checks.py | 6 |

共 53 项。反例会输出 BLOCKED，判断结果以各组 OK 和最终退出码为准。回归测试没有替代全部实体重建、有限元收敛研究和逐张读图。

## 仅打包当前 Skill

```bash
python tools/check_release.py --write cad-drawing-v1.8.0.zip
python tools/check_release.py --verify cad-drawing-v1.8.0.zip
```

这两个命令使用 Python 标准库。在 Git 工作区中按索引选取 `cad-drawing/` 下的文件，读取工作区内容。新增源文件需先加入索引。打包前检查版本、Python 语法、JSON、文档链接与九组中文示例映射。压缩包使用固定时间和路径顺序。写入新文件后逐项回读并打印 SHA-256。已有同名包不会被覆盖。默认命令只在内存中打包验证。已有安装包须用 `--verify` 单独比对。

## 实际工作流

```bash
python cad-drawing/scripts/assistant.py --spec cad-drawing/examples/recipes/guide-fork.json --batch cad-drawing/examples/recipes/variants.csv --plan
python cad-drawing/scripts/assistant.py --spec cad-drawing/examples/recipes/guide-fork.json --batch cad-drawing/examples/recipes/variants.csv --out runs/series
python cad-drawing/scripts/solid/build.py runs/fixture --step cad-drawing/examples/fixture.step --mates cad-drawing/examples/fixture.json
python cad-drawing/scripts/solid/build.py runs/rd012 --reducer
```

- 将 CSV 的两行总长分别改为 18 和 50，保留原孔距，预期同时报出第 2、3 行，整批无待审文件。
- 把导向座孔距的引出位置从 0 改成 30，预期在建模前阻断。DXF 上若将两个定义点一起平移，数值虽不变，投影回读仍应报错。
- 检查每个任务的 gate.json，按[复核规则](../cad-drawing/references/audit.md)打开预览和局部图。REVIEW 状态只用于读图。放行后在独立目录中解压专用 Skill，再对照改型参数和 dimensions.csv。
- 未安装 FreeCAD 时须标明缺少独立读入结果。FreeCAD 命令行日志和实际 GUI 打开记录分开填写。

## 历史归档

完整仓库可运行 `python tools/check_release.py --legacy`，另核对 downloads/SHA256SUMS、v1.6 安装包及 RD012-G1-review.zip 内的两个历史清单。稀疏检出需要先把 downloads 纳入检出范围。此选项不会把 v1.6 的脚本同现行源码混比。旧包中的 PASS 和 REVIEW_ONLY 仅适用于各自归档，不能沿用到新设计。
