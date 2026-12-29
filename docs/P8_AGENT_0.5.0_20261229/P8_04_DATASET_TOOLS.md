# P8-04 数据与工具兼容性

## 数据集能力描述

`agent/dataset_profile.py` 读取 JSONL/JSON/CSV 的真实样例，输出：

- 字段列表与字段映射（`id` / `claim` / `evidence` / `gold` / `answer` / `gold_spans`）
- 任务类型建议（`relation_eval` / `span_eval` / `data_quality`）
- 标签空间、参考字段、证据字段、字符跨度字段
- 映射置信度（high / medium / low / unknown）
- `relation_eval.ok`、`span_eval.ok`、`data_quality.ok` 与原因

`ragtruth50` 是 RAGTruth 文本/上下文/二分类样本，不是三态 claim-evidence-gold 数据；`profile_dataset` 明确标记 `relation_eval.ok=false` 并建议 `data_quality`/`span_eval`，**不会把 gold 静默改造成 supports/refutes/insufficient**。真实 profile 见 `P8_04_RAGTRUTH_PROFILE.json`（50 行，schema、字段映射、task_support 均来自实际文件）。真实执行前闸门见 `P8_04_COMPATIBILITY_ACTUAL.json`：`relation_eval:ragtruth50` 被拒绝并提示 `span_eval, data_quality`；`span_eval:ragtruth50` 与 `relation_eval:smoke12` 通过。

## 执行前闸门

`agent/compatibility.py::check_task_compatibility` 在 `preflight` 读取数据集能力，不兼容时抛 `CompatibilityError` 并给出可选任务建议；执行器不会把不兼容任务送入模型。

## 工具

- 现有 `tools/*.py` 共 120 个：只作为受控研究/开发工具登记（`agent/tool_inventory.json`），不自动暴露给 LLM，不重新盘点。
- 默认只允许 9 个已审计 Agent 工具：relation_eval、span_infer、span_eval、diagnose、report、compare_models、inspect_model、inspect_dataset、data_quality。
- 低风险工具开放原则：先有真实参数契约、路径/权限校验和独立验收，再逐个加入；本轮没有为了数量而放开训练、删除、网络或任意 shell 工具。

## 真实输出

`python -m agent.cli dataset-profile <alias>` 可输出真实 profile；测试见 `test_agent_dataset_profile.py`。
