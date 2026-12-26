# 粤语双模型对比 + 服务流水线（受控译写粤语，非自然）｜Cantonese Model Selection & Service Pipeline (CONTROLLED, not natural)

> ⚠️ **数据口径**：本示例的 `145` 条粤语集是**机器译写·受控(CONTROLLED)粤语（N03 dev）**，**非自然粤语**。所有数字**仅代表受控译写域**，**不代表自然粤语能力**；**粤语三态正式合格=0**；自然域结论须待 G1 自然数据（研究仓 Issue#4）。
> ⚠️ The 145-item set is **machine-translated CONTROLLED Cantonese (N03 dev), NOT natural**; numbers reflect the controlled domain only, not natural-Cantonese capability. Canto formal pass = 0.

A reproducible example that reproduces research r640/r641 **through the shipped 0.5.89 workbench tools** (`compare_models`, `service_pipeline`): compare a **Cantonese-specialized base** `g05_canto_model_v4` against the **Chinese-trained** `g25s4500` on the same controlled Cantonese set, then run the full service SOP (auto-archive → human review → audit sizing → rework projection).

## 数据 / Data
`probs_g05v4_yue.jsonl` · `probs_s4500_s17_yue.jsonl` — 每行 `{id,order,probs,gold}`，同一 145 条（sup47/ref48/ins50），两份模型输出。数据受控译写、dev 划分、单 seed。

## 结果 / Results（发布版 `compare_models`）
| 模型 | acc | macroF1 | R(sup) | R(ref) | R(ins) | 自动归档覆盖 | 归档准确 |
|---|---|---|---|---|---|---|---|
| g05_canto_model_v4（粤专用基座） | **.9103** | **.9089** | .9149 | **.8333** | .98 | **.9586** | .9281 |
| g25s4500（中文训练） | .8552 | .8474 | .9149 | .6458 | 1.0 | .7862 | .9211 |

## 服务流水线 / Service pipeline（`service_pipeline --conf 0.9 --margin 0.5`）
| 模型 | accept-as-is | audit-only | detect-then-rework | full-rework | 人工送审 n |
|---|---|---|---|---|---|
| g05v4 | .9103 | .9307 | **.9761** | .9793 | 6 |
| g25s4500 | .8552 | .8753 | .9143 | .9172 | 31 |

→ 受控域上，粤专用基座 g05v4 的 acc/macroF1/refutes 召回/自动归档覆盖均优于中文 g25，且人工送审更少（6 vs 31）。

## 诚实边界
- **受控译写粤语**（非自然）；**dev 集**（非 held-out test）；145 小集；单 seed；g05v4 为粤专用模型（语言专精）。**不称"粤语能力达标/超越原生大模型"**。
- 污染：研究 r641 已审计——g05v4 训练集与本 145 条**文本级 0 重叠、结构不相交**（train vs dev 划分），故对比非训练重叠所致。
- 自然域选型须 G1 自然 held-out test（见研究 Issue#4）。

## 复现 / Reproduce
```bash
# 需先装 yuejian-eval（wheel）；本目录相对路径运行
python -m yuejian_tools.compare_models --model g05v4=probs_g05v4_yue.jsonl --model g25s4500=probs_s4500_s17_yue.jsonl --out cmp_canto.json
python -m yuejian_tools.service_pipeline --probs probs_g05v4_yue.jsonl --conf 0.9 --margin 0.5 --out pipeline_g05v4.json
python -m yuejian_tools.service_pipeline --probs probs_s4500_s17_yue.jsonl --conf 0.9 --margin 0.5 --out pipeline_g25.json
# 或一键（进程内）：
python _run_canto_sel.py   # （_run_canto_sel.py 需在已安装 yuejian_tools 的环境运行）
```
`run_controlled.log` 为 Windows 隔离安装（Py3.12, yuejian_eval 0.5.89）实测日志。
