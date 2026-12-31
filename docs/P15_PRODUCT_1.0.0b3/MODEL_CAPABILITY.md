# P15 真实模型能力与边界

## 已实际运行的真实模型

| 模型/检查点 | 数据 | 指标 | 实际方法 |
|---|---|---|---|
| `g25s4500_s17` | locked `nat_tristate_dev2` 2,800 | accuracy .844286，macro F1 .817211，coverage 1.0 | `REAL_NLI_MODEL_RAW_SCORE`（本地 transformers 推理，未训练） |
| `g25s4500_s29` | 同上 | accuracy .842143，macro F1 .815505，coverage 1.0 | 同上 |
| `g25s4500_s17` | locked `devN03v2` 230 | accuracy .878261，macro F1 .860283 | 同上 |
| `span_model_bio` | `yue_misattr_eval` 870 | char F1 .8088，P .6790，R 1.0，unknown 0 / failed 0 | `REAL_SPAN_MODEL`（本地 token-classification） |
| P13 `mDeBERTa-v3-base-mnli-xnli` | RAGTruth50 | accuracy .68 | `REAL_NLI_MODEL`，P13 原运行记录 |

## 重要说明

- `g25s4500_s17` 与 `g25s4500_s29` 是**同一训练配方的两个 seed 检查点**；配对差异只应读作检查点/seed 对比，不能写成模型能力优越或泛化结论。
- 真实模型输出的 raw score / softmax 概率**不是校准置信**；P15 只称 `RAW_MODEL_SCORE_UNCALIBRATED`。
- g25 配置中的 `id2label` 名义为 entailment/neutral/contradiction，但训练位置顺序是 `[supports, refutes, insufficient]`；P15 通过显式 `label_order` 和 `pos` 顺序运行，避免标签错位。
- 自然粤语三态**没有合格的人工金标**；现有粤语行是项目数据/弱标签，不能声称粤语三态已达标。
- 回答级分类准确率（RAGTruth）不等于 claim 级核验；P15 分开报告。
- 规则启发式只作复核信号，不能称校准模型。
