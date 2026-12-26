# 0.5.89 · prior_adjust 新增 --class-bias / --cv（科研旋钮固化）｜2026-12-27（r631）

> 把 r630 科研发现（三态 supports 召回欠检、逐类偏置 α 可用、OOS 诚实评估）固化为**发布版工具能力**：`tools/prior_adjust.py` 新增 `--class-bias` 与 `--cv K`，向后兼容。完整发布纪律：改代码 → 加测试 → 全量单测 → 建 wheel → verify_install → 真实 E2E。

## 变更
- `prior_adjust.py` 新增：
  - `--class-bias bs,br,bi`：对数空间逐类偏置 argmax(log p + b)（抬某类召回，如 supports）。
  - `--cv K`：K 折**样本外**评估该旋钮（每折训练折按 macro-F1 网格拟合、留出折打分，汇总 OOS 准确/macro-F1/逐类）。
  - 原 `--insuff-prior` / `--priors` / `--tau` 保留不变。
- 版本 0.5.88 → **0.5.89**（pyproject / yuejian_eval / local_backend / span_backend / README / MODEL_CARD / CHANGELOG 同步）。

## 验收（全绿）
| 项 | 结果 |
|---|---|
| 全量单测 | **Ran 1064 — OK**（0.5.88 的 1060 + 新增 4），30.9s，exit 0 |
| wheel | `yuejian_eval-0.5.89-py3-none-any.whl` 884097B sha256 `e39c0984…` |
| verify_install | **ok=true，12 步全过**（build/install/import_from_site/demo自包含/check_examples/external_cli36/backend_cli36cov1.0/preflight/repro_audit/shortcut_auto/error_decomp/ab_seeds） |

## 真实 E2E（发布版 wheel，真实 dev2 概率，复现 r630）
```
PYTHONPATH=<installed 0.5.89> python -m yuejian_tools.prior_adjust --probs probs_g25s4500_s17_dev2.jsonl --cv 5
```
- 输出 OOS：**accuracy .8482 / macro_f1 .8241**；supports 召回 **.7662**、refutes .77、insuff .9286。
- 每折选中偏置 `[1.5,0], [1.2,0.6], [1.5,0], [1.5,0], [0.9,0.3]` —— **与 r630 研究脚本逐位一致**。
→ 证明科研结论经**发布版软件工具**可复现（科研↔软件互相促进）。

## 诚实边界
- OOS acc 提升相对 baseline **不显著（r630 McNemar p=.41）**；`--cv` 的价值是**内置诚实 OOS + 方向稳定的 supports 旋钮**，非"显著能力提升"。默认 argmax 仍是稳妥基线。
- dev2 半自然；**粤语三态正式合格=0**；不称"超越原生大模型"。
- 本次为**扩展既有工具**（非新增工具，工具数仍 110），版本 0.5.89。

## 文件
- `e2e_prior_adjust_cv.log`（发布版 E2E 输出）· `verify_install_0.5.89_summary.json`
