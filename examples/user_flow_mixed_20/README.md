# YUEJIAN Eval · 中粤英混合用户流程演示（21 例）/ Mixed-Language User-Flow Demo (21 cases)

A **real end-to-end user workflow** on the shipped workbench, over a **compliant, synthetic, mixed-language (zh/yue/en) bundle of 21 cases**:
**data audit → unified evaluation by language → multi-model comparison → offline HTML report**. Runs identically on Windows and Linux from an isolated install.

一个 **真实端到端用户流程**，覆盖**合规合成的中/粤/英混合 21 例**：**数据审计 → 按语种统一评测 → 多模型对比 → 离线 HTML 报告**。Windows 与 Linux 隔离安装均可复现。

> ⚠️ All texts are **self-authored synthetic demo content** (license `self-authored-demo`), **NOT gold data**; predicted probabilities are **illustrative** (hand-designed), not real model outputs. Numbers demonstrate the *workflow*, not any model's real capability.
> 全部文本为**自撰合成演示**（非金标），预测概率为**演示用**、非真实模型输出；数字仅演示**流程**，不代表模型真实能力。

## Files / 文件
| file | 用途 |
|---|---|
| `cases.jsonl` | 21 cases: `{id, lang∈{zh,yue,en}, claim, evidence, label(demo), license, provenance}` |
| `preds_modelA.jsonl` / `preds_modelB.jsonl` | 两套演示预测 `{id, order, probs, gold}`（A 均衡、B 粤语专精） |
| `report_spec.json` | 报告规格 |
| `audit.json` `strat_A.json` `strat_B.json` `cmp.json` `report.html` | 工具产出 |
| `win_run.log` / `linux_run.log` | Win / Linux 实跑日志 |
| `_mk_userflow.py` `_mk_report_spec.py` `_run_flow.py` `_check.py` | 造数据 / 生成报告规格 / 跑流程 / 校验 |

## 5 步流程 / 5-step flow（已安装包 + `PYTHONPATH=<installed>`）
```bash
# 1) 数据审计 / data audit
python -m yuejian_tools.audit_data --data cases.jsonl --out audit.json
# 2) 按语种统一评测 / stratified eval by language
python -m yuejian_tools.stratified_eval --probs preds_modelA.jsonl --data cases.jsonl --by lang --mode argmax --out strat_A.json
python -m yuejian_tools.stratified_eval --probs preds_modelB.jsonl --data cases.jsonl --by lang --mode argmax --out strat_B.json
# 3) 多模型对比 / compare models
python -m yuejian_tools.compare_models --model A=preds_modelA.jsonl --model B=preds_modelB.jsonl --out cmp.json
# 4) 离线 HTML 报告 / offline report (self-contained, no CDN/JS)
python -m yuejian_tools.report_html report_spec.json --out report.html
# 或一条命令跑完本流程 / or run the whole flow in-process:
PYTHONPATH=<installed-target> python _run_flow.py win_run.log
```

## 实测结果 / Measured result (synthetic, illustrative)
- Audit: n=21, dup=0, missing=0, labels {supports 9, refutes 6, insufficient 6}, verdict **OK**。
- Acc by language — **A**: zh .857 / yue .571 / en .857；**B**: zh .286 / yue 1.000 / en .429 → **取舍明确**（A 均衡、B 粤语专精）。
- Overall — A acc .7619 / macroF1 .7274；B acc .5714 / macroF1 .5684。
- report.html：**self-contained，0 外链、无 script**。

See `USER_FLOW_ACCEPTANCE.md` for the Win+Linux isolated-install acceptance (wheel sha256 / sdist sha256 / logs).
