# 全量回归与构建复核报告（FULL_REGRESSION_REPORT）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`（R2/R2.1 共用 wheel）
- R2 全量测试命令：`python -X utf8 -m unittest discover -p "test_*.py"`
- 环境：Windows NT 10.0.26300.0；Python 3.12.14（DSH runtime `C:\Users\YEHO\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`）；工作目录 `C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval`，`PYTHONPATH` 指向仓根
- 原始日志：`_r21_evidence/full_regression_r21.log`（876,296 B，9,456 行；含逐项 `ok`、`Ran 1165 tests in 46.250s`、`OK`；本报告只摘录，不替代原始日志）
- 结果：**Ran 1165 tests in 46.250s — OK**（0 failure、0 error、0 skip）

## 一、测试范围

覆盖数据导入/映射/校验/Diff/版本/ZIP、分类与 Span 评测、校准/选择性策略、模型对比、CLI、SDK、Studio API/DOM、Adapter 契约与真实 Span、安装/打包/版本/BOM/文档一致性、错误分析、压力/审计/协作工具等 100+ 模块。

R2 新增：
- `test_zip_security_r2.py`：3 项；ZIP_DEFLATED、逐成员解压扫描、敏感值真实进入导出文件、普通文本反向测试、SHA256SUMS 全成员。
- `test_release_consistency_r2.py`：5 项分组；覆盖文档数量、F-01..F-40、测试数/版本/提交、Linux 严格隔离、截图 21、SHA 44/45、控制字符、新旧冲突、门禁不被静默改成 PASS、溯源。
- 既有 `test_product_audit.py`、`test_model_adapter.py`、`test_studio_uiux.py` 保留。

## 二、R2 三次干净构建

同一提交 `eeb9f9b`，输出目录 `_r2_build/b1..b3`：

| 构建 | 大小 | 文件 SHA256 |
|---|---:|---|
| b1 | 949,020 | `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee` |
| b2 | 949,020 | `129b200aa70adedcb6ab8034b4dfe7dea34219f6f3875e4708b4f58365c89250` |
| b3 | 949,020 | `1728c9455e90a07e2449b141e89f119ea430fa94ab13cc0bbc261f77f8aa57b1` |

- 成员数：3 × **173**
- 成员名集合：完全相等
- 成员内容 SHA 差异：`[]`（无）
- 文件 SHA 不同仅因 ZIP 时间戳；**内容可复现，不宣称 bit-for-bit**。

## 三、安装后验证

| 项 | 结果 |
|---|---|
| Windows 全新 venv | 安装 rc=0；CLI 0.6.0rc1 / 120 tools；SDK total=36 macro=.971014；Studio 完整流程 macro=.555556 / ZIP 8 / Diff 3 / coverage 1.0 |
| Linux 严格隔离 venv | 安装 rc=0；CLI/SDK total=36 macro=.971014；Studio health ok |
| 安装包导入路径 | `yuejian_eval.__file__` 位于 venv site-packages，不依赖开发机源码 |
| `verify_install.py --wheel ... --require-sha256 bf54350f...` | **`"ok": true`，16 个记录步骤全通过；使用既有交付 wheel，不重新构建** |

## 四、关键回归

| 回归项 | 结果 |
|---|---|
| ZIP 敏感值扫描 | 6 类敏感键 + 普通字符串 + 常见 token 格式；每个成员解压后均不出现 |
| ZIP SHA/样本数/独立读取 | PASS |
| FEATURE F-01..F-40 | 40 项，38 PASS / 2 BLOCKED |
| 文档一致性 | 5/5 PASS（R2.1 扩充分组） |
| Studio 三分类安装副本 | macro=.555556，accuracy=.666667（故意错 1 条） |
| 真实本地 Span（安装后 wheel） | 30/30 completed；质量弱 F1 .2060 |
| RC6 稳定资产 | `de4086e` / `_mvp_rc6/` 未覆盖 |

## 五、回归失败处理规则

- 回归失败立即停止集成，不通过修改测试/指标口径过关。
- 不覆盖已验收稳定工件；新构建放独立目录。
- 发现的 ZIP 脱敏缺口已修复并新增专用回归；未发现指标口径变化。

## 六、结论

**1165 全量测试通过，三次 R2 构建 173/173 内容一致，Windows/Linux 干净安装通过；R2.1 安全测试与文档一致性检查通过。** 该版本可内部试用；公开发布仍为 CONDITIONAL PASS。
