# P7-05 研究诊断：类别错误、正常误报/异常漏报、字符边界

实现在 `agent/research_diagnose.py`，只读，不修改报告/金标/预测。

## 1. `error_by_category(rows, category_key=None, ...)`

- 按类别聚合 `n/n_scored/n_errors/error_rate`；
- 显式记录 `top_confusions`、`example_ids` 和 `n_unscored_or_failed`；
- 不把“未评分/失败”混入正常样本分母。

## 2. `false_alarm_miss_audit(...)`

分开报告两类不同性质的问题：

- 正常行误报（clean false alarm）：`n_normal`、`n_false_alarm`、`false_alarm_rate`；
- 异常行漏报（abnormal miss）：`n_abnormal`、`n_miss`、`miss_rate`；
- 同时报告 `n_unscored_or_failed`，避免把失败行当正常。

支持分类行（`gold/prediction`）和 Span 行（`gold_spans/spans`）；Span 模式下正常=无金标 span。

## 3. `span_boundary_audit(...)`

字符偏移分类：

- `exact`：边界完全一致；
- `left_boundary_only`：仅起点不同、终点一致；
- `right_boundary_only`：仅终点不同、起点一致；
- `both_boundary_only`：首尾均不同但仍有重叠；
- `disjoint`：完全不重叠；
- 额外记录 `extra_pred`/`missing_gold` 及平均绝对起止偏差。

## 边界

- 诊断只给可计算的计数/比例/示例，不把诊断标签当因果结论。
- 若缺少连续分数，FPR 曲线明确 `BLOCKED`，不猜。
- 字符边界偏移用于定位 Span 后处理问题，不直接修改冻结 `span_backend.py`。

## CLI

```bash
python -m agent.cli research-diagnose --mode category --rows rows.jsonl --category-key category --out category.json
python -m agent.cli research-diagnose --mode false-alarm-miss --rows rows.jsonl --out fam.json
python -m agent.cli research-diagnose --mode span-boundary --rows span_rows.jsonl --out boundary.json
```
