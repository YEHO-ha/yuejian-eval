# RC7 发布候选门禁（Issue #4）— 质量审计 R2.1

日期：2026-12-28 · 版本：**0.6.0rc1** · R2 产品源码提交：`eeb9f9b` · R2 源码 Tag：`rc7-quality-audit-r2`（不移动） · R2.1 审计 Tag：`rc7-quality-audit-r2.1`
结论：**CONDITIONAL PASS（代码/构建/安装/产品质量审计通过；真实三分类、远端 OpenAI、人工试用、粤语三态仍 BLOCKED）**。不宣称“全部通过”，不改写为 PASS。

## 1. 版本统一
| 位置 | 值 |
|---|---|
| `pyproject.toml` | 0.6.0rc1 |
| `yuejian_eval.__version__` / `yuejian --version` | 0.6.0rc1 |
| `local_backend.py` / `span_backend.py` | 0.6.0rc1 |
| `README.md` / `MODEL_CARD.md` / `CHANGELOG.md` / `docs/INSTALL.md` | 0.6.0rc1 |
| Studio `/api/health.version`（安装副本实测） | 0.6.0rc1 |

## 2. R2/R2.1 三次构建复核（wheel 不变）

同一源码提交 `eeb9f9b`，三次独立构建：

| 构建 | 大小 | wheel SHA256 |
|---|---|---|
| b1 | 949,020 B | `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee` |
| b2 | 949,020 B | `129b200aa70adedcb6ab8034b4dfe7dea34219f6f3875e4708b4f58365c89250` |
| b3 | 949,020 B | `1728c9455e90a07e2449b141e89f119ea430fa94ab13cc0bbc261f77f8aa57b1` |

- 3 个 wheel 均 **173 个成员**，成员名完全一致，**逐成员 SHA256 全部一致（diff = []）**。
- wheel 文件 SHA 不同仅因 ZIP 内时间戳；**内容可复现，不宣称 bit-for-bit**。

## 3. 跨平台安装验收（R2）

| 平台 | 方式 | 结果 |
|---|---|---|
| Windows 10/11 | 全新 `venv` + `pip install wheel --no-deps --no-index` | PASS：CLI 0.6.0rc1 / 120 tools；SDK total=36 / macro=.971014；Studio 完整流程 macro=.555556 / ZIP 8 / Diff 3 / coverage 1.0 |
| Linux（Python 3.10.12） | **严格隔离 venv**（`--without-pip`，仅本地 bootstrap pip） | PASS：CLI/SDK total=36 / macro=.971014；Studio health ok |
| 安装包导入路径 | 独立目录导入 | `yuejian_eval.__file__` 位于 venv site-packages，不依赖开发机源码 |
| 安装副本真实模型 | 独立 torch Python + wheel 内 adapter | 本地 EuroBert Span 30/30 completed；质量弱 F1 .2060，仅证明链路真实 |

## 4. 回归与 R2 安全审计

- 全量：**`Ran 1165 tests ... OK`**。
- 新增 `test_zip_security_r2.py`：敏感键/值/API token 格式/**逐成员解压文本扫描**/独立读取/样本数/SHA 全部通过。
- 新增 `test_release_consistency_r2.py`：F-01..F-40 40 项一致、文档/门禁/截图检查通过。
- UI 最终截图 21 张：深色首页/工作台/推理页、空数据、错误状态；标题切换 `#themeBtn` 真实点击。
- RC6 `de4086e` / `_mvp_rc6/` 只读未覆盖。

## 5. 门禁表

| 门禁 | 状态 | 证据/原因 |
|---|---|---|
| 版本统一 | **PASS** | 上表 |
| R2 三次构建内容一致 | **PASS** | 173 文件逐成员 SHA 一致 |
| Windows 干净安装 | **PASS** | 全新 venv 实跑 |
| Linux 严格隔离 venv | **PASS** | `--without-pip` + 本地 bootstrap pip 实跑 |
| 安装副本 Studio 完整流程 | **PASS** | 导入→评测→历史→ZIP→Diff→推理 |
| 安装副本真实本地 Span 模型 | **PASS（限定）** | 30/30 真实推理；质量弱，不作精度宣传 |
| 数据完整性 / ZIP 安全 | **PASS** | null/[] 区分、ZIP **逐成员解压文本扫描**、内部 SHA 校验、run.log params 脱敏 |
| UI/UX 全页面 | **PASS** | 21 张真实截图、双主题实际切换、空/错状态、1366/1920 无横向溢出 |
| 文档一致性 | **PASS** | F-01..F-40 = 38 PASS / 2 BLOCKED；汇总一致 |
| 全量回归 | **PASS** | 1165 OK |
| RC6 稳定版不被覆盖 | **PASS** | 只读引用 |
| 真实三分类本地模型（G6 主体） | **BLOCKED** | 无可用三分类检查点；未用 mock 冒充 |
| OpenAI 兼容真实端点 | **BLOCKED** | 无用户端点/凭据；仅协议与 dry-run |
| 3 名真实人工试用（G3） | **BLOCKED** | 无试用人员，未伪造反馈 |
| 粤语三态正式合格 | **BLOCKED** | 既有研究结论仍为 0 合格 |

## 6. 发布判定

- 可交付：RC7 R2 代码、UI、构建、跨平台安装、安装后真实本地 Span 推理链路、完整文档与截图。
- 不可宣称：真实三分类模型达标、远端模型已验收、人工试用完成、粤语三态合格。
- 建议：R2 版本可用于**内部试用**；Issue #4 保持 OPEN，正式 `PASS` 需解除上述 4 个 BLOCKED 项后再评。

## 7. R2 发布溯源

| 环节 | 标识 |
|---|---|
| 源码提交 | `eeb9f9b644c6f803a7a7a7e54852f14cafbe60be` |
| 审计报告提交 | `950a2e544a9194096decf7419f3acb35788d4b94` |
| 发布门禁提交 | 本文件所在提交（Gate commit） |
| SHA 清单提交 | `RELEASE_SHA256.txt` 所在最终提交（tag `rc7-quality-audit-r2`） |
| Release Tag | `rc7-quality-audit-r2` |

> 完整交付文件与最终提交链见 `FINAL_DELIVERY_CHECKLIST.md` 与 `SHA256_INTEGRITY_REPORT.md`。本版本不是正式公开 Release。
