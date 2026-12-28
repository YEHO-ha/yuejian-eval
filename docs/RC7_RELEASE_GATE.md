# RC7 发布候选门禁（Issue #4）

日期：2026-12-28 · 候选版本：**0.6.0rc1** · 标签候选：`rc7-candidate`
结论：**CONDITIONAL PASS（代码/构建/安装通过；真实三分类、远端 OpenAI、人工试用仍 BLOCKED）**。不宣称“全部通过”。

## 1. 版本统一
| 位置 | 值 |
|---|---|
| `pyproject.toml` | 0.6.0rc1 |
| `yuejian_eval.__version__` / `yuejian --version` | 0.6.0rc1 |
| `local_backend.py` / `span_backend.py` | 0.6.0rc1 |
| `README.md` / `MODEL_CARD.md` / `CHANGELOG.md` / `docs/INSTALL.md` | 0.6.0rc1 |
| Studio `/api/health.version`（安装副本实测） | 0.6.0rc1 |

## 2. 三次构建复核
独立构建 3 次（同一源码树，`pip wheel . --no-deps --no-build-isolation`）：

| 构建 | 大小 | wheel SHA256（前16） |
|---|---|---|
| b1 | 945,948 B | `ae2480976378def6` |
| b2 | 945,948 B | `d6b335799b40ef7a` |
| b3 | 945,948 B | `cb54373fee06b348` |

- 3 个 wheel 解包后 **173 个成员，成员名完全一致，逐成员 SHA256 全部一致（diff = []）**；wheel 文件 SHA 不同仅因 zip 内时间戳，内容可复现。
- 内容清单：`_mvp_outside/rc7_release/content_manifest.json`。
- 新模块均已打包：`yuejian_tools/{model_adapter,infer_worker,studio_ui_v7,studio_rc7}.py`。

## 3. 跨平台安装验收
| 平台 | 方式 | 结果 |
|---|---|---|
| Windows 10/11 | 干净 `venv` + `pip install wheel --no-deps --no-index` | PASS：`yuejian-eval 0.6.0rc1`；外部文件 CLI total=36 / coverage .9444 / macro-F1 .971014；`yuejian_tools.demo` 生成 HTML |
| Linux（Ubuntu, Python 3.10.12） | 干净 `pip install --target /tmp/yj_rc7/site` | PASS：`yuejian-eval 0.6.0rc1`；demo rc=0；外部文件 CLI total=36 / coverage .9444 / macro-F1 .971014 |
| 安装副本 Studio | wheel 安装后 `python -m yuejian_tools.studio_server` | PASS：health version 0.6.0rc1；baseline 批量推理 job `done`，覆盖率 1.0 |
| 安装副本真实模型 | 独立 torch Python + `PYTHONPATH=venv site`，跑 wheel 内 `yuejian_tools.model_adapter` | PASS：本地 EuroBert Span 30/30 completed；模型权重 SHA `cdf71e6…`（质量弱，F1 .206，仅证明链路真实） |

## 4. 回归
- 全量：`Ran 1147 tests ... OK`（版本测试已允许 PEP440 `rc` 后缀，不放宽任何指标断言）。
- `verify_install.py`：`"ok": true`，含构建/安装/import/demo/studio_e2e/check_examples/external_cli/backend_cli/preflight/repro_audit 等 16 步。
- RC6 只读产物与 canonical `de4086e` 未被覆盖。

## 5. 门禁表
| 门禁 | 状态 | 证据/原因 |
|---|---|---|
| 版本统一 | **PASS** | 上表 |
| 三次构建内容一致 | **PASS** | 173 文件逐成员 SHA 一致 |
| Windows 干净安装 | **PASS** | venv 实跑 |
| Linux 干净安装 | **PASS** | target 实跑 |
| 安装副本 Studio 批量推理 | **PASS** | job done / coverage 1.0 |
| 安装副本真实本地 Span 模型 | **PASS（限定）** | 30/30 真实推理；质量弱，不作精度宣传 |
| 全量回归 | **PASS** | 1147 OK |
| RC6 稳定版不被覆盖 | **PASS** | 只读引用 |
| 真实三分类本地模型（G6 主体） | **BLOCKED** | 无可用三分类检查点；未用 mock 冒充 |
| OpenAI 兼容真实端点 | **BLOCKED** | 无用户端点/凭据；仅协议与 dry-run |
| 3 名真实人工试用（G3） | **BLOCKED** | 无试用人员，未伪造反馈 |
| 粤语三态正式合格 | **BLOCKED** | 既有研究结论仍为 0 合格 |

## 6. 发布判定
- 可交付：RC7 代码、UI、构建、跨平台安装、安装后真实本地 Span 推理链路。
- 不可宣称：真实三分类模型达标、远端模型已验收、人工试用完成。
- 建议：以 `rc7-candidate` 作为候选标签；正式 `PASS` 需解除上述 4 个 BLOCKED 项后再评。

## 7. 回滚
- 候选标签：`rc7-candidate`（指向版本统一后的提交）。
- 退回 RC6：`de4086e15d293110aa6e3c2801c0a1f23bb73194`（tag `rc6-canonical`），RC6 产物只读。
