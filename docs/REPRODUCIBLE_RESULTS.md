# 可复现结果（Reproducible Results）

本文件列出 YueJian Eval 随包真实样例的**一键复现命令 → 实测数值 → 研究出处**。除注明外**全部离线、无需模型/GPU**，数值由单元测试锁定，防止漂移。

> 运行方式：软件 `pip install` 后用 `python -m yuejian_tools.<tool> ...`；在源码树内亦可 `python tools/<tool>.py ...`（等价）。

| # | 结果 | 一键命令（随包真实数据） | 实测数值 | 研究出处 |
|---|---|---|---|---|
| 1 | 字符定位·difflib 离线基线 | `python -m yuejian_tools.gen_judge_eval --task span --baseline difflib --data examples/data/span_valslice_150.jsonl` | char-F1 **0.3325**（P .6239 / R .2267，n=150，coverage .5267，failures 0） | QMAX-02 |
| 2 | 构造候选鲁棒性筛查 | `python -m yuejian_tools.robust_screen screen --cands examples/data/s2_cands_110.jsonl --probs examples/data/s2_g25_probs.jsonl --thresholds 0.10` | 整体误判率 **0.2091**（23/110）；干净桶(≤0.10,n=55) FP **0.0182**（1/55） | G1-S2（r448） |
| 3 | 服务闸门安全 | 同上 + `--gate-conf 0.90 --gate-margin 0.00` | 干净桶覆盖 **92.7%（51/55）**、接受集错误 **0.0%**；整体接受集错误 7.46% | G1-S2 闸门（r451） |
| 4 | 多模型一致性（标签噪声 vs 模型误差） | `python -m yuejian_tools.cross_model_agree screen --cands examples/data/cm_cands.jsonl --probs g25=examples/data/cm_probs_g25.jsonl --probs g22=examples/data/cm_probs_g22.jsonl --probs g18b=examples/data/cm_probs_g18b.jsonl --thresholds 0.10` | 干净桶(≤0.10,n=125) 三模型误判 **3/0/0**；高重叠桶(n=89) **≥2 模型一致 30/89、三模型全一致 17/89**；干净桶 ≥2 一致 **0** | G1-S2 跨模型（r453） |
| 4b | 误差分解：标签噪声 vs 真误差 | 上条 + `--target g25` | g25 整体 27 FP = **17 标签噪声 + 10 真误差**（噪声占 63.0%，真误差率 4.67%）；干净桶 3 FP 全真误差、0 噪声；高重叠桶 24 = 17 噪声 + 7 真误差 | G1-S2 误差分解（r458） |
| 5 | 错误归因（目标类错误拆标签瑕疵 vs 真弱） | `python -m yuejian_tools.error_attrib diagnose --data examples/data/n05_ref_eval.jsonl --probs examples/data/n05_ref_probs_s17.jsonl --label refutes` | 145 粤语三态：acc **.8552**、macroF1 **.8474**、refutes 召回 **.6458**；refutes 桶 **正确 31 / 疑标签瑕疵 6（全→insufficient）/ 真冲突漏判 11（9→supports、2→insufficient）** | n05 refutes 诊断（r461+r462） |
| 6 | 无标签自动校准（场景开关） | `python -m yuejian_tools.calib_auto --probs examples/data/n05_ref_probs_s17.jsonl` | mean_p_supports≈**.345 > .28 ⇒ enabled=False**（不抬权、不改已均衡集）；r468–470 在 dev2 上 w=2.5 时 held-out macroF1 +2.3pp，但对高召回集有害 ⇒ 仅欠支持集启用 | 校准触发代理（r468–r470） |
| 5 | 三 seed 数值稳健性（数值结果，需服务器权重，不随包） | `eval_probs.py g25s4500_s{17,29,43} pos s2_cands_v2.jsonl` | 干净桶 FP **0.024 ± 0.000**（三 seed 均 3/125）；闸门干净桶覆盖 **0.9467 ± 0.0075**、接受集错误 0% | G1-S2 3-seed（r455） |
| 7 | 任意目标类校准（护栏抬欠预测类 + 压过预测类） | `python -m yuejian_tools.calib_auto --probs examples/data/n05_ref_probs_s17.jsonl --target-class refutes --down-insufficient 0.5` | `enabled=true`（mean_p_refutes **.2387 < .28**）；macro **.8474 → .8561（+0.87pp）**、boosted 2 / down_insufficient_changed 3 | 中粤迁移·后处理旋钮（r483） |
| 8 | 场景配置内联自动校准（部署工件） | `python -m yuejian_tools.service_pipeline --config examples/service_autocalib_demo.json` | n=145；`model_acc` **.8621**（baseline argmax .8552，压 insufficient 生效）；`auto` 覆盖 **.7931**、auto_acc **.9304**；`auto_calib.target_class=insufficient`（enabled=false=不抬欠预测类，仅压制） | autocalib 场景块（r485；依赖 r483/r472） |
| 9 | 旋钮无伤害审计（涨 macro 不打垮某类） | `python -m yuejian_tools.knob_audit --set "n05\|examples/data/n05_ref_eval.jsonl\|examples/data/n05_ref_probs_s17.jsonl" --down-insufficient 0.5` | macro **.8474 → .8552（+0.78pp）**；per-class Δ sup −.009 / ref +.015 / ins +.017；`harmful=false`（无类下跌 >1pp） | 无伤害审计（r488） |
| 10 | V9 服务策略（粤语启用压 insufficient，臂A conf.95） | `python -m yuejian_tools.service_pipeline --config examples/service_v9_policy.json` | n=145；auto `coverage` **.7103**、`auto_acc` **.9612**（压 insufficient 生效）；`auto_calib.down_insufficient=.5`/`target_class=insufficient` | 服务策略（r493/r494；中文闸门下禁用，见 V9_SERVICE_POLICY 文档） |


## 一键离线 demo（合成数据，机制演示）
- `python examples/run_demos.py` → **8/8 demos OK**（rel_evid_stress / span_evid_stress / rerank_select / service_select_judge / select_riskcov / gen_judge_eval 等，产物写 `examples/_out/`）。

## 诚实边界
- 第 2–4 项为**构造候选、assumed 标签、非金标（`_NOT_gold=true`）**的鲁棒性/一致性筛查，测量的是"对明显不相关项的误判率与标签噪声分层"，**不是**金标评测、也不宣称粤语三态能力（自然粤语金标=0、粤三态合格=0）。
- 上述数值与本仓单元测试一一对应（`test_gen_judge_eval` / `test_robust_screen` / `test_cross_model_agree` / `test_reproducible_results_index`），改动若使数值漂移会被测试拦下。
- 第 7–8 项为**后处理校准**（压过预测类 / 护栏抬欠预测类），是部署旋钮、**非模型能力**；阈值启发式、需逐语料校验；粤语三态合格=0、自然金标=0。
