# 发布台账（Release Ledger）

一行一件实物；只记录**真实构建并实际验证过**的产物。回执文件在 `dist/`（不入库，SHA 见下）。

## 0.5.72 — 2026-12-26（split_provenance_audit 来源/域公平性审计）

| 项 | 值 |
|---|---|
| 版本 | 0.5.72（四文件 `__version__` 一致） |
| 新增工具 | `split_provenance_audit`（第 100 个）；评测集 source_family/natural_gold provenance 审计，0 文本重叠≠公平 |
| 单元测试 | **956 passed** |
| 工具数 | **100** |
| 依据 | r513/r514：n05 属 g05 同源(N03)域内、n05_v2/n03 为 CFEVER 译粤；文本零重叠仍非域外 |
| wheel | `yuejian_eval-0.5.72-py3-none-any.whl` |

## 0.5.71 — 2026-12-26（span_context_audit）

| 项 | 值 |
|---|---|
| 版本 | 0.5.71（四文件 `__version__` 一致） |
| 新增工具 | `span_context_audit`（第 99 个）；span 定位对 context 的依赖审计 |
| 单元测试 | **945 passed** |
| 工具数 | **99** |
| 依据 | r502：粤语 span 带 context char-F1 .9916，无 context 崩到 .1352（P .073）；context 承重 |
| wheel | `yuejian_eval-0.5.71-py3-none-any.whl` |

## 0.5.70 — 2026-12-26（seed_stability 多 seed 出货闸）

| 项 | 值 |
|---|---|
| 版本 | 0.5.70（四文件 `__version__` 一致） |
| 单元测试 | **940 passed** |
| 工具数 | **98** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.70-py3-none-any.whl` |

### 本版内容
- 新增 `seed_stability`：逐 seed 效果值 → mean/sd/bootstrap95%CI/同号性/verdict；`all_shippable` 否则 exit 1。把"3 seed 且同号"铁律落成 CI 闸（r497→r498 单 seed 假结论教训）。+5 测；全量 **940**。

## 0.5.69 — 2026-12-26（span_pool_audit 监督密度审计）

| 项 | 值 |
|---|---|
| 版本 | 0.5.69（四文件 `__version__` 一致） |
| 单元测试 | **934 passed** |
| 工具数 | **97** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.69-py3-none-any.whl` |

### 本版内容
- 新增 `span_pool_audit`：span 池按桶承载率/span 数/坐标审计 + `diluted` 警告（空标签稀释）。r496：M2 净池仅 19.4% 带 span（narrow_proof 100%/replay 24.5%/normal 0%）。+3 测；全量 **934**。

## 0.5.68 — 2026-12-26（V9 服务策略工件）

| 项 | 值 |
|---|---|
| 版本 | 0.5.68（四文件 `__version__` 一致） |
| 单元测试 | **931 passed** |
| 工具数 | 96 |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.68-py3-none-any.whl` |

### 本版内容
- 新增 `examples/service_v9_policy.json`：粤语场景启用压 insufficient（臂A conf.95），中文固定 .95 闸门禁用（r493 结论）。可复现第 10 项（覆盖 .7103/auto_acc .9612）+ 守卫测试；全量 **931**。

## 0.5.67 — 2026-12-26（knob_audit 增加闸门/服务指标）

| 项 | 值 |
|---|---|
| 版本 | 0.5.67（四文件 `__version__` 一致） |
| 单元测试 | **930 passed** |
| 工具数 | 96 |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.67-py3-none-any.whl` |

### 本版内容
- `knob_audit --gate-conf/--gate-margin`：每集闸门前后覆盖率/覆盖精度 + 等覆盖率精度（`matched_coverage_acc_after`/`matched_acc_delta`）+ `summary.gate.any_gate_harmful`。r493：压 insufficient 中文 dev2 闸门下有害、粤语利好——macro 无伤害≠闸门无伤害。+1 测（4）；全量 **930**。

## 0.5.66 — 2026-12-26（contamination_audit 短文本近重复护栏）

| 项 | 值 |
|---|---|
| 版本 | 0.5.66（四文件 `__version__` 一致） |
| 单元测试 | **929 passed** |
| 工具数 | 96 |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.66-py3-none-any.whl` |

### 本版内容
- `contamination_audit` 新增 `--near-minlen`（默认 48）：短文本跳过 near-dup 启发式层（`near_skipped_short`），修 dev2 15 条 32 字模板残句假阳性。修复后 M2 净池 vs dev2/n03_v2/n05 三集 exact=0/flagged=0。+1 测（11）；全量 **929**。

## 0.5.65 — 2026-12-26（results_dashboard 审计可视化）

| 项 | 值 |
|---|---|
| 版本 | 0.5.65（四文件 `__version__` 一致） |
| 单元测试 | **928 passed** |
| 工具数 | **96** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.65-py3-none-any.whl` |

### 本版内容
- 新增 `results_dashboard`：knob_audit 等审计 JSON → 单张自包含 HTML（per-class F1 前后条形 + macro Δ + 无伤害徽标），无 JS/外部资源。`test_results_dashboard.py` 3 述；全量 **928**。

## 0.5.64 — 2026-12-26（knob_audit 无伤害/原能力保持审计）

| 项 | 值 |
|---|---|
| 版本 | 0.5.64（四文件 `__version__` 一致） |
| 单元测试 | **925 passed** |
| 工具数 | **95** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.64-py3-none-any.whl` |

### 本版内容
- 新增 `knob_audit`：多集逐类 F1 前后对比 + `harmful_classes`/`summary.any_harmful`。依据 r488（压 insufficient .5 在 dev2×3+n05×3 均值 +1.29pp、0 类受伤）。
- 可复现索引第 9 项；`test_knob_audit.py` 3 述；全量 **925**。

## 0.5.63 — 2026-12-26（可复现结果索引扩容 + 漂移守卫）

| 项 | 值 |
|---|---|
| 版本 | 0.5.63（四文件 `__version__` 一致） |
| 单元测试 | **922 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.63-py3-none-any.whl` |

### 本版内容
- `docs/REPRODUCIBLE_RESULTS.md` 增第 7 项（calib_auto target refutes macro +0.87pp）与第 8 项（service_pipeline autocalib demo：model_acc .8621、auto 覆盖 .7931/acc .9304）；新增 `examples/service_autocalib_demo.json`。
- `test_reproducible_results_index.py` 3 述：引用文件存在性 + 第7/8项数值锁定（防漂移）。全量 **922**。

## 0.5.62 — 2026-12-26（service_config 增 autocalib 场景块）

| 项 | 值 |
|---|---|
| 版本 | 0.5.62（四文件 `__version__` 一致） |
| 单元测试 | **919 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.62-py3-none-any.whl` |

### 本版内容
- `service_config` 场景块 `autocalib {target,trigger,weight,ratio,down_insufficient}`；`service_pipeline --config` 在温度/platt 后应用 `calib_auto.adjust_probs` 并写 `rep.auto_calib`。把已验证"压过预测类"旋钮接入场景配置（r472/r483）。校验范围。
- `test_service_config_autocalib.py` 4 述；全量 **919**。

## 0.5.61 — 2026-12-26（calib_auto 泛化目标类 --target-class）

| 项 | 值 |
|---|---|
| 版本 | 0.5.61（四文件 `__version__` 一致） |
| 单元测试 | **915 passed** |
| 工具数 | **94** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.61-py3-none-any.whl` |

### 本版内容
- `calib_auto --target-class`：护栏抬任意类（默认 supports，可 refutes），触发 `mean_p_<target><trigger`；`adjust_probs/calibrate` 增 `target_class`，报 `mean_p_target`；`calib_audit_report`/`service_pipeline` 透传。后处理旋钮非模型能力。依据 r483。
- `test_calib_auto_target.py` 3 述；全量 **915**。

## 0.5.60 — 2026-12-26（calib_audit_report 校准+数据审计一体化离线报告）

| 项 | 值 |
|---|---|
| 版本 | 0.5.60（四文件 `__version__` 一致） |
| 单元测试 | **912 passed** |
| 工具数 | **94** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.60-py3-none-any.whl` |
| wheel SHA256 | 见 verify_install 输出 |

### 本版内容
- 新增 `calib_audit_report`：`--data` + ≥1 `--probs` → JSON/HTML：各视图指标（diagnose）、label-free 自动校准决策与 macro 前后（adjust_probs）、≥2 视图标签噪声分桶（triage）。串起 r468–r481 有效插件为可复现工作台。自包含纯离线。
- `test_calib_audit_report.py` 4 述；全量 **912**。

## 0.5.59 — 2026-12-26（error_attrib 增 triage 多视图标签噪声分桶）

| 项 | 值 |
|---|---|
| 版本 | 0.5.59（四文件 `__version__` 一致） |
| 单元测试 | **908 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.59-py3-none-any.whl`，832,747 B |
| wheel SHA256 | `3b18793bd1695a23fd5ca23945697c997b6f0763b1de81ef9473bb4b35162bb6` |

### 本版内容
- `error_attrib triage`（≥2 概率视图）：按"跨视图一致 + 2-gram 重叠"分 correct/recoverable/unstable/hard_representation/suspected_label_noise，报 `recall_if_exclude_suspected`。依据 r479（dev2 supports 高置信错 95% 视图一致、28% 低重叠疑噪声）。一致性=代理，非金标。
- `test_error_attrib_triage.py` 3 述；全量 **908**。

## 0.5.58 — 2026-12-26（service_pipeline 接入 --auto-calib）

| 项 | 值 |
|---|---|
| 版本 | 0.5.58（四文件 `__version__` 一致） |
| 单元测试 | **905 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.58-py3-none-any.whl`，831,562 B |
| wheel SHA256 | `0b3e40d5ea1b0ee982f4b34b9d241a5004f175490078d394ef12f922d6ec3587` |

### 本版内容
- `service_pipeline` 接入 `calib_auto`（`--auto-calib`）：整批 `mean_p_supports<--ac-trigger`(.28) 才护栏抬 supports，可选 `--ac-down-insufficient`；probs 重归一、报告含 `auto_calib`。`calib_auto.adjust_probs()` 新增。
- 依据 r468–r477（场景开关，非全局增益）。
- `test_auto_calib_pipeline.py` 4 述；全量 **905**。

## 0.5.57 — 2026-12-26（calib_auto 增 --down-insufficient）

| 项 | 值 |
|---|---|
| 版本 | 0.5.57（四文件 `__version__` 一致） |
| 单元测试 | **901 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.57-py3-none-any.whl`，831,058 B |
| wheel SHA256 | `bb7e9e12d4bad2c1600d9740654a257f98732c43af383449005f3e3ddb50dad6` |

### 本版内容
- `calib_auto` 增 `--down-insufficient <w<1>`：先 prior_adjust 式下压过度预测的 insufficient（×w），可叠加门控式 supports 抬权；报告加 `down_insufficient_changed`。依据 r472（压 insuff 最稳健单操作 4/5；组合部分集协同）。
- `test_calib_auto.py` 6 述；全量 **901**。

## 0.5.56 — 2026-12-26（calib_auto 无标签自动校准）

| 项 | 值 |
|---|---|
| 版本 | 0.5.56（四文件 `__version__` 一致） |
| 单元测试 | **899 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.56-py3-none-any.whl`，830,663 B |
| wheel SHA256 | `e773f34f0dc0e2daa3653efb044c957b36db5baa26759dd26edf0c51df972738` |

### 本版内容
- 新增 `tools/calib_auto.py`：只读模型输出 `mean_p_supports`（<`--trigger` .28 才启用），对"supports 接近次高（≥`--ratio` .6）"的行护栏式抬权（`--weight` 2.5）；有 gold 报前后 macroF1/逐类。纯 stdlib、`utf-8-sig`。
- 依据 r468–470（dev2 held-out +2.3pp；但高召回集有害 ⇒ 场景开关；触发阈值 5 集 5/5）。启发式阈值，需按语料复核。
- `test_calib_auto.py` 4 述；全量 **899**。

## 0.5.55 — 2026-12-26（error_attrib 错误归因）

| 项 | 值 |
|---|---|
| 版本 | 0.5.55（四文件 `__version__` 一致） |
| 单元测试 | **895 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.55-py3-none-any.whl`，828,159 B |
| wheel SHA256 | `1ece16fb90c4c834e345d26a57a84dd10b3c61b0a15a8bf238de45a3ca63de97` |

### 本版内容
- 新增 `tools/error_attrib.py`：混淆 + 逐类 P/R/F1；对 `--label`（如 refutes）错误按表面证据充分性拆 `low_evidence_artifact`（稀疏→疑标签瑕疵）vs `fine_conflict_missed`（真弱）。纯 stdlib、`utf-8-sig` 读。
- 随包真实数据 `examples/data/n05_ref_eval.jsonl`(145 粤语三态)+`n05_ref_probs_s17.jsonl`：复现 r461+r462（acc .8552/macroF1 .8474/refutes 召回 .6458；正确 31/疑标签瑕疵 6/真冲突漏判 11）。
- `test_error_attrib.py` 3 述；全量 **895**。

## 0.5.54 — 2026-12-26（cross_model_agree 增 --target 误差分解）

| 项 | 值 |
|---|---|
| 版本 | 0.5.54（四文件 `__version__` 一致） |
| 单元测试 | **892 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.54-py3-none-any.whl`，825,402 B |
| wheel SHA256 | `deb5c92ffa5535cd107872d5e19fc253eb9f627137d418d9dc5a7a961ed5a527` |

### 本版内容
- `cross_model_agree screen` 增 `--target NAME`（+`--consensus-min`，默认 2）：把目标模型误判拆成【标签噪声】（≥N 其它模型也判非标签 ⇒ 该对其实相关）与【真误差/目标特异】；输出 `decomposition`（整体 + 按噪声桶的 target_fp/label_noise_fp/genuine_fp/label_noise_share_of_fp/genuine_rate）。
- 随包真实数据复现研究 r458：`--target g25` → 整体 27 FP = **17 标签噪声 + 10 真误差**（噪声占 63.0%、真误差率 4.67%）；干净桶 3 FP 全真误差；高重叠桶 24 = 17+7。
- `test_cross_model_agree.py` +2 述（合成分解 + 真实数据分解）；全量 **892**。读取 utf-8-sig（BOM 容错）。

## 0.5.53 — 2026-12-26（cross_model_agree 多模型鲁棒性/一致性）

| 项 | 值 |
|---|---|
| 版本 | 0.5.53（四文件 `__version__` 一致） |
| 单元测试 | **890 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.53-py3-none-any.whl`，824,870 B |
| wheel SHA256 | `f4a69412f837a8d5a7c6c6c841c810100125d823b8561e9188b0a2a6075313c6` |

### 本版内容
- 新增 `tools/cross_model_agree.py`：多模型鲁棒性+一致性筛查（区分模型误差 vs 候选标签噪声）。per-model 整体/分桶误判率 + 跨模型一致性（任一/≥2/全部模型判"非 assumed"）。纯 stdlib、导入不拉 torch、`_NOT_gold`。
- 随包真实数据 `examples/data/{cm_cands.jsonl,cm_probs_g25,cm_probs_g22,cm_probs_g18b}.jsonl`（214 自然粤语不足候选+3模型）→ 复现研究 r453：干净桶 FP 3/0/0；高重叠桶 ≥2 模型一致 30/89、三模型全一致 17/89；干净桶 ≥2 一致 0。
- `test_cross_model_agree.py` 4 述；全量 **890**。注：读取用 utf-8-sig（BOM 容错）；wheel 含时间戳，verify_install 自建 SHA `2ba55528…` 同版等价。

## 0.5.52 — 2026-12-26（robust_screen 增服务闸门评估）

| 项 | 值 |
|---|---|
| 版本 | 0.5.52（四文件 `__version__` 一致） |
| 单元测试 | **886 passed** |
| verify_install | **ok=true（12 步全过）** |
| wheel | `yuejian_eval-0.5.52-py3-none-any.whl`，821,979 B |
| wheel SHA256 | `a87ea8b33868a43b67a89bee71344cad0b8a8a6954c046369f0b81b49e0469b2` |

### 本版内容
- `robust_screen screen` 增 `--gate-conf` / `--gate-margin`：模拟部署闸门（`max_prob≥conf` 且 `top1−top2≥margin`），报告整体与各噪声桶的**覆盖率 / 自动接受数 / 接受集错误率**；`by_noise` 每桶补 `mean_conf`/`mean_margin`。研究 r451 G1 S2-v2 闸门分析软件化。
- 回收：`--gate-conf 0.90 --gate-margin 0.00` → 干净桶覆盖 **92.7%（51/55）**、接受集错误 **0.0%**、整体接受集错误 7.46%（测试锁）。
- `test_robust_screen.py` 9 述（+2：gate 只收高置信、随包真实数据 gate 回收）。注：wheel 含时间戳，verify_install 自建 SHA `7df78a45…` 同版等价。

## 0.5.51 — 2026-12-26（鲁棒性/误报筛查 robust_screen：构造候选 + 噪声分桶）

| 项 | 值 |
|---|---|
| 版本 | 0.5.51（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **884 passed**（Windows CPython 3.12） |
| verify_install | **ok=true（12 步全过；external_cli 36、backend_cli 36 coverage 1.0）** |
| wheel | `yuejian_eval-0.5.51-py3-none-any.whl`，821,488 B |
| wheel SHA256 | `5dafd42a685b49a5df9a705b8c67f33a7c98de3f3f6dbe7611171213b693eaf9` |
| sdist | 本轮未构建 |

### 本版内容
- `tools/robust_screen.py`：`construct`（自然句池→同页异句候选，`assumed_relation` 默认 insufficient，`_NOT_gold`）+ `screen`（概率 argmax → 整体误判率 + 预测分布 + 按 `char_jaccard` 噪声分桶误判率）。纯 stdlib、导入不拉 torch。把 G1-S2 自然粤语鲁棒性研究接入工作台。
- 随包真实数据 `examples/data/{s2_cands_110.jsonl,s2_g25_probs.jsonl}` → 复现整体误判率 **0.2091**、干净桶（≤0.10, n=55）**0.0182**（回归测锁死）。
- `test_robust_screen.py` 7 述；全量 884 通过。注：wheel 含时间戳，verify_install 自建 wheel SHA 为 `eb0cd26c…`，同版等价。

## 0.5.50 — 2026-12-26（生成式判官评测 gen_judge_eval 收口：关系/选择/字符定位 + 离线基线 + 真实样例）

| 项 | 值 |
|---|---|
| 版本 | 0.5.50（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **877 passed**（Windows CPython 3.12） |
| verify_install | **ok=true（12 步全过；external_cli 36、backend_cli 36 coverage 1.0）** |
| wheel | `yuejian_eval-0.5.50-py3-none-any.whl`，818,832 B |
| wheel SHA256 | `16ec462cc950022dbc9c8da303588dce4e93d758add89f44840a1412e78c36fd` |
| sdist | 本轮未构建（可 `python -m build --sdist`） |

### 本版内容（由 0.5.49 的多次本地迭代收口为一个发布）
- `tools/gen_judge_eval.py`：通用**生成式/任意文本预测器**判官评测，三任务 —— 关系 `macroF1`、证据选择 `selector_acc`（候选洗牌去偏）、字符定位 `char-P/R/F1`（quote→字符偏移，`无误`→空、漏计不伪造）。纯 stdlib 核心、模型经 `predict_fn` 注入、`make_hf_predictor` 懒加载。失败/空/不可解析=计错。
- **内联 SVG HTML 报告**（`--html`）：relation 每类 F1 条+3×3 混淆矩阵；select/span 条形图；只含数值不含原文。
- **内置 difflib 离线基线**（`--task span --baseline difflib`，无需模型/GPU）+ 随包真实粤语样例 `examples/data/span_valslice_150.jsonl`（150 抽样，金标 106）→ 复现 char-F1≈**0.3325**（回归测锁死）。
- 接入一键 demo（八个 demo 全离线）；`examples/README` 补真实数据/基线用法。
- 注：wheel 含时间戳，同源码两次构建 SHA 不同（verify_install 自建 wheel SHA 为 `7c9ad90a…`），均属本版等价产物。

## 0.5.38 — 2026-12-25（paired_test 统计严谨性：MDE + 非等效声明）

| 项 | 值 |
|---|---|
| 版本 | 0.5.38（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **792 passed**（Windows CPython 3.12） |
| verify_install | **ok=true（12 步 CLI 全过）** |
| wheel | `yuejian_eval-0.5.38-py3-none-any.whl`，780,997 B |
| wheel SHA256 | `a570be68d117428bdb7203f7fb234017171ab69032df924f26e90dbdd72cb29f` |
| sdist | `yuejian_eval-0.5.38.tar.gz`，748,704 B |
| sdist SHA256 | `f85d2fd83658853bc66e77eaf1ab2f803cf037358beba30313a3010a8e32f04a` |

### 修复的真实缺陷
- `paired_test.compare()` 只报 McNemar p，易被误读成「p 不显著=等效/无退化」。新增 `discordant_rate` + 近似 **`mde`**（≈2.8·√(p_d/n)，α=.05 / power .80）+ `note` 明确 p≥.05 仅表示「本次 n 下未检出差异」；McNemar 本就按**逐条正确率**（非 macroF1）。2 守卫测试锁死；`test_paired_test`+`test_ab_seeds` 20 OK。

## 0.5.37 — 2026-12-25（fail-closed 出网闸 + Linux 用户回执 + sdist）

| 项 | 值 |
|---|---|
| 版本 | 0.5.37（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **790 passed**（Windows CPython 3.12） |
| verify_install | **ok=true（12 步 CLI 全过）** |
| wheel | `yuejian_eval-0.5.37-py3-none-any.whl`，780,751 B |
| wheel SHA256 | `c5ed68d5c52bc8b536c7e7da6ae5f93b5488ce68fd08e3fc884ab1305ea9ba4e` |
| sdist | `yuejian_eval-0.5.37.tar.gz`，748,494 B |
| sdist SHA256 | `7d6e58598fdf007827bd5bf5a36d6d0ccfbb6f24a7bc2da1dbeb51d215a82fae` |
| sdist 安装 | `pip install --no-index --no-deps --no-build-isolation --target <t> <sdist>` → Successfully installed 0.5.37；`python -m yuejian_eval --version` → 0.5.37 |
| Linux 用户回执 | `scripts/w04_user_receipt.py`（装好 wheel、中性 cwd、PYTHONPATH=target）RC=0，checks 全 true，spanF1 .8676 / stress .9286（与 Windows 一致）；回执 `scripts/w04_receipt_linux.json` |

### 修复的真实缺陷
- `tools/api_backend.py` 非 `--dry-run` 直接对 `base_url` 发 POST，**无授权校验**（"未授权⇒零外发"未落实）。新增 `G_REMOTE` **fail-closed 闸**：发请求前校验，缺失即 `PermissionError` / CLI 退出码 3 / 零请求；`--dry-run` 与测试注入 opener 不受影响。3 新单测。

## 0.3.7 — 2026-12-22（W01 打包修复 + 首次 Linux 验证）

| 项 | 值 |
|---|---|
| 版本 | 0.3.7（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **294 passed**（Windows CPython 3.12）；**294 passed on Linux CPython 3.10.12**（glibc 2.35） |
| smoke | **26 门全绿**（源码树；wheel 内给可执行提示） |
| wheel | `yuejian_eval-0.3.7-py3-none-any.whl`，**129,157 B**（含 `yuejian_tools/data` 约 24 KB 演示数据） |
| wheel SHA256 | `00045f60bbaea9a03406717aa53fa363a1881299624b9d27dd109996f7510a22` |
| Linux 安装 | `python3 -m pip install --no-index --no-deps --target w037target <whl>` → `Successfully installed`；三模块版本 0.3.7 |
| Linux 运行 | `examples root → …/yuejian_tools/data`；`studio_workbench build` → **60,364 B**（span F1 .8676）；`span_probe score` → **P .9365 / R .8082 / F1 .8676 / clean-FA 0/11** |
| 复现性 | 从提交源码**全新 clone 重建** wheel：同尺寸 120,237 B（0.3.6）/ 129,157 B（0.3.7）且所有代码模块字节一致；仅 `LICENSE`（CRLF）与 `RECORD`（构建元数据）不同 —— 未启用 `SOURCE_DATE_EPOCH` 确定性打包 |

### 修复的真实缺陷
- 已安装 wheel 里 `studio_workbench build` / `smoke_ci` 因按模块路径找 `examples/` 而 `FileNotFoundError`（本次 Linux 实测发现）。
- 新增 `find_examples_root()`：显式参数 → `$YUEJIAN_EXAMPLES` → 包内 `data/` → `yuejian_tools/data/` → 源码树 `examples/` → `./examples`，
  且只接受真正含 `span_w02/` 或 `v7_pairwise/` 的目录，避免无关 `data/` 目录抢占。
- `smoke_ci` 的致命检查移入 `main()`（import 无副作用），并给出可照抄的提示而不是堆栈。

## 0.3.6 — 2026-12-22（W04 Studio 本地工作台）

| 项 | 值 |
|---|---|
| 版本 | 0.3.6（`yuejian_eval` / `local_backend` / `span_backend` 三者一致，`test_version` 校验） |
| 单元测试 | **291 passed**（本机 CPython 3.12） |
| smoke | **26 门全绿**（新增 Studio 门） |
| wheel | `yuejian_eval-0.3.6-py3-none-any.whl`，**120,237 B** |
| wheel SHA256 | `31224a634bfe7e2ff27977934dc566598b5e2d23cdcbadc8276cf702773e577a` |
| 干净 venv 安装 | `%TEMP%\w036venv` 离线 `--no-index --no-deps` 装成功；三模块版本均 0.3.6；`yuejian_tools.studio_workbench` 可用并成功 build |
| 渲染验证 | 产物 `dist/studio_workbench.html` **60,638 B**；无 `http://`/`https://`/`<script src`/`<link `；headless Edge DOM 实测含 `86.8%`（跨度 F1）、`92.9%`（压力准确率）、`0/11`（干净误报）、**18 个 `<mark>`**、**31 张样本卡** |

### 内容（W04）
- `tools/studio_workbench.py`：单文件离线 HTML，五个页签——概览 / 样本·证据高亮 / 压力 / 对照 / 脱敏导出；
  浏览器内 `FileReader` 导入 JSONL 并自动分类（跨度样本/跨度预测/压力对/关系样本/预测），可重算指标；
  `sanitize` 子命令输出**仅含 id/标签/偏移/统计 + 输入 SHA-256** 的脱敏报告（不含问题/回答/证据原文）。
- 内置数据为真实产物：W02 的 30 条 H0 跨度输出（F1 .868，干净误报 0/11）+ W03 的 42 条压力对与 g25 s17 逐条预测（39/42 = .929）；关系页仅 4 条演示夹具，页面明确标注「不代表模型性能」。
- 限制：浏览器内导入与打印/PDF 为人工验证，未进 CI；单文件工作台用于本机复核，不是多用户服务。

## 0.3.5 — 2026-12-22（W02 真实 Span 适配）

| 项 | 值 |
|---|---|
| 版本 | 0.3.5（`pyproject.toml` / `yuejian_eval.__version__`） |
| 单元测试 | **280 passed**（本机 CPython 3.12） |
| smoke | **25 门全绿**（新增 span-probe 门） |
| wheel | `yuejian_eval-0.3.5-py3-none-any.whl`，**109,961 B** |
| wheel SHA256 | `abd0b1d52d3402726ebd77cd7284bb017a7b3cf6f41336d1ffcc0fdef7850ad1` |
| 干净 venv 安装 | `%TEMP%\w035venv`，`pip install --no-index --no-deps --find-links dist yuejian-eval` → `version 0.3.5`；`span_probe score` 在**未安装 torch** 的环境跑通（torch 为可选依赖，惰性导入） |

### 内容（W02）
- 新增 `span_backend.py`（`HFCharSpanBackend` + `char_span_prf` + `validate_spans` + `merge_token_predictions`），
  输出**原文 Unicode code point 半开**字符坐标，`answer[start:end] == text` 逐条断言；失败显式 `status="failed"`，不猜。
- 新增 `tools/span_probe.py`（`check` / `score`）：固定分母、unknown/failed 单列、**clean 行误报行数**单列、按 source 分组。
- 新增 `examples/span_w02/`（30 条工程样本：19 条注入错误 + 11 条干净；zh 27 / yue 3）与中文 QA prompt 模板。
- 真实模型验证：`lettucedect-v2-mmbert-base`（`ModernBertForTokenClassification`）30/30 completed、0 failed、
  micro **P .9365 / R .8082 / F1 .8676**、clean 误报 **0/11**、最弱=短数字跨度（R .476）。详见 `docs/CASE_STUDIES.md §20`。
- 限制：样本是**工程构造**（注入错误片段），非自然/人工金标；单模型单次；只证明工作台**接入与坐标正确性**，不代表自然中文定位已解决。

## 0.3.4 — 2026-12-22

| 项 | 值 |
|---|---|
| 源码 commit | `95c03df`（W01 打包与修复见下一条 commit） |
| 版本 | 0.3.4（`pyproject.toml`） |
| 单元测试 | **260 passed**（`python -m unittest discover -p "test_*.py"`，本机 CPython 3.12） |
| smoke | **23 门全绿**（`tools/smoke_ci.py`） |
| wheel | `yuejian_eval-0.3.4-py3-none-any.whl`，101,671 B |
| wheel SHA256 | `62643067994edd7b40a635385aebdb88f96cbc827f6bb9adeb7a13f215ce0d36` |
| 安装回执 | `dist/W01_INSTALL_RECEIPT.json`（Windows 干净 venv，`--no-deps --no-index` 离线装） |

### 打包内容（W01 修复项）
- 轮子里除 6 个核心模块（`yuejian_eval / safety / adapters / runner / mock_server / local_backend`）外，
  现**包含 32 个 `yuejian_tools/*` 工作台模块**（service_pipeline、audit_data、acceptance、annotate_kit、
  stress_report、xling_probe、compare_models、report_html、smoke_ci …）。
  之前只打核心 6 个模块，`pip install` 后拿不到任何工作台工具——这是本轮修掉的实际缺陷。
- `yuejian_tools/__init__.py` 顶部把自身目录加入 `sys.path`，因此工具间既有的扁平导入
  （`import audit_data as ad`）在安装态照常工作，脚本态 `python tools/xxx.py` 也不变。

### 实际验证（不是回执数字）
| 环境 | 步骤 | 结果 |
|---|---|---|
| Windows CPython 3.12，干净 venv | `pip install --no-deps --no-index wheel` | ✅ 装成功 |
| 同上 | `import yuejian_eval / from yuejian_tools import service_pipeline,audit_data,acceptance` | ✅ |
| 同上 | 检查 `sys.modules` 里是否出现 torch/transformers/numpy/pandas | ✅ **一个都没有**（纯离线、无 ML 依赖可用） |
| 同上 | `yuejian --help`、`python -m yuejian_tools.annotate_kit --help`、`service_pipeline --help` | ✅ 退出码 0 |
| 同上 | 端到端 SDK：`service_pipeline.run(rows)` + `conflict_queue(rows,data)` | ✅ auto 1 / human 2 / queue 0 |
| Linux CPython 3.10.12（服务器，`--target` 安装） | 同上导入 + e2e + 两个 CLI `--help` | ✅ `linux import ok`、auto 1、ML modules `[]` |

### 已知限制（如实登记）
- 服务器无 `python3-venv`（`ensurepip` 缺失），Linux 侧用 `pip install --target` + `PYTHONPATH` 验证，
  不是严格的 venv 隔离；要做到 Windows/Linux 双 venv CI 需在 CI runner（GitHub Actions）上跑。
- wheel **不含** `docs/`、`examples/`；这些随源码包分发。
- 未发布到 PyPI；公开仓仍为 preview，未确权内容不推公开分支。
- 本台账不构成「已通过用户验收」：尚无独立第三方按 quickstart 安装（W06 目标 ≥4 名真实用户）。
## 0.3.8 — 2026-12-22（通用后端 + 多来源任务 Stress）

| 项 | 值 |
|---|---|
| 版本 | 0.3.8（`yuejian_eval` / `local_backend` / `span_backend` 一致） |
| 单元测试 | **310 passed**（Windows CPython 3.12）；Linux CPython 3.10.12 复跑见下 |
| smoke | **27 门全绿**（新增 task_stress 门） |
| 新增模块 | `backends.py`（mock / openai / command / local 四种后端统一注册，内联 api_key 直接拒绝） |
| 新增工具 | `tools/task_stress.py`（check / score / run），固定分母、失败与缺失显式计入 |
| 新增数据 | `examples/stress_tasks/task_pairs.jsonl` 24 对（qa/summary/table 各 8：3 支持 / 3 反驳 / 2 不足） |
| 真实测量 | g25 seed17，24/24 完成：**总体 .9583（23/24）**，qa 8/8、table 8/8、summary 7/8；唯一错例=summary 的 refutes 判成 supports |
| 标签序坑（复发并纠正） | g25 `config.id2label`=entailment/neutral/contradiction，但派生模型**按位置序 [supports, refutes, insufficient] 解码**；按名映射得假 .375，按位置得真 .9583 |

## 0.3.9 — 2026-12-22（真实文本多形态任务 Stress）

| 项 | 值 |
|---|---|
| 版本 | 0.3.9 |
| 单元测试 | **313 passed**（Windows py3.12）；Linux py3.10.12 见下 |
| smoke | **28 门全绿**（新增 task_stress_real 门） |
| 新增数据 | `examples/stress_tasks/task_pairs_real.jsonl`：**120 条真实文本**（CFEVER **train** 句与人金标），三形态 qa_short/summary_para/table_kv 各 40；每对带 `perturbation`/`source_uid`/`page_title` 可审计 |
| 真实测量 | g25 seed17（位置序解码），120/120 完成：**总体 .775（93/120）**；qa_short .850 / summary_para .700 / table_kv .775；supports .833、refutes .667、insufficient .833；最弱格 summary_para refutes 8/14=.571 |
| 构建期修正的 2 个语料缺陷 | ① 曾把「非同证据句」当证据（标签错）；② 曾把多句金证据截成一句（table supports 假跌 12/16→4/16）。修正后 table_kv 由 .600 → .775 |
## 0.3.10 — 2026-12-23（留出集形态压力）

| 项 | 值 |
|---|---|
| 版本 | 0.3.10 |
| 单元测试 | **316 passed**；smoke **29 门** |
| 新增数据 | `examples/stress_tasks/task_pairs_real_dev.jsonl`：120 对，**全部 CFEVER dev 页**（与 train 页集页面级不相交，测试守护） |
| 基线 | g25 s17：**总体 .7583（91/120）**，qa_short .825 / summary_para .700 / table_kv .750 |
| 要点 | train 页集 .775 vs dev 页集 .7583 —— 差距很小，说明 W06 的形态发现不是记忆效应 |
## 0.3.11 — 2026-12-23（600 对功效压力集 + 形态效应更正）

| 项 | 值 |
|---|---|
| 版本 | 0.3.11 |
| 单元测试 | **320 passed**；smoke **30 门** |
| 新增数据 | `examples/stress_tasks/task_pairs_600.jsonl`：600 对（每形态 200；sup240/ref210/insuff150），**CFEVER dev+test 页**（412/188），363 个页面，与 train 页集不相交 |
| 基线 | g25 s17：**总体 .805（483/600）**，SE 1.62pp；qa .805 / summary .790 / table .820 |
| 更正 | n=120 时看到的 .85/.70/.775 形态差，在 n=600 下收敛为 .805/.790/.820 —— 大差距主要是小样本噪声 |
## 0.3.12 — 2026-12-23（compare：把增益放到噪声尺度上看）

| 项 | 值 |
|---|---|
| 版本 | 0.3.12 |
| 单元测试 | **321 passed**；smoke 30 门不变 |
| 新增 | `task_stress.py compare PAIRS a.jsonl b.jsonl [--labels=a,b]`：每模型一行 accuracy / **SE(pp)** / 逐形态，非基准模型另给 `delta_vs_<base>_pp` 与 **sigma**（delta÷基准SE） |
| 由来 | W06–W08 曾在 120 对集上得到 +3.3pp「增益」，600 对下消失；工具强制每次比较都报噪声尺度 |
## 0.4.0 — 2026-12-23（stress_build：把压力集构造器做成产品能力）

| 项 | 值 |
|---|---|
| 版本 | 0.4.0 |
| 单元测试 | **326 passed**；smoke **31 门** |
| 新增 | `tools/stress_build.py build/check`：从带标签语料按**已验证规则**生成三形态压力集；`page_pool` 字段支持「一行一 claim」语料提供同页 donor |
| 规则固化 | 证据必含**全部**金句（不截断）；insufficient=同页不同真实句（len≥10、Jaccard≤.10、非金）；每形态每页最多一次；table_kv 原文整句保留 |
| 夹具 | `examples/stress_tasks/corpus_dev_mini.jsonl`：50 条真实 CFEVER **dev** 行（带 page_pool），构建得 66 对（27/24/15），按 seed 可复现 |
## 0.4.1 — 2026-12-23（calib_report：校准 + 弃权策略报告）

| 项 | 值 |
|---|---|
| 版本 | 0.4.1 |
| 单元测试 | **332 passed**；smoke **32 门** |
| 新增 | `tools/calib_report.py`：ECE / 可靠性分箱 / 选择性准确率 / 阈值路由策略（覆盖率、自动准确率、送审量、错误拦截率、ref↔ins 混淆拦截率）/ 分形态 ECE |
| 实测（600 对功效集 g25） | accuracy .805、ECE **.026**；conf≥0.80 → 自动归档 **61.7% @ .892**，拦下 **65.8%** 错误、53.1% ref↔ins 混淆；分形态 ECE qa .056 / summary .079 / table .050 |
| 对照（g30 难负例 margin） | accuracy .783 但 ECE **.120**、mean conf .904 → 机制不仅降准确率还破坏校准 |
## 0.4.2 — 2026-12-23（calib_report：阈值拟合/评估分离）

| 项 | 值 |
|---|---|
| 版本 | 0.4.2 |
| 单元测试 | **338 passed**；smoke **33 门** |
| 新增 | `--fit-on/--eval-on/--target`：在**一个 split 上拟合**路由阈值、在**另一个 split 上评分**；`fit_policy`/`apply_policy`/`markdown_fit` |
| 实证（600 对，g25） | dev→test 目标 .90：分形态覆盖 .511@.927 vs 全局 .388@.918；目标 .85：.761 vs **.851**；反向 test→dev：.502 vs **.675** |
| Bootstrap（400×半分） | 覆盖率差 **+4.4pp，95% CI [−17.5, +28.2]**，分形态平均自动准确率 .887 < 目标 .90 |
| 结论 | **分形态阈值在本样本量（每形态 58–142 条）不成立**；服务继续用 W12 的全局阈值 |
## 0.4.3 — 2026-12-23（aggregate_audit：逐条配对+聚合审计）

| 项 | 值 |
|---|---|
| 版本 | 0.4.3 |
| 单元测试 | **342 passed**；smoke **34 门** |
| 新增 | `tools/aggregate_audit.py`：四臂（concat / max / vote / first）在任意多证据语料上对**任意本地模型**量化聚合收益，输出 accuracy、supports 召回、按 n_evidence 分解、`delta_concat_minus_vote_pp` |
| 实测（CFEVER 多证据 claim，g25） | concat **.8684（dev 1132）/.8593（test 533）** vs vote .7253/.6792 vs max .6882/.6473 → map-reduce 推理 **−14.3pp/−18.0pp** |
| 诊断 | 不是长输入稀释（concat 随证据数上升：test n_ev=3 .917、n_ev=4 .933），而是训练/推理分布错配；聚合要成立必须先按逐条配对训练，且需超过 14–18pp 门槛 |
## 0.4.4 — 2026-12-23（打包契约 + 安装指南）

| 项 | 值 |
|---|---|
| 版本 | 0.4.4 |
| 单元测试 | **349 passed**（+7 packaging）；smoke **34 门** |
| 新增 | `test_packaging.py`：元数据齐备、版本三处一致、脚本入口可解析、`tools/data/**` 全部被 package-data 覆盖、核心工具在无 torch/transformers 环境可导入 |
| 元数据 | 增加 keywords、Development Status/受众/MIT/Python3.10-3.12/AI 分类器、`[project.urls]`、`ml` 可选依赖（核心仍**零依赖**） |
| 文档 | `docs/INSTALL.md`：离线安装、模型命令、平台状态（Windows py3.12 / Ubuntu py3.10.12 已验证；macOS 未验证·纯 Python 无扩展） |
## 0.4.5 — 2026-12-23（export-probs + 服务端到端 smoke）

| 项 | 值 |
|---|---|
| 版本 | 0.4.5 |
| 单元测试 | **353 passed**；smoke **35 门** |
| 新增 | `task_stress.py export-probs PAIRS PREDS OUT`：压力测试分数 → 服务流水线概率文件；保留每条预测自己的 `order`、带 `gold`/`shape`、**无分数行直接丢弃而非补零** |
| 实测（600 对，g25，conf .70） | 自动归档 73.0% @ .8699；人工 162 条(27%)+抽样 22 条；期望准确率 **.8050 → .8956**（全部返工上限 .9000）→ **30.7% 人工换 99.5% 返工收益** |
| 冲突队列实测 | 规则队列命中错误 .145、低置信队列 .658 → 规则只作排序，置信度才是主键（复现 r190 口径） |
## 0.4.6 — 2026-12-23（--slot-report：槽位旗标能否当队列第二把钥匙）

| 项 | 值 |
|---|---|
| 版本 | 0.4.6 |
| 单元测试 | **356 passed**；smoke **36 门** |
| 新增 | `service_pipeline --slot-report`：逐旗标错误率（miss_num/neg_flip/overlap）+ 队列内分组 + **排序检验**（confidence_only vs flag_first 的错误召回@10/25/50%）+ 显式裁决字段 |
| 实测（600 对，g25，conf<.80） | 旗标全局有信号（overlap<.5 .2425 vs ≥.5 .1353；neg_flip .2404 vs .1855）、队列内也分得开（.3815 vs .1930），但**排序无收益**（dev 50% +3.8pp，test 50% −8.0pp，方向不一致）→ `no re-ordering gain: keep confidence as the only key` |
| 附带判据 | `compare` 类旗标跨 split 反转（dev .2885 / test .0800），明确标注不可入产品 |
## 0.4.7 — 2026-12-23（二分类分母修正 + 配置端到端）

| 项 | 值 |
|---|---|
| 版本 | 0.4.7 |
| 单元测试 | **360 passed**；smoke **37 门** |
| 修缺陷 | `binarize()` 原样保留三态 `gold`，使 150 条 insufficient 金标永远判错却计入分母 → model_acc 假 **.6417**；现显式剔除并计入 `gold_dropped`，真值 **.8556**（同 450 行公平对照：三态 .8133 → 二分类 .8556，+4.2pp） |
| 服务口径 | **二分类阈值不可沿用三态**：conf .80 归档准确率 .7985（低于模型自身 .8556），需 conf .95 才 .9355（覆盖 .258）→ 换任务形态必须重拟合阈值 |
| 新增 | 示例配置 `examples/stress_tasks/service_config_600.json`（6 场景一条命令跑完，含离线 HTML）；测试保证配置路径与直接命令行逐项一致 |
## 0.4.8 — 2026-12-23（counterfactual_build：可证明的受控反例 + 配对审计）

| 项 | 值 |
|---|---|
| 版本 | 0.4.8 |
| 单元测试 | **364 passed**；smoke **38 门** |
| 新增 | `tools/counterfactual_build.py`：`build`（数字扰动 / 方向翻转，成对 control+alter，方向翻转有"同一命题"护栏）+ `audit`（逐臂准确率、预测分布、**配对差 detection_gap_pp**） |
| 实测（g25，CFEVER dev/test supports） | 数字·对照 .8289 / 数字·扰动 **.8246**（−0.4pp）；方向 8/8（n=8 仅示意）→ **模型会判矛盾**；真弱项是**正常数字句被误判 refutes（35/228=.153）** |
| 科研含义 | 自然 refutes .781 是**误报问题**而非检测问题 → 下一批训练应加"数值一致性正例"，而不是继续造矛盾样本 |
## 0.4.9 — 2026-12-23（local_tristate：任意 HF 关系模型接入，标签序必须自己声明）

| 项 | 值 |
|---|---|
| 版本 | 0.4.9 |
| 单元测试 | **368 passed**；smoke **39 门** |
| 新增 | 后端 `local_tristate`：`{"kind":"local_tristate","model_dir":...,"labels":[...],"max_length":384}`，`labels` 必须给 2 或 3 个不重名标签，**按位置序解码**（绝不用 `config.id2label`） |
| 护栏 | logits 数与声明标签数不符直接 `BackendError`，实测真权重报 "produced 3 logits but 2 labels were declared"，不会静默取前 N 个 |
| 真模型验证 | Linux 上 g25 走该后端复现管线已存预测 **120/120 一致、acc .8083**；另一权重 g33_numpos 同路径 acc .8333 |
## 0.5.0 — 2026-12-23（decision_rule：事后规则必须过留出集，一行收益不作数）

| 项 | 值 |
|---|---|
| 版本 | 0.5.0 |
| 单元测试 | **372 passed**；smoke **40 门** |
| 新增 | `tools/decision_rule.py`：`sweep`（内置 `revert_low_margin`：pred=refutes 且"数字旗标"成立且 top1 边际 < tau → 取次优）/ `apply` / `audit` |
| 关键护栏 | 表格逐条报 **fired/fixed/broke/net**；`audit()` 在留出集净收益 <3 条时**拒绝晋级**（"too few flips to trust"） |
| 实测（600 对） | dev 选 tau=.30 看似 +0.25pp，实为**1 条**样本（412 条只触发 3 条）；test 188 页 **−0.53pp**（触发 3 条、净 −1）→ 第八个机制关闭 |
## 0.5.1 — 2026-12-23（发布就绪：wheel 装完即可跑通 demo）

| 项 | 值 |
|---|---|
| 版本 | 0.5.1 |
| 单元测试 | **376 passed**；smoke **41 门** |
| 修文档缺陷 | README 原以 `git clone <私有仓>` 开头（私有且未发布，外部无法执行）→ 改为"装 wheel + 一条命令跑 demo"，并明确写"私有、未上 PyPI" |
| 新增 | `python -m yuejian_tools.demo`（离线、无模型、样本随包）：36 条样本、两跑均 .9167、fixed 1 / broke 1、生成 HTML；`yuejian --version` |
| 新增文档 | `docs/RELEASE.md`：发布清单 + 已验平台（Win3.12/Ubuntu3.10）+ **未验 macOS** + 5 条不得宣称的口径 |
| 构建验证 | wheel + sdist 均产出；sdist 含 `tools/`、`pyproject.toml`、`README.md`、`LICENSE` 及打包数据；**干净 venv 安装**后 `--version` 与 demo 正常 |
## 0.5.2 — 2026-12-23（agreement：多人 Fleiss κ + 分歧分诊 + 多数金标 + 抽样量规划）

| 项 | 值 |
|---|---|
| 版本 | 0.5.2 |
| 单元测试 | **385 passed**；smoke **42 门** |
| 新增 | `tools/agreement.py`：`fleiss`（变人数 Fleiss κ + 逐类一致性 + 分歧分诊，并列单列）、`gold`（多数金标，并列/不足进 unresolved 不静默出局）、`plan`（κ 置信区间所需样本量，模拟并标注为模拟）、`model`（模型 vs 专家金标 κ + 逐类 P/R/F1） |
| 实测标定 | κ≈0.70 时：n=30→±0.159、n=50→±0.126、**n=80→±0.099**、n=120→±0.081 ⇒ 试点至少 80 条 |
| 文档 | `docs/ANNOTATION_PROTOCOL.md` §9 记录流程，并明确"规划曲线是模拟，不是真实标注结果" |
## 0.5.3 — 2026-12-23（pilot_pack：真双盲试点包 + 泄漏闸 + 评分链路）

| 项 | 值 |
|---|---|
| 版本 | 0.5.3 |
| 单元测试 | **393 passed**；smoke **43 门** |
| 新增 | `tools/pilot_pack.py`：`make`（40 不确定+40 随机，盲包与封印键分离）、`check`（盲包含 gold/probs/pred 即拦下并退出非 0）、`score`（κ+分歧+多数金标+专家vs封印真值+专家vs模型） |
| 真实产物 | W24：dev 80 条盲包（qa 25/summary 30/table 25；封印键 sup32/ref31/insuff17），`check` clean |
| 边界 | 无真实专家标注 ⇒ G5 仍空白；封印键 gold 是公开集金标，不是专家金标 |
## 0.5.4 — 2026-12-23（difficulty：难度分级 + 信号筛查 + 标签噪声分诊，附实测"别用"结论）

| 项 | 值 |
|---|---|
| 版本 | 0.5.4 |
| 单元测试 | **402 passed**；smoke **44 门** |
| 新增 | `tools/difficulty.py`：`grade`（综合难度分层 + 每层准确率 + 自报 verdict）、`screen --split`（单信号中位切分，须 dev/test 双跑）、`suspects`（噪声候选，禁自动删行） |
| 实测① | 600 对分层 easy .8850 / mid .7550 / hard .7750 → **非单调，分级不成立** |
| 实测② | dev 最强信号（句数 −11.1pp、重合度 −10.7pp）到 test 翻转/衰减；仅"文本越长越难"符号稳定 |
| 实测③ | suspects 报 86/600，人工读 10 条→9 条合法改写、1 条真实矛盾 ⇒ **精确率≈10%，只可抽样不可过滤** |
## 0.5.5 — 2026-12-23（review_pack：已测数字 + 不得宣称清单同页，离线 HTML）

| 项 | 值 |
|---|---|
| 版本 | 0.5.5 |
| 单元测试 | **409 passed**；smoke **45 门** |
| 新增 | `tools/review_pack.py`：服务路由 + 试点状态（含泄漏检查/未标注/80条口径）+ 审计判定 + **未达成清单（数据化，6 项）** + 已证伪机制（9 条）+ 复现命令 |
| 实测产物 | 600 对：模型 .805、自动归档 210 条（35.0%）@.9333、人工 390；试点 80 条盲包泄漏检查通过、未标注；难度分层判否 |
| 规矩 | 演示/投稿不得超出包内两张表；改状态须同时改原因与证据 |
## 0.5.6 — 2026-12-23（跨语言切片进评审包：中文阈值不通用，实测并排）

| 项 | 值 |
|---|---|
| 版本 | 0.5.6 |
| 单元测试 | **411 passed**；smoke **46 门**（第 46 门锁方向 zh auto_acc > yue auto_acc） |
| 新增 | `review_pack --xling NAME=probs.jsonl`；`examples/canto_legal/canto_test360_probs.jsonl`（随包） |
| 实测 | 中文 600：tristate .8050、二分类 .6967@.8756、自动归档 210/35.0%@.9333；粤语 360（译写）：tristate **.6806**、二分类 .8250@.8249、自动归档 **16/4.4%@.6875** |
| 结论 | 同一 conf≥.90 阈值在粤语上失效 ⇒ **阈值须分语言标定**；粤语三态合格仍 **0**（数据为译写非自然） |
## 0.5.7 — 2026-12-23（lang_calib：dev 挑阈值、holdout 认账；粤语无 .90 可置信带）

| 项 | 值 |
|---|---|
| 版本 | 0.5.7 |
| 单元测试 | **419 passed**；smoke **47 门**（第 47 门锁"允许回答无可用带"） |
| 新增 | `tools/lang_calib.py`（温度拟合/扫描/预声明规则/holdout 判定）+ `docs/LANG_CALIB.md` + dev 样本随包 |
| 实测（粤语 g18） | T\*=1.35；dev 最优带 31 条/31%@**.8387**；规则(.90&≥10) **无法满足→chosen=null**；dev 最优带 holdout **89/24.7%@.8539**；ECE dev .0805/holdout .0634 |
| 结论 | 粤语无 ≥.90 置信带（~.85@~25% vs 中文 .9333@35%，差约 7pp）⇒ **粤语不上自动归档规则**；粤语三态合格仍 0 |
## 0.5.8 — 2026-12-23（paired_test：同题配对检验，修正跨语言差距被夸大 8.5pp）

| 项 | 值 |
|---|---|
| 版本 | 0.5.8 |
| 单元测试 | **428 passed**；smoke **48 门** |
| 新增 | `tools/paired_test.py`（按 id 对齐/McNemar 精确检验/配对 bootstrap CI/预测位移表）+ `docs/PAIRED_TEST.md` + 中文侧样本随包 |
| 实测 | 同 360 题同模型：中文声称 **.7194** vs 粤语 **.6806**，配对差 **+3.89pp**（95% CI [0.83,7.22]），McNemar b25/c11 **p=.0288**；位移集中 refutes→insuff 11、refutes→supports 9 |
| 意义 | 两列数字（.8050 vs .6806）把差距夸大了 ~8.5pp；**译写税真实值 ≈4pp，伤害集中在 refutes 判定** |
## 0.5.9 — 2026-12-23（等覆盖比较：弃权不是白捡的分）

| 项 | 值 |
|---|---|
| 版本 | 0.5.9 |
| 单元测试 | **431 passed**；smoke **49 门** |
| 新增 | `paired_test --equal-coverage`（full/coverage/equal_coverage 三合一同报）+ 文档表 |
| 实测 | 粤语 360：基线三态 .6806 vs g34 二分类臂 .8583（+17.8pp）；**等覆盖 297 题 .8249 vs .8687（+4.4pp, p=.035）** |
| 意义 | 17.8pp 里约 13.4pp 只是"不再弃权"；判别力真实提升 4.4pp —— 报提升前必须先过等覆盖 |
## 0.5.10 — 2026-12-23（scenario_sheet 场景可视化：一页出"哪个场景弱/多少可自动归档"）

| 项 | 值 |
|---|---|
| 版本 | 0.5.10 |
| 单元测试 | **437 passed**；smoke **50 门** |
| 新增 | `tools/scenario_sheet.py` + `docs/SCENARIO_SHEET.md`（总体/各场景条形/可靠度曲线+ECE/混淆/人工队列20条，纯内联 SVG，0 外链 0 脚本） |
| 实测 | 600 对：acc .8050、ECE .0259、自动归档 164 条 27.33% @ **.9451**（弃权不计）；场景 table_kv .8200 / qa_short .8050 / summary_para .7900 |
| 口径 | 与 service_pipeline 的 35% 不同：本页排除 insufficient 预测，故覆盖更低、归档准确率更高，**两数不可混用** |
## 0.5.11 — 2026-12-23（`service_pipeline --bundle`：一条命令出完整离线评审包）

| 项 | 值 |
|---|---|
| 版本 | 0.5.11 |
| 单元测试 | **442 passed**；smoke **51 门** |
| 新增 | `tools/bundle.py` + `--bundle/--meta/--pilot/--audit/--xling`（index + review_pack + scenario_sheet + pipeline.json，全离线） |
| 实测 | 600 对：n600/.8050；**35.00% @ .9333（系统口径）** 与 **27.33% @ .9451（排除弃权）并列**；ECE .0259；未达成 6 项；已证伪 9 条 |
| 纪律 | 索引必须同时印两套覆盖率（第 51 门锁死）；包内 0 外链 0 脚本；无概率文件直接报错 |
## 0.5.12 — 2026-12-23（config_matrix：A/B/C 三配置同表 + 禁止跨题集排名）

| 项 | 值 |
|---|---|
| 版本 | 0.5.12 |
| 单元测试 | **447 passed**；smoke **52 门** |
| 新增 | `tools/config_matrix.py` + `examples/service_configs_v9_matrix.json`（可运行）+ `docs/CONFIG_MATRIX.md` |
| 实测 | A 600 对 35.00%@.9333（人工 390）｜B 同题二分类投影 49.67%@.8691（取舍非提升）｜C 粤语 360 49.44%@.9101（独立题集） |
| 纪律 | 仅同 dataset 且同 n 可比较；异题集差值显式标"无意义"；第 52 门 smoke 锁死 |
| 更正 | "C 粤语法律 72.87%@99.47%" 无法用随包 canto_test360_probs 复现（该文件为 g18 三态，二分类 .7917），引用须注明模型与 probs 来源 |
## 0.5.13 — 2026-12-23（power：配对样本量精确计算）

| 项 | 值 |
|---|---|
| 版本 | 0.5.13 |
| 单元测试 | **490 passed**；smoke **53 门** |
| 新增 | `tools/power.py`（精确二项 McNemar：smallest_n / mde / se_pp / n_for_ci）+ `docs/POWER.md` |
| 关键数 | n=600、π_d=.10 → **MDE 4.0pp**；δ=3pp 需 **915** 条；δ=5pp 需 **295**；单一准确率 ±3pp 需 **1,068**，±2pp 需 **2,401** |
| 纪律 | 报"无显著差异"必须给 MDE，否则等于没说；比较用 smallest_n、描述用 n_for_ci，不可互换 |

## 0.5.73（2026-12-26）ensemble_eval（多模型概率集成评测）

| 项 | 值 |
|---|---|
| 版本 | 0.5.73 |
| 单元测试 | **963 passed**（新增 test_ensemble_eval 7 项） |
| 新增 | `tools/ensemble_eval.py`（第 101 个工具）：N 个模型概率 dump 同 id → 各成员 acc/macro-F1/per-class recall + 等权概率平均集成 + 集成−成员均值Δ；`--mode binary` 分组；order/长度不一致即拒（不按位对齐） |
| E2E | R-Drop@4500 三 seed dev2 真实 probs → 集成 acc .8507 / macro .8257，member_mean .8482，Δ+0.25pp（复现 r523） |
## 1.0.0b1 — 2026-12-31（P13 产品收敛：模型诊断 / 数据诊断 / 可靠性评测）

| 项 | 值 |
|---|---|
| 版本 | 1.0.0b1（冻结引擎 0.6.0rc1） |
| 单元测试 | **1391 passed**（skipped=1） |
| 功能台账 | 190 个 agent/tools 模块：core 33 / professional 49 / foundation 45 / experimental 63，audit.ok=true |
| 首页 | 三核心入口；14 个既有页面保留 |
| 真实模型 | RAGTruth 50 条：lettuce-large 0.92 vs mDeBERTa 0.68；配对 n=50 Δ=-24.0pp，McNemar p=.007538 |
| 数据诊断 | 50 行；2 个近似重复组；10 条复核队列导出；源文件字节未改动 |
| 可靠性 | 声明级 acc .92；字符级 char F1 .64265；缺层 NOT_PROVIDED |
| 候选 wheel | `dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl` 1,233,739 B SHA256 `8f56e40c…a930` |
| 验证 | Windows venv + Linux --target 安装并真实跑通数据/模型/可靠性路径 |
| 边界 | 人工试用 BLOCKED_NO_REAL_PARTICIPANT；仅私有仓，不公开推送 |

## 1.0.0b2 — 2026-12-31（P14 工作台深度：导入执行 / 交互复核 / 声明级核验）

| 项 | 值 |
|---|---|
| 版本 | 1.0.0b2（冻结引擎 0.6.0rc1） |
| 单元测试 | **1409 passed**（skipped=1；新增 P14 测试 18 个） |
| 功能台账 | 197 个 agent/tools 模块：core 33 / professional 49 / foundation 52 / experimental 63，audit.ok=true |
| 工作台 | 用户工作区直接导入数据集/预测/模型；数据治理 row_ids + 复核账本；模型诊断 comparability + 逐样本；claim 级三层分离 |
| 真实 Chrome | 9 张截图、acceptance.json，8 步 COMPLETED；真实文件上传与真实后端执行 |
| 数据治理 40k | 40000 行 / 7.989s / 5006.64 rows/s / 424.7MB；有界近重复抽样如实记录 |
| Windows/Linux | wheel 安装后 HTTP/API 8 步全部 COMPLETED |
| 候选 wheel | `dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl` 1,265,680 B SHA256 `b8cc75e7…10b4` |
| 回滚 | P13 b1 wheel 与 SHA256 保留；冻结引擎字节未改 |
| 边界 | 人工试用 BLOCKED_NO_REAL_PARTICIPANT；claim 启发式标 EXPERIMENTAL_HEURISTIC；公开待用户确认 |

## 1.0.0b3 — 2026-12-31（P15 核心专精 / 评估正确性 / 数据治理深度 / UI 整改）

| 项 | 值 |
|---|---|
| 版本 | 1.0.0b3（冻结引擎 0.6.0rc1 字节未改） |
| 单元测试 | **1434 passed**（skipped=1；新增 P15 测试 25 个） |
| 功能台账 | 202 个 agent/tools 模块：core 33 / professional 49 / foundation 57 / experimental 63，audit.ok=true |
| 评估正确性 | 稳定 row key；重复 ID/无效标签显式 `alignment_status`；全量分母 + valid/full 两套指标；不可信配对抑制 |
| claim 语义 | 数值缺失≠反驳；高词面重叠≠支持；限定/量纲/范围冲突分开；每层 `actual_method` 真实记录；规则分不称校准置信 |
| 粤鉴专项 | 可选五阶段插件；每个阶段模型状态/版本/SHA256/实际方法；g25 关系模型必须显式 `label_order` |
| 数据治理 | quick/deep 双扫描；40k quick 5.15s、deep 140.48s 全量；问题总数 1077、分页与 row_index/row_key 定位；源文件 SHA 前后一致 |
| 关系池治理 | 17,558 行 quick：覆盖 15,115 可扫描行（86.08%，2,443 短行显式排除），1,929 近似组 |
| 真实模型 | g25s4500_s17 dev2 n=2800 acc .844286/macroF1 .817211；s29 acc .842143；配对 Δ -0.21pp（s29 vs s17）McNemar p=.64826 |
| 真实 claim | g25s17 devN03v2 n=230 acc .878261，规则基线 .473913；方法 REAL_NLI_MODEL_RAW_SCORE |
| 真实字符 | span_model_bio yue_misattr n=870 char F1 .8088 / P .679 / R 1.0 |
| 真实回答级 | P13 mDeBERTa RAGTruth50 n=50 acc .68，保留原结果 |
| 真实 Chrome | 9 张截图 + acceptance.json，8 步 COMPLETED；dark 对比度 8.81–16.08:1，light 5.93–16.5:1；白底像素 dark ≤1.1% |
| Windows/Linux | wheel 安装后 HTTP/API 11 步全部 COMPLETED |
| 候选 wheel | `dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl` 1,291,301 B SHA256 `fb3a610d6445f83656fcec56aacefaea5364e49ec6edf18d467e0f547cf77dcc` |
| 回滚 | P11/P13 b1/P14 b2 wheel 与 SHA256 保留；P14 历史文档与结果不改 |
| 边界 | 人工试用 BLOCKED_NO_REAL_PARTICIPANT；无真实粤语人工金标；仅两 seed 检查点对比，不称模型能力优越；公开待用户确认 |
