# Windows/Linux 安装复核报告（R2.1/INSTALL_RECHECK_R2）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b`（R2/R2.1 共用 wheel）
- wheel：949,020 bytes，SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`
- 三次 R2 构建（同提交，独立目录）：

| 构建 | wheel SHA256 |
|---|---|
| b1 | `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee` |
| b2 | `129b200aa70adedcb6ab8034b4dfe7dea34219f6f3875e4708b4f58365c89250` |
| b3 | `1728c9455e90a07e2449b141e89f119ea430fa94ab13cc0bbc261f77f8aa57b1` |

- 内容：173 成员，成员名/逐成员 SHA 完全一致（diff=[]），文件 SHA 仅 ZIP 时间戳差异。

## 零点五、`verify_install.py`（R2.1 使用既有交付 wheel）

- 命令：`python -X utf8 verify_install.py --wheel _r2_build/b1/yuejian_eval-0.6.0rc1-py3-none-any.whl --require-sha256 bf54350f...`
- 结果：**`ok: true`，16 个记录步骤全部通过**；`build.source="existing_wheel"`，**没有用临时重建替代最终交付包**。
- 覆盖：install / import_from_site / demo / studio_e2e / check_examples / external_cli / backend_cli / preflight_cli / repro_audit_cli / shortcut_auto_cli / error_decomp_cli / ab_seeds_cli / per_class_diag_cli / g1_eval_cli / api_backend_dryrun。
- 历史 R2 构建曾产出 `fe4c2807...` 临时文件 SHA；R2.1 不采用该临时构建，最终以 `bf54350f...` 交付 wheel 为准。

## 一、Windows 全新 venv（R2.1）

- 目录：`_r21_win`（全新）
- 安装：`pip install ... --no-deps --no-index` rc=0
- CLI：`yuejian-eval 0.6.0rc1`，`--list-tools` 120 tools；示例 CLI total=36 / coverage=.9444 / macro-F1=.971014
- Studio：`/api/health` ok；完整流程导入→校验→评测→历史→ZIP→Diff→推理，`macro_f1=.5555555555555555`、`accuracy=.666667`、`zip_files=8`、`diff_unchanged=3`、`infer_status=done`、`infer_cov=1.0`
- ZIP 独立读取：`zipfile.testzip()=None`；8 个成员；`SHA256SUMS` 全成员匹配；`per_sample.csv` 3 行
- 导入路径：`yuejian_eval.__file__` 位于 `_r21_win\Lib\site-packages\yuejian_eval.py`，不依赖开发机源码

## 二、Linux 严格隔离 venv

服务器 DNS 不通，普通 `python3 -m venv` 的 ensurepip 无网会失败，因此采用：

1. `python3 -m venv --without-pip venv4`（严格隔离，**不使用 `--system-site-packages`**）
2. 从宿主本地复制 pip 24.0 包到 venv 的 site-packages（离线 bootstrap）
3. `venv4/bin/python -m pip install --no-index --no-deps ./wheel`

结果：

| 项目 | 结果 |
|---|---|
| pip | 24.0，来自 `venv4/lib/python3.10/site-packages/pip` |
| CLI | `yuejian-eval 0.6.0rc1`；`--list-tools` 120 tools |
| SDK | total=36，macro-F1=.971014，HTML 10,776 字符；`yuejian_eval.__file__` 在 `venv4/.../site-packages/yuejian_eval.py` |
| Studio | `/api/health` ok，version 0.6.0rc1，bind 127.0.0.1；完整流程 macro=.555556 / accuracy=.666667 |
| ZIP 独立读取 | 8 成员，`testzip()=None`，SHA256SUMS 全成员匹配，per_sample 3 行 |
| CLI 外部文件 | total=36，coverage=.9444，macro-F1=.971014 |

> 限制说明：服务器没有联网，pip 不是从公网重新下载，而是从宿主已有本地 pip 包离线 bootstrap 到隔离 venv；安装包本身无第三方依赖，`--no-deps --no-index` 完整离线。这是环境限制，不是产品必须联网。

## 三、安装后真实模型边界

- 安装包不内置 torch；真实本地模型需 `YJ_MODEL_PYTHON` + 本地模型目录。
- 本地三分类模型无 checkpoint → BLOCKED。
- OpenAI 无 endpoint/key → BLOCKED。
- Windows 本机真实 local-hf-span 曾验证 30/30 completed；质量弱 F1 .2060，仅证明链路真实。

## 四、结论

Windows 全新 venv、Linux 严格隔离 venv 均安装通过，CLI/SDK/Studio 可运行；wheel 不依赖开发机源码目录。可独立安装，适合内部试用。
