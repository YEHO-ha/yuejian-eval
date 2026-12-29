# P3 可追溯科研诊断工具与实验建议（2026-12-29）

## 1. 结论来源

本文件是 `docs/P3_REAL_DIAGNOSIS_20261229.md` 的工具化补充；**不重新训练、不在 test 上调参、不用 LLM 推测原因**。
原始研究 JSON：`P3_REAL_DIAGNOSIS_20261229.json`（研究存储）；脱敏摘要：`docs/P3_EVIDENCE_20261229.json`
（source SHA256 已记录，绝对路径已剔除）。所有结论均可回溯到 `report.json`、`span_metrics.json`、
`span_predictions.jsonl` 或模型/运行配置。

## 2. 新增工具

`agent/research_diagnose.py` 与 CLI `research-diagnose`：

| 模式 | 用途 | 证据字段 |
|---|---|---|
| `paired` | 同一批 ID 的两个模型修好/弄坏、净值、精确 McNemar | `id/gold/prediction` |
| `protocol` | 比较 max_length、校准 max_length、positive_label、模板、权重 SHA | 模型配置 |
| `false-alarm` | clean 行误报、预测 span 与数据集 answer 字段逐字相同、单词 span | `gold_spans/spans/answer` |
| `fpr` | 同一误报预算下的阈值/F1 曲线；缺连续分数时返回 BLOCKED | `gold/score` |

命令示例：

```bash
python -m agent.cli research-diagnose --mode paired \
  --models g25=pred_g25.jsonl --models g330=pred_g330.jsonl --out paired.json
python -m agent.cli research-diagnose --mode protocol --config protocols.json --out protocol.json
python -m agent.cli research-diagnose --mode false-alarm --rows span_rows.jsonl --out false_alarm.json
python -m agent.cli research-diagnose --mode fpr --rows scored_rows.jsonl --out fpr.json
```

测试：`python -m unittest test_agent_research_diagnose` → 4 tests OK（合成 fixture 仅测代码，不产成绩）。

## 3. 五个问题的真实证据

### 3.1 内部验证与官方 test 不一致

从 P3 原始 JSON 重算（官方 test n=1266，仅 supports/refutes 有 gold；dev2 n=2800 三态）：

| 集合 | g25 accuracy | g25 macro-F1* | g330 accuracy | g330 macro-F1* | g330−g25 |
|---|---:|---:|---:|---:|---:|
| dev2 | .8439 | .8167 | .8646 | .8424 | **+2.57 pp** |
| test | .8618 | .8750 | .8689 | .8782 | **+0.33 pp** |

*有样本类别宏平均。dev2：175 修好 / 117 弄坏，净 +58，精确 McNemar p=.00082；test：78 修好 / 69 弄坏，净 +9，p=.51（不显著）。
**证据支持的结论**：g330 的提升集中在 dev2，不能把 dev2 的 +2.57 pp 写成官方 test 提升；g330 只保留研究候选，不替换正式默认。

### 3.2 H0/L24 原生协议与软件适配一致性

| 项目 | H0 | L24 |
|---|---:|---:|
| test max_length | **4096** | 2048 |
| 30 行校准 max_length | **2048** | 2048 |
| positive_label | 1 | 1 |
| weights SHA256 | `12dd9841…` | `4d0cb21b…` |

可追溯工具标记：`protocol` 模式输出 `mismatch`，`field=max_length`。H0 的 test 与校准长度不一致，
校准阈值不能直接套到 test；两个模型目录都缺少训练侧 manifest，只能证明“当前导出文件可复现”，
不能证明与训练 checkpoint 逐位一致，该项应标为待补导出凭证。

### 3.3 L24 正常样本误报

官方 test clean 行 2621 行（RAGTruth 694 / SQuAD2 1927）：

| 模型 | clean 误报 | 误报率 | RAGTruth 误报 | SQuAD2 误报 |
|---|---:|---:|---:|---:|
| H0 | 252 | .0961 | 66 | 186 |
| L24 | 584 | .2228 | 63 | **521** |

L24 的 521 个 SQuAD2 误报中，**455/521（87.3%）预测 span 文本与数据集 `answer` 字段逐字相同**；
H0 只有 72/252（28.6%）。L24 的 449/521 为单词 span。SQuAD2 的 `answer` 是标题/主题
（如 `Computational complexity theory`、`instances`、`2000`），不是可定位答案。因此 L24 的
SQuAD2 误报主要是**评测数据/模板构造问题**，不能全部归因于模型幻觉能力；不能直接用未清洗
SQuAD2 的 .5461 vs H0 .2572 作跨域能力比较。

### 3.4 相同样本修好/退化

- g25→g330：dev2 175 修好 / 117 弄坏（净 +58，p=.00082）；test 78 修好 / 69 弄坏（净 +9，p=.51）。
- H0→L24 整行 span 完全相等严格口径：L24 修好 168 行、弄坏 497 行；但字符 F1 从 .2572 升到 .5461，
  说明“整行完全相等”掩盖大量部分命中/边界变化，只能作诊断附录，不能替代字符级 F1。

### 3.5 同一误报预算下的模型能力

- 连续分数可用时，`fpr` 工具可按目标 clean FPR 选阈值并输出 precision/recall/F1。
- 当前现有 span 产物**没有可用的独立 clean 校准集**：`agent_span_val30.jsonl` 只有 30 行 RAGTruth gold、clean 行 0；
  因此 `fpr` 结果必须标为 `blocked_no_independent_clean_span_calibration`，**不能宣称等误报预算比较已完成**。
- 在 test 上调阈值是禁止的；现有 in-sample 曲线（例如 H0 阈值 .75：FPR .0011/F1 .0368；L24 .0847/.2745）
  只作诊断，不作为模型选择依据。

## 4. 实验建议（均需人工授权）

1. **先修数据/模板**：SQuAD2 的 `answer` 字段不能当可定位答案；修正后再比较 H0/L24。
2. **补独立 span 校准集**：与 test 同模板、同 max_length，且包含 clean 行；用它估计 clean FPR 后再做等误报预算比较。
3. **统一 H0 长度协议**：test 和校准都固定同一 max_length，并保存训练侧 manifest/权重 SHA。
4. **g330 保持研究候选**：如需替换默认，先在官方 test 上按预注册指标确认显著收益；不得用 dev2 提升代替 test 结论。
5. **所有新结论入库前**：3 seed 均值±sd、全 seed 重跑、脚本冻结；单次运行只作中间过程。

## 5. 边界

未训练、未调参、未在 test 上选阈值、未改写金标、未伪造真人试用。P3 的证据和工具不改变
六数 40000/40000/14154/5600/3750/EN1·粤0；粤语三态正式合格仍为 0。
