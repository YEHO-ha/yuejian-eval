# RC7 发布候选门禁（Issue #4）— 质量审计版

日期：2026-12-28 · 版本：**0.6.0rc1** · 质量审计构建提交：`28ef78d` · 文档提交：`a0a1d84`
结论：**CONDITIONAL PASS（代码/构建/安装/产品审计通过；真实三分类、远端 OpenAI、人工试用、粤语三态仍 BLOCKED）**。不宣称“全部通过”，不改写为 PASS。

## 1. 版本统一
| 位置 | 值 |
|---|---|
| `pyproject.toml` | 0.6.0rc1 |
| `yuejian_eval.__version__` / `yuejian --version` | 0.6.0rc1 |
| `local_backend.py` / `span_backend.py` | 0.6.0rc1 |
| `README.md` / `MODEL_CARD.md` / `CHANGELOG.md` / `docs/INSTALL.md` | 0.6.0rc1 |
| Studio `/api/health.version`（安装副本实测） | 0.6.0rc1 |

## 2. 三次构建复核

同一源码提交 `28ef78dfaa2645b8835163f69ce0a26c5ed3bf28`，三次独立构建：

| 构建 | 大小 | wheel SHA256 |
|---|---|---|
| b1 | 948,465 B | `79c08c834d616b102f61e2fa180d42ba42f633e242cccdfef37b668ca46895f6` |
| b2 | 948,465 B | `d8231b48c3440ddd8e5cb20a026c0516514a3475721785e5602c01fd4797f8f9` |
| b3 | 948,465 B | `3b3faa940b3464da667e5f1df3b658378f2c23be2e23fcb9c0609d98395bbbfe` |

- 3 个 wheel 均 **173 个成员**，成员名完全一致，**逐成员 SHA256 全部一致（diff = []）**。
- wheel 文件 SHA 不同仅因 ZIP 内时间戳；**内容可复现，不宣称 bit-for-bit**。
- 内容清单：`_mvp_outside/rc7_release_final/` + `_pq_build/content_manifest.json`。

## 3. 跨平台安装验收

| 平台 | 方式 | 结果 |
|---|---|---|
| Windows 10/11 | 干净 `venv` + `pip install wheel --no-deps --no-index` | PASS：`yuejian-eval 0.6.0rc1`；CLI total=36 / coverage .9444 / macro-F1 .971014；SDK total=36；Studio 完整流程 macro-F1 .555556 / ZIP 8 文件 / Diff 3 未变 / 推理 coverage 1.0 |
| Linux（Ubuntu, Python 3.10.12） | 全新 venv + 本地 wheel（`--no-index --no-deps`） | PASS：CLI/SDK total=36 / macro-F1 .971014；Studio health ok / bind 127.0.0.1 |
| 安装副本 Studio | wheel 安装后 `python -m yuejian_tools.studio_server` | PASS：health version 0.6.0rc1；baseline 批量推理 job `done`，覆盖率 1.0 |
| 安装副本真实模型 | 独立 torch Python + `PYTHONPATH=venv site`，跑 wheel 内 `yuejian_tools.model_adapter` | PASS：本地 EuroBert Span 30/30 completed；模型权重 SHA `cdf71e6…`（质量弱，F1 .2060，仅证明链路真实） |

## 4. 回归与产品审计

- 全量：**`Ran 1157 tests ... OK`**（新增数据完整性、UI/设置、Adapter 测试；不放宽任何指标断言）。
- `verify_install.py`：`"ok": true`，17 个步骤全通过。
- 新增 12 份质量审计交付文档：PRODUCT_AUDIT、FEATURE_ACCEPTANCE_MATRIX、UI_UX_FINAL_REPORT、DATA_INTEGRITY_TEST_REPORT、MODEL_ADAPTER_FINAL_REPORT、WINDOWS_INSTALL_REPORT、LINUX_INSTALL_REPORT、FULL_REGRESSION_REPORT、KNOWN_ISSUES、ROLLBACK、USER_GUIDE_CN、RELEASE_SHA256。
- 15 张真实运行截图：`docs/screenshots/final_*.png`。
- RC6 只读产物与 canonical `de4086e` 未被覆盖。

## 5. 门禁表

| 门禁 | 状态 | 证据/原因 |
|---|---|---|
| 版本统一 | **PASS** | 上表 |
| 三次构建内容一致 | **PASS** | 173 文件逐成员 SHA 一致 |
| Windows 干净安装 | **PASS** | 全新 venv 实跑 |
| Linux 干净安装 | **PASS** | 全新 venv + 本地 wheel 实跑 |
| 安装副本 Studio 完整流程 | **PASS** | 导入→评测→历史→ZIP→Diff→推理 |
| 安装副本真实本地 Span 模型 | **PASS（限定）** | 30/30 真实推理；质量弱，不作精度宣传 |
| 数据完整性 / ZIP 安全 | **PASS** | null/[] 区分、原始 SHA 不变、ZIP 脱敏 + 逐文件 SHA |
| UI/UX 全页面 | **PASS** | 6 页、双主题、搜索/筛选/分页、1366/1920 无横向溢出 |
| 设置与帮助 | **PASS** | 新增页面 + `/api/settings` |
| 全量回归 | **PASS** | 1157 OK |
| RC6 稳定版不被覆盖 | **PASS** | 只读引用 |
| 真实三分类本地模型（G6 主体） | **BLOCKED** | 无可用三分类检查点；未用 mock 冒充 |
| OpenAI 兼容真实端点 | **BLOCKED** | 无用户端点/凭据；仅协议与 dry-run |
| 3 名真实人工试用（G3） | **BLOCKED** | 无试用人员，未伪造反馈 |
| 粤语三态正式合格 | **BLOCKED** | 既有研究结论仍为 0 合格 |

## 6. 发布判定

- 可交付：RC7 代码、UI、构建、跨平台安装、安装后真实本地 Span 推理链路、完整文档与截图。
- 不可宣称：真实三分类模型达标、远端模型已验收、人工试用完成、粤语三态合格。
- 建议：质量审计版可用于**内部试用**；正式 `PASS` 需解除上述 4 个 BLOCKED 项后再评。
