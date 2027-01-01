# Windows 安装与一键启动（P17 / 1.0.0b5）

## 前置

- Python 3.10+（建议 3.11/3.12）。
- 仅使用标准库启动 Studio；模型诊断的真实 HF 模型推理额外需要 `torch` 与 `transformers`（与模型权重匹配的版本）。

## 隔离安装

```bat
cd /d C:\path\to\yuejian-eval
py -3 -m venv _p17_venv
_p17_venv\Scripts\python.exe -m pip install --no-deps --force-reinstall dist_p17\yuejian_eval-1.0.0b5-py3-none-any.whl
_p17_venv\Scripts\python.exe -c "import agent;print(agent.__version__)"
```

预期输出 `1.0.0b5`。P17 验收使用该隔离 venv，不污染系统 Python。

## 一键启动

- 双击 `start_studio.bat`；脚本会检查 Python/`agent.studio_server`，失败时提示安装命令。
- 或手动：

```bat
set PYTHONPATH=.
set YJ_WORKSPACE=C:\path\to\work
_p17_venv\Scripts\python.exe -m agent.studio_server --port 8877
```

浏览器打开 `http://127.0.0.1:8877/`。

## 验收命令

```bat
_p17_venv\Scripts\python.exe -m unittest -q
```

预期 `1442 tests OK (skipped=1)`（P17 版本线）。

## 已验证事实

- 隔离 venv 安装 wheel 真实启动 Studio；`windows_walkthrough/acceptance.json` 为真实 Chrome 13 张截图、48 项布局审计、`overflow_count=0`。
- 真实模型推理的 Linux 证据见 `ACCEPTANCE.md`；Windows 机器没有该 GPU 模型权重时，UI 会明确显示规则回退，不会伪造 `REAL_MODEL`。
