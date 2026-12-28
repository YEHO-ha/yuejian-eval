# Linux 安装验收报告（LINUX_INSTALL_REPORT）


> **R2.1 复核（最新）**：源码提交 `eeb9f9b`，最终交付 wheel 949,020 B，SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`；Linux 使用 `--without-pip` 严格隔离 venv（本地 bootstrap pip），详见 `INSTALL_RECHECK_R2.md`。下方为上一质量审计轮完整历史验收，保留不删除。
> 历史轮次中的 `--system-site-packages` 仅为旧环境 workaround，不是 R2.1 结论。

## R2.1 最新验收（2026-12-28，严格隔离全新 venv）

- 安装包：`/tmp/yj_rc7/yuejian_eval-0.6.0rc1-py3-none-any.whl`，SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`、949,020 B。
- venv：`/tmp/yj_rc7/venv4`，`pyvenv.cfg` 中 `include-system-site-packages = false`；创建命令 `python3 -m venv --without-pip`，pip 由宿主本地离线 bootstrap，不使用 `--system-site-packages`。
- CLI：`python -m yuejian_eval --version` = 0.6.0rc1；`--list-tools` n_tools=120；示例 CLI total=36、coverage=.944444、macro_f1=.971014。
- SDK：`yuejian_eval.__version__`=0.6.0rc1；`__file__` 在 venv4 `site-packages`。
- Studio（安装副本）：health ok、version 0.6.0rc1、offline=true；完整流程 dataset/inspect/validate/run/history/diff/infer 均 ok；macro_f1=.555556、accuracy=.666667。
- ZIP 导出与独立读取：8 个成员；`zipfile.testzip()=None`；`SHA256SUMS.txt` 全成员校验通过；`per_sample.csv` 3 行。
- 原始日志：`/tmp/yj_rc7/r21_cli.log`、`/tmp/yj_rc7/r21_flow.json`、`/tmp/yj_rc7/r21_studio.log`、`/tmp/yj_rc7/r21_health.json`。

### 历史记录（上一质量审计轮，保留）

- 版本：0.6.0rc1（构建提交 `28ef78d`）
- 安装包：`yuejian_eval-0.6.0rc1-py3-none-any.whl`
- 安装包大小：948,465 bytes
- 构建 SHA256（b1）：`79c08c834d616b102f61e2fa180d42ba42f633e242cccdfef37b668ca46895f6`
- 服务器：`yehaochuan@120.77.235.23:6000`
- Python：3.10.12（系统）
- 方式：全新 venv + 本地 wheel，无网络安装

## 环境说明（真实限制）

该 Linux 服务器 DNS 不可用，`python3 -m venv` 的 `ensurepip` 也无法联网。因此采用：

1. `python3 -m venv --without-pip --system-site-packages venv3`
2. 使用系统已有 pip 24.0 安装**本地 wheel**：`pip install --no-index --no-deps ./yuejian_eval-0.6.0rc1-py3-none-any.whl`
3. 安装后所有 import 解析到 venv3 的 site-packages（且为同一 Python 3.10）

这是“全新 venv + 本地离线安装”；不是从公网下载依赖。`--system-site-packages` 仅用于提供 pip 本身，不改变 wheel 安装路径。

## 结果

| 步骤 | 命令 | 结果 |
|---|---|---|
| 创建 venv | `python3 -m venv --without-pip --system-site-packages venv3` | 成功 |
| pip 可用 | `venv3/bin/python -m pip --version` | pip 24.0 |
| 安装 wheel | `pip install --no-index --no-deps ./...whl` | 成功 |
| CLI 版本 | `python -m yuejian_eval --version` | `yuejian-eval 0.6.0rc1` |
| CLI 工具 | `python -m yuejian_eval --list-tools` | n_tools=120 |
| SDK | `load/evaluate/render` | total=36，macro-F1=.971014，HTML 10,776 字符 |
| Studio 启动 | `python -m yuejian_tools.studio_server --port 18822 --no-open` | health ok，version 0.6.0rc1，bind 127.0.0.1 |
| CLI 评测 | `yuejian_eval examples.jsonl --predictions demo-a.jsonl` | total=36，coverage=.9444，macro-F1=.971014 |

## 安装后 Studio health

```json
{"ok": true, "app": "yuejian-studio", "version": "0.6.0rc1",
 "engine": "yuejian_eval", "bind": "127.0.0.1"}
```

## 限制

- 服务器未安装产品所需的 torch；本次不运行本地真实模型。真实 Span 已在 Windows 本机 + 安装后 wheel 验证 30/30。
- 没有系统级 Linux 包管理器安装（deb/rpm）；交付形态为 wheel。
- 无 DNS 环境下，pip 的在线依赖安装不可用；产品 wheel 本身无第三方依赖，`--no-deps` 可离线安装。

## 结论

**Linux 全新 venv + 本地 wheel 安装、CLI、SDK、Studio 启动全部通过。** 可独立离线安装，适合内部试用；公开发布仍受版本门禁与外部模型条件限制。
