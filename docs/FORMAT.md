# 输入与指标 · v0.1.0

每个文件为 UTF-8 JSONL，一行一个对象。禁止空行、重复键和重复 ID。使用文件中的原始字符串，工具不做繁简转换或 Unicode 归一化。

## 样本 · Labeled data

`id`、`lang`、`question`、`answer` 是非空字符串。`evidence` 是记录列表，每条包含唯一的非空字符串 `id` 和非空 `text`。参考标注 `reference` 必填。推理时移除参考标注，避免将类别信息送给模型。

| reference.relation | 含义 | evidence_ids | spans |
|---|---|---|---|
| supports | 材料支持回答 | 至少一个有效引用 | [] |
| refutes | 材料反驳回答 | 至少一个有效引用 | 冲突片段列表 |
| insufficient | 材料不足 | [] | [] |

引用 ID 不得重复。若提供 `split`，所有行必须提供非空字符串 `split` 和 `group_id`，同组不得跨分区。此检查只识别显式分组，无法检测语义近似。

## 预测 · Predictions

```jsonl
{"id":"g01-zh-2","status":"completed","relation":"refutes","spans":[{"start":2,"end":4,"text":"三点"}]}
{"id":"g01-zh-1","status":"failed"}
{"id":"g01-zh-3","status":"abstained"}
```

完成项必须有三态标签和 spans 列表。没有高亮时填 []，不接受未知坐标。失败和弃判时省略 relation、spans 或设为 null。缺失的 ID 自动记为 missing，未知 ID 报错。额外字段不参与计算。

区间使用 Unicode 码点，起点包含、终点不含。必须满足 `answer[start:end] == text`。例如“📚三点”的“三点”是 [1,3)。不要使用 UTF-8 字节或 UTF-16 代码单元。

## 分母 · Metrics

- Coverage = completed / all rows. Accuracy = correct / completed. Missing, failed and abstained rows stay in the coverage denominator.
- 每类 F1 = 2 × 正确数 / (该类参考数 + 该类预测数)，按完成项计算。Macro-F1 为三类均值，完成项缺任一参考类时返回 null。
- Character F1 = 2 × overlapping positions / (predicted positions + gold positions). Count each (ID, code point index) once across completed rows. Empty lists mean zero highlighted positions. Undefined ratios return null.
- 支持样本误高亮率按完成的支持项计算，未完成支持项另报。分语言使用相同规则。
- Compare aligns predictions by ID on a single fixed dataset. Relation outcomes are fixed, regression, kept_correct, still_wrong or incomplete. Changes in highlight positions are tracked independently. Reports omit original text but retain IDs, language tags and labels.

参见 [Quick start](../README.md)。
