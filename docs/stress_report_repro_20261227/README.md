# stress_report 真实压力数据复现（0.5.89 发布版工具 × r632）｜2026-12-27（r633）

> 用**发布版 0.5.89 wheel** 的 `tools/stress_report`，吃 r632 的真实扰动预测（dev2，g25s4500 s17 前向概率→argmax 生成的 `{id,expected,predicted,kind,lang}` 预测对），**逐位复现 r632 的逐类退化**，并验证 `--min-macro` CI 闸能拦住"证据截断"式退化。研究↔软件压力测试闭环。

## 预测生成 vs 报告 的边界
- 扰动生成 + 真实前向（eval_probs，需 GPU/torch）在**科研侧**（r632，`STRESS_20261227/`）。
- 工具侧 `stress_report` 只吃**预测对 dump**（torch-free），产出均衡化 P/R/F1 + macro-F1 + Wilson CI + 混淆/错误方向 + 按 kind。二者接口即预测对。

## 工具输出（与 r632 逐位一致）
| dump | acc | macroF1 | supports R | refutes R | insuff R | top_error |
|---|---|---|---|---|---|---|
| baseline | .8443 | .8172 | .6687 | .805 | .9614 | supports→insufficient 148 |
| **trunc50** | **.7046** | **.6372** | **.3825** | **.4883** | **.9814** | supports→insufficient **414** |
| revsent | .8436 | .8160 | .6663 | .800 | .9636 | supports→insufficient 149 |
| dropfirst | .8318 | .8019 | .6325 | .7833 | .9664 | supports→insufficient 174 |

combined dump 的 `by_kind` acc：baseline .8443 / revsent .8436 / dropfirst .8318 / trunc50 .7046 —— 与上一致。

## CI 闸演示（`--min-macro`）
- `stress_report stress_pairs_baseline.jsonl --min-macro 0.80` → **exit 0**（放行）。
- `stress_report stress_pairs_trunc50.jsonl --min-macro 0.80` → **exit 2**（拦住：macroF1 .637 < .80）。
→ 工作台可把"证据被截断导致 macro-F1 崩塌"作为**可 CI 拦截的回归**，而非只看单一 accuracy（后者在类不平衡压力集上会高估鲁棒性——本工具的 `imbalanced` 标志即为此）。

## 诚实边界
- 预测来自 r632 真实前向；dev2 半自然、单 seed。工具仅做报告，不重跑模型。
- **粤语三态正式合格=0**；不称"超越原生大模型"。此为**工具真实验证 + 研究复现**，非能力宣称。

## 文件
- `report_{baseline,trunc50,revsent,dropfirst,combined}.json`（工具报告）
- `_mk_stress_pairs.py`（从 probs 造预测对：`predicted=argmax`、`expected=gold`、`kind=扰动名`）
