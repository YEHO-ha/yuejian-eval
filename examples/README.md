# 示例（Examples）— 一键离线 Demo

所有 demo **离线、确定性、无需模型权重**，用合成数据演示机制。产物写到 `examples/_out/`。

## 安装后（推荐）
```
pip install yuejian_eval-0.5.73-py3-none-any.whl
python examples/run_demos.py
```

## 或源码树
```
set PYTHONPATH=<repo-root>
python examples/run_demos.py
```

## 八个核心 Demo
| # | 命令 | 演示什么 | 产物 |
|---|---|---|---|
| 1 | `python -m yuejian_tools.rel_evid_stress --demo` | 关系 K-干扰压力：all_mean 崩塌 vs 覆盖度选择≈oracle | JSON（stdout） |
| 2 | `python -m yuejian_tools.span_evid_stress --demo` | 字符定位 K-干扰压力：char-AP 崩塌 vs 选择≈oracle | JSON |
| 3 | `python -m yuejian_tools.rerank_select --demo` | 注入外部重排器后的选择曲线（多臂） | JSON |
| 4 | `python -m yuejian_tools.service_select_judge --demo --html _out/service_select.html` | 服务选择-判断（关系+定位）可视化 | 内联 SVG HTML |
| 5 | `python -m yuejian_tools.select_riskcov --demo --html _out/riskcov.html` | 风险-覆盖弃权：自动 vs 人工闸门曲线 | 内联 SVG HTML |
| 6 | `python -m yuejian_tools.gen_judge_eval --demo --task relation` | 生成式 LLM/任意预测器判别评测：关系 macro-F1（模拟预测器） | JSON |
| 7 | `python -m yuejian_tools.gen_judge_eval --demo --task select` | 同上：证据选择 selector_acc（候选洗牌去偏） | JSON |
| 8 | `python -m yuejian_tools.gen_judge_eval --demo --task span` | 同上：字符定位——引用片段→字符级 P/R/F1（quote→offset） | JSON |

## 真实数据（可选，需真实分数/模型）
- 证据压力（真实 dump）：`rel_evid_stress --rel_dump dump.jsonl`
- 多选择器对比：`service_select_judge --rel_dump dump.jsonl --rel_scores "a=a.jsonl" --rel_scores "b=b.jsonl" --html out.html`
- 风险-覆盖：`select_riskcov --dump dump.jsonl --scores "listwise=list.jsonl" --out r.json --html r.html`
- 生成式 LLM 判官：`gen_judge_eval --task relation --data d.jsonl --model /path/to/hf-causal-lm --out r.json`（`d.jsonl` 每行 `{id,claim,evidence,gold}`；证据选择用 `--task select`，行含 `candidates:[{text,correct}]`）
- 字符定位判官：`gen_judge_eval --task span --data p.jsonl --model DIR --out r.json`（`p.jsonl` 每行 `{id,answer,context:[...],gold_spans:[[s,e],...]}`，偏移针对 answer；模型需原样抄出与来源不符的片段）
- **字符定位·离线基线（无需模型/GPU）**：`gen_judge_eval --task span --baseline difflib --data examples/data/span_valslice_150.jsonl --html out.html`——随包附真实粤语证据定位 150 抽样，一键复现 char-F1≈0.3325，可作任何模型的对照基线。
- **鲁棒性/误报筛查（构造候选，非金标）**：`robust_screen construct --sentences sents.jsonl --out cands.jsonl` 构造"同页异句"候选；`robust_screen screen --cands cands.jsonl --probs probs.jsonl --thresholds 0.10` 出误判率+噪声分桶。随包真实数据一键复现：`robust_screen screen --cands examples/data/s2_cands_110.jsonl --probs examples/data/s2_g25_probs.jsonl --thresholds 0.10`（真实自然粤语 110 条→整体误判率 0.2091，干净桶 0.0182（n=55））；加 `--gate-conf 0.90 --gate-margin 0.00` 还可看**服务闸门**覆盖率与接受集错误率（干净桶 92.7% 覆盖 / 0% 错误）。
- **多模型鲁棒性/标签噪声筛查（构造候选，非金标）**：`cross_model_agree screen --cands c.jsonl --probs g25=p25.jsonl --probs g22=p22.jsonl` 出各模型整体/分桶误判率与跨模型一致性。随包真实数据一键复现：`cross_model_agree screen --cands examples/data/cm_cands.jsonl --probs g25=examples/data/cm_probs_g25.jsonl --probs g22=examples/data/cm_probs_g22.jsonl --probs g18b=examples/data/cm_probs_g18b.jsonl`（214 自然粤语不足候选：干净桶三模型误判 3/0/0；高重叠桶 ≥2 模型一致判"非不足" 30/89、三模型全一致 17/89 ⇒ 标签噪声而非模型弱）。加 `--target g25` 把 g25 误判拆成**标签噪声 vs 真误差**：整体 27 = 17 噪声 + 10 真误差（噪声占 63%）。
- **错误归因（表面特征启发式）**：`error_attrib diagnose --data set.jsonl --probs p.jsonl --label refutes` 出混淆 + 逐类 P/R/F1，并把目标类错误按「证据充分性」拆成疑标签瑕疵 / 细粒度冲突漏判。随包真实数据复现：`error_attrib diagnose --data examples/data/n05_ref_eval.jsonl --probs examples/data/n05_ref_probs_s17.jsonl --label refutes`（145 粤语三态：acc .8552、refutes 召回 .6458；正确 31 / 疑标签瑕疵 6 / 真冲突漏判 11）。
- **无标签自动校准（场景开关）**：`calib_auto --probs p.jsonl [--trigger .28 --weight 2.5 --ratio .6] [--down-insufficient .5]` 仅看模型 `mean_p_supports`，低于阈值才护栏式抬 supports；`--down-insufficient<1` 先按 prior_adjust 式下压过度预测的 insufficient（两者可组合）。例：`calib_auto --probs examples/data/n05_ref_probs_s17.jsonl --down-insufficient 0.5`（n05 mean p_supports≈.35 > .28 ⇒ 不抬 supports，可选压 insufficient）。
详见各工具 `--help` 与 `docs/`。
- **服务流水线接入自动校准（场景开关）**：`service_pipeline --probs p.jsonl --auto-calib [--ac-trigger .28 --ac-weight 2.5 --ac-ratio .6 --ac-down-insufficient .5]`——整批 `mean_p_supports<.28` 才护栏抬 supports（可选压 insufficient），调整后 probs 重归一，报告含 `auto_calib`（enabled/proxies）。**场景开关、非全局增益**。
- **多视图标签噪声分桶**：`error_attrib triage --data set.jsonl --probs s1.jsonl --probs s2.jsonl [--probs s3.jsonl] --label supports`——按"跨视图一致 + 2-gram 重叠"把某 gold 类切成 correct/recoverable/unstable/hard_representation/suspected_label_noise，并报 `recall_if_exclude_suspected`。一致性是标签噪声代理、非金标裁定。
- **校准+数据审计一体化离线报告**：`calib_audit_report --data set.jsonl --probs p1.jsonl [--probs p2.jsonl ...] --label refutes --html r.html`——一页 HTML 汇总各视图 macro-F1、label-free 自动校准决策与 macro 前后、≥2 视图标签噪声分桶。自包含、纯离线。
- **任意目标类校准（跨场景/跨语言）**：`calib_auto --probs p.jsonl --target-class refutes --down-insufficient .5`——护栏抬任意欠预测类（默认 supports，可 refutes），触发按 `mean_p_<target><trigger`；后处理旋钮、非模型能力。
- **场景配置内联自动校准**：在 config 的场景里写 `"autocalib": {"target":"insufficient","down_insufficient":0.5}`，`service_pipeline --config c.json` 会自动应用并写 `rep.auto_calib`——把已验证"压过预测类"旋钮接入部署，无需手写 `--auto-calib`。
- **旋钮无伤害/原能力保持审计**：`knob_audit --set "n05|examples/data/n05_ref_eval.jsonl|examples/data/n05_ref_probs_s17.jsonl" --down-insufficient .5`——逐集逐类 F1 前后对比，标出下跌>tol 的类，防"涨 macro 拆某类"。
- **审计可视化（自包含 HTML）**：`knob_audit ... --out a.json` 后 `results_dashboard --in a.json --out dash.html`——渲染成单张离线 HTML（每类 F1 前后条形 + 无伤害徽标），无 JS/外部资源，随参赛材料打开。
- **span 监督密度审计**：span_pool_audit --in pool.jsonl——按桶报 span 承载率/坐标，承载率<min-ratio 标 diluted（空标签稀释），有稀释桶 exit 1。
- **多 seed 出货闸**：`seed_stability --in results.json`——逐 seed 效果值报 mean/sd/bootstrap95%CI/同号，不稳定或<3 seed exit 1。

- **local_checkpoint/**: 本地 checkpoint 适配示例；工具 yuejian_tools.local_checkpoint_backend（离线 --selftest/--demo 自校验，真权重 --ckpt 需 GPU/torch）。真权重 E2E 见 R_REAL_CKPT。
