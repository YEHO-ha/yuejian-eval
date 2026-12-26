# yuejian-eval 版本回归 / 健康检查 · 0.5.88｜2026-12-27

> 软件「版本回归」核心交付：对当前源码 0.5.88 跑全量回归，确认在 r614–r620 的 E2E 文档增补后**源码未退化、工具规模仍冻结、单测全绿**。**仅回归验证，无代码改动。**

## 结果
| 项 | 值 |
|---|---|
| 版本 | **0.5.88**（pyproject + `__version__` 一致） |
| 工具数量 | **110**（tools/*.py，排除 __init__）· 冻结指纹 `9dda059f…` |
| 全量单测 | **Ran 1060 tests — OK**，30.5s，**exit 0**（`python -m unittest discover -p test_*.py`） |
| Python | 3.12.14 |
| wheel | `yuejian_eval-0.5.88-py3-none-any.whl` sha256 `8f89cfad…` (882953B) |
| sdist | `yuejian_eval-0.5.88.tar.gz` sha256 `cf64d342…` (836286B) |
| verify_install(Win) | 12/12 OK exit0（见 `docs/e2e_real_forward_20261227/verify_install_windows.log`） |

## 说明 / 边界
- 自 0.5.88 构建以来**无代码改动**，本轮只跑回归；工具规模**冻结在 110**（沿用既有 span_backend/local_backend，不新增 CLI）。
- 全量单测 1060 全绿为**回归健康证据**，非新增能力；能力判定仍受科研/G1 门约束。
- 单测日志含各工具负例/调试输出（预期），完整日志见 `unittest_full.log`；权威结论以 `Ran 1060 ... OK` 为准。

## 复现
```
cd yuejian-eval
PYTHONPATH=. python -m unittest discover -p "test_*.py"
```
产物：`regression_receipt.json` · `unittest_full.log`。
