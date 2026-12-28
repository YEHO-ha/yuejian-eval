# Windows 安装验收报告（WINDOWS_INSTALL_REPORT）


> **R2.1 复核（最新）**：源码提交 `eeb9f9b`，最终交付 wheel 949,020 B，SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`；R2.1 仅补强安全测试与文档，不重建 wheel。下方为上一质量审计轮完整历史验收，保留不删除。

## R2.1 最新验收（2026-12-28，真实全新 venv）

- 安装包：`_r2_build/b1/yuejian_eval-0.6.0rc1-py3-none-any.whl`，SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`、949,020 B。
- Windows 全新 venv：`_r21_win`；`pip install --no-deps --no-index <wheel>` rc=0；导入路径 `_r21_win\Lib\site-packages\yuejian_eval.py`。
- CLI：`yuejian --version` = 0.6.0rc1；`--list-tools` n_tools=120；示例 CLI total=36、coverage=.944444、macro_f1=.971014。
- Studio（安装副本）：health ok、version 0.6.0rc1、offline=true；完整流程 dataset/inspect/validate/run/history/diff/infer 均 ok；macro_f1=.555556、accuracy=.666667（故意 1 条预测错误）。
- ZIP 导出与独立读取：8 个成员；`zipfile.testzip()=None`；`SHA256SUMS.txt` 全成员校验通过；`per_sample.csv` 3 行；`preds.jsonl` 存在。
- 原始日志：`_r21_win_install.log`、`_r21_win_cli.log`、`_r21_win_flow.json`、`_r21_win_studio.log`。

### 历史记录（上一质量审计轮，保留）

- 版本：0.6.0rc1（构建提交 `28ef78d`）
- 安装包：`yuejian_eval-0.6.0rc1-py3-none-any.whl`
- 安装包大小：948,465 bytes
- 构建 SHA256（b1）：`79c08c834d616b102f61e2fa180d42ba42f633e242cccdfef37b668ca46895f6`
- 环境：Windows，干净 venv，DSH bundled Python 3.12，无 torch 依赖
- 方式：`python -m venv _pq_win` → `venv\Scripts\pip install wheel --no-deps --no-index`

## 安装步骤与结果

| 步骤 | 命令 | 结果 |
|---|---|---|
| 全新 venv | `python -m venv _pq_win` | 成功 |
| 安装 wheel | `pip install yuejian_eval-0.6.0rc1-py3-none-any.whl --no-deps` | rc=0 |
| CLI 版本 | `yuejian --version` | `yuejian-eval 0.6.0rc1` |
| CLI 工具清单 | `yuejian --list-tools` | 120 个工具 |
| SDK 导入/评测 | 从安装环境导入 `yuejian_eval` | total=36，macro-F1=.9710144927536232，HTML 10,776 字符 |
| Studio 启动 | `python -m yuejian_tools.studio_server --port 8822 --no-open` | `/api/health` ok，version 0.6.0rc1 |
| Studio 完整流程 | 导入→校验→评测→历史→ZIP→Diff→推理 | 全通过，详见下表 |
| 安装后独立验证 | `python -X utf8 verify_install.py` | `"ok": true`，16 个记录步骤全通过 |

## Studio 完整流程实测

```json
{"version":"0.6.0rc1","settings_offline":true,"dataset_ok":true,
 "inspect_ok":true,"validate_errors":0,"eval_ok":true,
 "macro_f1":0.5555555555555555,"accuracy":0.666667,
 "history":1,"zip_files":8,"zip_sha_len":64,
 "diff_unchanged":3,"infer_status":"done","infer_cov":1.0}
```

- 三分类样本 3 条：supports / refutes / insufficient
- 预测故意错 1 条，macro-F1=0.5556、accuracy=0.6667，说明评测真的在算而不是假成功。
- ZIP 8 个文件、SHA 长度 64（SHA256）。
- baseline 推理覆盖 1.0，任务状态 done。

## 安装后真实模型

- 用安装后的 `yuejian_tools` + 系统 Python（torch 2.15.0+cpu / transformers 4.49.0）执行 `local-hf-span`。
- 结果：30/30 completed。
- 说明：Studio 本身不内嵌 torch；真实模型需要配置 `YJ_MODEL_PYTHON`，否则诚实返回 BLOCKED。

## 限制

- 本机 DSH Python 无 torch；这正是设计：Studio 服务与 ML 推理进程分离。产品安装不强制安装 torch。
- 本地三分类模型未随包交付，安装后仍 BLOCKED。
- 未做 Windows 安装器（MSI）；交付形态为 Python wheel + 文档，符合当前内测定位。

## 结论

**Windows 全新 venv 安装、CLI、SDK、Studio 启动与完整业务流程全部通过。可独立安装，适合内部试用。**
