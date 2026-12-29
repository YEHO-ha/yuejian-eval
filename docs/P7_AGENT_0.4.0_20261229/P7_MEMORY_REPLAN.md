# P7+ 实验记忆与有界重规划

本次补齐目标中“实验记忆、自动重新规划、结果可视化、科研改进建议”的闭环。

## 实验记忆

`agent/experiment_memory.py`：

- 从真实 `pipeline_state.json`、`run.json`、`diagnosis.json` 生成只读索引；
- 追加写入 `<runs_root>/_memory/experiments.jsonl`，同一 `pipeline_id + status + finished_at` 幂等；
- 不合成指标；`summarize_records()` 只对真实存在的数值求均值并记录 `n_with_metric`；
- 记录 run_id/task/model/dataset/status/metrics/diagnosis/failed_steps/next/artifacts/engine_sha；
- `to_markdown()` 与独立 HTML `write_dashboard()` 用于结果可视化。

CLI：

```bash
python -m agent.cli memory list --model g25 --limit 20
python -m agent.cli memory summary --group-by model_id
python -m agent.cli memory advice --model g25
python -m agent.cli memory dashboard --out memory.html
```

## 科研改进建议

`agent/research_advice.py`：只从真实记录中给出下一步建议，不是因果结论。

- 失败记录先 `inspect_failure`，不建议训练；
- macro_f1 <0.8 先 `error_slice_review`，不把低分直接当数据有害；
- supports 错误高先 `supports_error_slice`；
- 干净样本误报高先查阈值/边界；
- 没有真实指标先重跑验收，不据此写结论；
- 单条记录只建议复现，不输出普适规律。

## 有界重规划

`agent/replanner.py: replan_after_failure()`：

| failure class | 决策 | 允许动作 |
|---|---|---|
| security_violation / permission_denied / contract_invalid | stop | 不重规划、不扩权 |
| missing_parameter / invalid_path / dataset_invalid / model_missing | repair_inputs | inspect_model / inspect_dataset / ask_user |
| timeout / resource_exhausted / transient | retry_same_plan_once | 同计划有界重试一次 |
| process_failed | inspect_and_retry_once | 先读 artifacts，再同计划有界重试 |
| unknown | stop_and_inspect | 保留现场 |

`run_pipeline` 在失败/预算耗尽时写入 `state["next"]`；重规划只给建议，执行仍需确认，不扩权限、不改原始数据/金标/评测口径、不无限循环。

## 真实端到端记录

本地用 `examples/rule_select_demo.jsonl` 跑 `data_quality`：pipeline `completed`，写入 1 条真实 memory 记录（metrics `n_rows=3`，diagnosis 为空），`memory list`、`memory advice`、`memory dashboard` 均读取成功；没有合成指标。

## 与运行闭环的接线

`run_pipeline` 外层包装在每次真实运行结束后调用 `record_experiment()`；记忆写失败只记 `memory_error`，不会把已完成评测伪装成失败，也不会把失败伪装成成功。
