# 研究→软件接入示例：R-Drop vs plain@4500 A/B（dev2, seed 17）｜Research→Software Intake Demo

> ⚠️ **口径**：`dev2`（2800，半自然中文三态）是**开发评测集，非独立测试集**；本示例只用它演示"**研究产出的 probs 经 shipped 工具复现**"，**不构成泛化/能力结论**。粤语三态正式合格=0；六数/ R09 等口径不变。
> ⚠️ `dev2` is a half-natural Chinese *development* set, NOT an independent test; this demo only shows research probability dumps flowing through the shipped `compare_models` tool.

用**已发布的 0.5.90 工作台工具**（`yuejian_tools.compare_models`）在**真实研究概率产**上复现研究 r663 的 **R-Drop vs plain@4500**（seed 17）对照——即"粤鉴AI科研插件逐步接入软件"的最小可运行样例。示例仅演示机制，**不升版本**。

## 数据 / Data
- `probs_g330_45_s17_dev2.jsonl` · `probs_g330rd_45_s17_dev2.jsonl`
- 每行 `{id, order:["supports","refutes","insufficient"], probs, gold}`，同一 dev2 **2800** 条；两份模型输出（plain@4500 vs R-Drop@4500，均 seed 17）。仅概率与 id/gold，**不含原文**。

## 复现 / Reproduce
```
python examples/research_rdrop_intake/_run_rdrop_intake.py
```
→ 写 `cmp_rdrop.json`、`run_rdrop.log`。仅用标准库 + 已发布工具源码（无模型权重、无外网）。

## 结果 / Results（发布版 `compare_models`）
| 模型 | n | acc | macroF1 | R(sup) | R(ref) | R(ins) | 自动归档覆盖 | 归档准确 |
|---|---|---|---|---|---|---|---|---|
| g330_45_s17（plain@4500） | 2800 | .8646 | .8424 | .730 | .805 | .967 | .8018 | .9171 |
| g330rd_45_s17（R-Drop@4500） | 2800 | .8650 | .8421 | .718 | .797 | .979 | .8068 | .9247 |

与研究工作逐位一致（seed17 Δacc **+.0004**，见研究仓 `R_DROP_AB_20261227`）；该 Δ 在整个 4-dev 集 pool（N=3810）亦**不显著**（p=.27），故 R-Drop **未晋级**。本示例的价值在于：**研究概率产物可一条命令经软件标准工具得到一致的指标与 operating point**，验证"科研插件接入"通路。

## 诚实边界
- 单 seed、单开发集；**非独立测试、非泛化证明**。
- R-Drop 结论沿用研究：方向一致但不显著，未晋级/不进服务配方。
- 粤语三态正式合格=0；六数 40000/40000/14154/5600/3750、R09 BLOCKED 不变。
