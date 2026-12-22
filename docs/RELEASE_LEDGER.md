# 发布台账（Release Ledger）

一行一件实物；只记录**真实构建并实际验证过**的产物。回执文件在 `dist/`（不入库，SHA 见下）。

## 0.3.4 — 2026-12-22

| 项 | 值 |
|---|---|
| 源码 commit | `95c03df`（W01 打包与修复见下一条 commit） |
| 版本 | 0.3.4（`pyproject.toml`） |
| 单元测试 | **260 passed**（`python -m unittest discover -p "test_*.py"`，本机 CPython 3.12） |
| smoke | **23 门全绿**（`tools/smoke_ci.py`） |
| wheel | `yuejian_eval-0.3.4-py3-none-any.whl`，101,671 B |
| wheel SHA256 | `62643067994edd7b40a635385aebdb88f96cbc827f6bb9adeb7a13f215ce0d36` |
| 安装回执 | `dist/W01_INSTALL_RECEIPT.json`（Windows 干净 venv，`--no-deps --no-index` 离线装） |

### 打包内容（W01 修复项）
- 轮子里除 6 个核心模块（`yuejian_eval / safety / adapters / runner / mock_server / local_backend`）外，
  现**包含 32 个 `yuejian_tools/*` 工作台模块**（service_pipeline、audit_data、acceptance、annotate_kit、
  stress_report、xling_probe、compare_models、report_html、smoke_ci …）。
  之前只打核心 6 个模块，`pip install` 后拿不到任何工作台工具——这是本轮修掉的实际缺陷。
- `yuejian_tools/__init__.py` 顶部把自身目录加入 `sys.path`，因此工具间既有的扁平导入
  （`import audit_data as ad`）在安装态照常工作，脚本态 `python tools/xxx.py` 也不变。

### 实际验证（不是回执数字）
| 环境 | 步骤 | 结果 |
|---|---|---|
| Windows CPython 3.12，干净 venv | `pip install --no-deps --no-index wheel` | ✅ 装成功 |
| 同上 | `import yuejian_eval / from yuejian_tools import service_pipeline,audit_data,acceptance` | ✅ |
| 同上 | 检查 `sys.modules` 里是否出现 torch/transformers/numpy/pandas | ✅ **一个都没有**（纯离线、无 ML 依赖可用） |
| 同上 | `yuejian --help`、`python -m yuejian_tools.annotate_kit --help`、`service_pipeline --help` | ✅ 退出码 0 |
| 同上 | 端到端 SDK：`service_pipeline.run(rows)` + `conflict_queue(rows,data)` | ✅ auto 1 / human 2 / queue 0 |
| Linux CPython 3.10.12（服务器，`--target` 安装） | 同上导入 + e2e + 两个 CLI `--help` | ✅ `linux import ok`、auto 1、ML modules `[]` |

### 已知限制（如实登记）
- 服务器无 `python3-venv`（`ensurepip` 缺失），Linux 侧用 `pip install --target` + `PYTHONPATH` 验证，
  不是严格的 venv 隔离；要做到 Windows/Linux 双 venv CI 需在 CI runner（GitHub Actions）上跑。
- wheel **不含** `docs/`、`examples/`；这些随源码包分发。
- 未发布到 PyPI；公开仓仍为 preview，未确权内容不推公开分支。
- 本台账不构成「已通过用户验收」：尚无独立第三方按 quickstart 安装（W06 目标 ≥4 名真实用户）。
