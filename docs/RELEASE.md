# Release checklist · 发布清单（v0.5.1）

本工作台**当前为私有、未发布到 PyPI**。本文件记录"要发布时必须逐条过完的东西"，以及**已经验证**和
**尚未验证**的部分，避免把没验过的事说成验过。

## 1. 每次发布必做（已在 Linux + Windows 实测的自动项）

| 步骤 | 命令 | 通过标准 |
|---|---|---|
| 单元测试 | `python -m unittest discover -p "test_*.py"` | 全部 OK（当前 **375**） |
| 冒烟门 | `python -m yuejian_tools.smoke_ci` | `ALL SMOKE CHECKS PASSED`（当前 **41 门**） |
| 构建 | `python -m pip wheel . --no-deps --no-build-isolation -w dist` | 产出 wheel，记录 SHA256 |
| 源码包 | `python -m build --sdist --no-isolation`（无 build 模块时：`python setup.py sdist`） | sdist 含 `tools/`、`pyproject.toml`、`README.md`、`LICENSE` |
| 干净环境安装 | 新建 venv → `pip install <wheel>` | `yuejian --version` 可用，且**不**依赖源码目录 |
| 装后运行 | `python -m yuejian_tools.demo` | 36 条样本、acc 两侧 .9167、fixed 1 / broke 1、生成 HTML |
| 元数据 | `python -m pip install twine && twine check dist/*`（联网环境） | `PASSED` |
| 平台注明 | 本文件 §3 | 与实测一致，未验平台写"未验证" |

## 2. 本次（v0.5.1）实际验证结果

- Windows：`Ran 375 tests … OK`；41 门 smoke 全过；wheel 构建成功（SHA 见 RELEASE_LEDGER）；**干净 venv 安装后** `yuejian --version` 与 `python -m yuejian_tools.demo` 均正常。
- Linux（Ubuntu，py3.10.12）：`Ran 375 tests … OK`；41 门 smoke 全过；`--target` 安装后 CLI 与 demo 可用。
- 打包内容：wheel 内含 `yuejian_tools/data/demo/*`（demo 样本随包走），因此**无需克隆仓库、无需联网**即可跑通 demo。

## 3. 平台矩阵（诚实版）

| 平台 / Python | 状态 |
|---|---|
| Windows 11 · Python 3.12 | **已验证**（测试 + smoke + 安装 + demo） |
| Ubuntu 22.04 · Python 3.10.12 | **已验证**（同上） |
| macOS（任意版本） | **未验证** —— 无可用机器，不声称支持 |
| Python 3.11 | 未单独验证（3.10 / 3.12 通过，代码无版本特判） |
| 本地模型后端（`--local-model` / `local_tristate`） | 需 `torch>=2.1` + `transformers>=4.40`；已在 Linux 用真实权重验证（g25 / g33，120 对复现管线预测） |

## 4. 发布前必须人工确认的口径

1. **不得**说"已发布到 PyPI / 可 `pip install yuejian-eval`"，除非真的推了 TestPyPI/PyPI。
2. **不得**说"支持 macOS"。
3. 演示预测是**合成**的（`--demo` 标记），不得当成真实模型效果。
4. 模型准确率数字必须带数据集名与 split（如 "600 对功效集，dev 412 / test 188"），不得裸报一个百分数。
5. 本仓 `yuejian-eval` 为私有仓，**禁止 push 到公开仓**；对外只发 wheel 与文档。

## 5. 若真要上 PyPI（留待获授权后）

1. 在公开仓放一份镜像源码（本仓不公开）。
2. `python -m build` 出 sdist+wheel → `twine check` → `twine upload --repository testpypi` → 在干净 venv `pip install -i https://test.pypi.org/simple/ yuejian-eval` 复跑 demo。
3. TestPyPI 通过后再上 PyPI，并在 README 顶部加徽章与安装命令。
4. 版本号在本文件、`pyproject.toml`、`yuejian_eval.__version__` 三处同步（有测试守护）。
