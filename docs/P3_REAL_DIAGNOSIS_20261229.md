# P3 真实诊断报告（20261229）

**范围**：只读取已有 g25 / g330 / H0 / L24 产物与官方 test/dev2 数据；未训练、未调参、未改写冻结引擎、未在 test 上选择模型。所有数字从 `report.json` / `span_metrics.json` / `span_predictions.jsonl` 重算，原始证据保存在 P3 产物目录的 `P3_REAL_DIAGNOSIS_20261229.json`（研究产物，不随公开包分发）。

## 1. g330 的内部提升为什么没有转化为官方 test 提升

同一批官方 test（1266 行，只有 supports / refutes 两类 gold）与 dev2（2800 行三态）上重算：

| 集合 | 模型 | accuracy | macro-F1（有样本类别） | supports F1 | refutes F1 |
|---|---|---:|---:|---:|---:|
| dev2 | g25 | .8439 | .8167 | .7585 | .7806 |
| dev2 | g330 | .8646 | .8424 | .7935 | .8124 |
| test | g25 | .8618 | .87495 | .9098 | .8401 |
| test | g330 | .8689 | .87824 | .9168 | .8397 |

- dev2：g330 比 g25 高 **+2.57 pp** macro-F1（逐样本 175 修好 / 117 弄坏，净 +58；精确 McNemar p=.00082）。
- 官方 test：只高 **+0.33 pp**（78 修好 / 69 弄坏，净 +9；p=.51，不显著）；supports +0.70 pp，refutes −0.04 pp。
- dev2 与 test 的绝对水平也不同：g25 dev2 比 test 低 5.82 pp，g330 低 3.58 pp；不能把 dev2 的 +2.57 pp 当作官方 test 收益。
- 结论：**g330 的明显提升主要在 dev2，官方 test 上不支持“显著优于 g25”**；g330 的 supports 召回提高但 refutes 略退，净收益只有 9 行。不能据 dev2 结果把 g330 作为正式默认模型，也不能把 dev2 提升写成官方提升。

## 2. H0 / L24 的模板、长度、阈值和权重导出一致性

### 2.1 任务配置

| 项目 | H0 | L24 |
|---|---|---|
| 模型目录 | `l01_tok_reload_h0mmbert` | `l24_hf` |
| model_type / 架构 | ModernBERT base，768 hidden / 22 layers | ModernBERT large，1024 / 28 layers |
| model max_position_embeddings | 8192 | 8192 |
| test 任务 max_length | **4096** | **2048** |
| 30 行校准任务 max_length | **2048** | **2048** |
| positive_label | 1 | 1 |
| 模板 | `examples/span_w02/prompt_qa_prompt_cn.txt`（同一个） | 同一个 |
| 推理阈值 | `min_prob=0.0`（默认，等于不过滤） | `min_prob=0.0` |

发现：
- H0 的 **test 用 4096，而 30 行校准用 2048**；L24 两处都是 2048。长度口径不一致，H0 的校准与 test 不是同一配置，不能直接拿校准阈值套 test。
- 两个模型的结构容量、hidden size、训练版本不同（H0 base vs L24 large），不是同构比较；H0 的权重 SHA256 `12dd9841…`，L24 `4d0cb21b…`，均已记录。两个目录都只有单文件 `model.safetensors`，**没有训练侧 manifest/导出清单**，因此只能证明“当前导出的文件可复现”，不能证明“与训练 checkpoint 逐位一致”；这一项应标为待补导出凭证，而不是已通过。
- 两者共用 `prompt_qa_prompt_cn.txt`，但 SQuAD2 行没有真正可定位的 answer 文本；数据构造把 `answer` 字段当成待定位文本使用，见 2.3。

### 2.2 指标与误报

官方 test 2971 行（RAGTruth 1044 / SQuAD2 1927）：

| 模型 | 全量 char F1 | RAGTruth F1 | clean false-alarm rate | clean 误报行 |
|---|---:|---:|---:|---:|
| H0 | .2572 | .2666 | .0961 | 252 / 2621 |
| L24 | .5461 | .5789 | .2228 | 584 / 2621 |

- L24 字符 F1 更高，但 clean FPR 从 H0 的 9.61% 升到 22.28%；提升主要来自 RAGTruth 字符召回（.1702→.5118），SQuAD2 全部是 clean gold、没有正例可得分，只能贡献误报。
- H0 在 SQuAD2 误报 186/1927（9.65%），L24 误报 521/1927（27.04%）；RAGTruth clean 误报 H0 66/694（9.51%）、L24 63/694（9.08%）。**L24 的额外 335 个 SQuAD2 误报，是整体 FPR 恶化的主因**。

### 2.3 L24 SQuAD2 521 个误报的机制

对 521 个 SQuAD2 clean 误报逐条核对：

- **455 / 521（87.3%）预测 span 文本与数据集 `answer` 字段逐字相同**；H0 只有 72/252（28.6%）相同。
- SQuAD2 的 `answer` 字段不是答案 span，而是段落标题/主题（例如 `Computational complexity theory`、`instances`、`2000`），且该字符串常在 context 原样出现；模型被要求“定位 answer”，于是把标题 token 标出来。
- 预测 span 以单词为主：L24 中 449/521 是 1 个词；这符合“标题词/年份/yes-no”被直接高亮，而不是对答案边界做语义判断。
- 结论：**L24 SQuAD2 的 521 误报主要是评测数据/模板构造问题（把 SQuAD2 标题当 answer），不能全部归因于模型幻觉能力**。这也说明 L24 的 .5461 与 H0 .2572 不能在未清洗 SQuAD2 模板的情况下作为“跨域能力”直接比较。

### 2.4 独立校准与同一误报预算

- 现有可独立使用的 span 校准集是 `agent_span_val30.jsonl`：30 行 RAGTruth gold，**clean 行 0**。因此它只能校准字符 F1 阈值，不能校准 clean false-alarm rate；不能诚实地声称“同一误报预算下”的 span 比较已成立。
- 30 行校准上：H0 最好 char F1 .2455（阈值 0），L24 .7703（阈值 0）；把该阈值套官方 test，得到 H0 .2572 / FPR .0961，L24 .5461 / FPR .2228，与原始 `min_prob=0` 一致，说明当前产物没有可用阈值区分。
- 作为**非独立、仅诊断**的 in-sample 曲线：阈值 .75 时 H0 FPR .0011、F1 .0368；L24 FPR .0847、F1 .2745。两者阈值行为差异大，不能据此选模型，也不能在 test 上调阈值。
- 建议：先补一个独立、含 clean 行且与 test 同模板/同长度的 span 校准集，再谈等误报预算比较；这是后续数据任务，不是本轮可宣称的结论。

## 3. 同 ID 修好/弄坏

- g25→g330：dev2 175 修好 / 117 弄坏（净 +58，p=.00082）；官方 test 78 修好 / 69 弄坏（净 +9，p=.51）。
- H0→L24 的“整行 span 完全相等”严格口径：L24 修好 168 行、弄坏 497 行；但字符 F1 从 .2572 升到 .5461，说明“整行完全相等”掩盖了大量部分命中和边界变化，不能拿它替代字符级 F1。该口径只作诊断附录，不作为模型选择指标。

## 4. 本轮判定与边界

- 已完成：基于真实产物的 g330/g25 官方 test 与 dev2 对照、H0/L24 配置和误报拆解、L24 SQuAD2 521 误报机制、30 行独立校准的限制说明。
- 未做/不能宣称：未训练、未调参、未在 test 上选阈值；H0/L24 没有训练侧权重 manifest，不能证明权重导出与训练一致；没有独立 clean span 校准集，不能宣称等误报预算比较已完成。
- 采用建议：g330 继续作为研究候选，不替换正式默认；H0/L24 先修 SQuAD2 `answer` 字段/模板并补齐独立校准集，再比较。

## 5. 可复现证据

- 研究产物 `P3_REAL_DIAGNOSIS_20261229.json`：所有重算指标、逐类计数、修好/弄坏、阈值曲线、误报拆分、模型 SHA 与配置。
- 原始 run 目录（研究存储）：`g25_testfull`、`g330_testfull`、`g25_dev2full2`、`g330_dev2full2`、`h0_testfull_gold`、`l24_testfull_gold`、`h0_span30`、`l24_span30`。
- 统计：g25/g330 的逐样本 McNemar 使用精确二项检验；所有数字不包含任何补造。

> 内部绝对路径只出现在研究产物 JSON 中，未写进公开分支；公开文档用 $YJ_MODEL_ROOT / $YJ_DATA_ROOT 占位。
