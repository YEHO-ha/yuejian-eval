# P7-04 任务图、状态机与有界恢复

## 已实现

- `agent/task_graph.py`
  - 节点校验：唯一 id、未知依赖、循环检测（Kahn）。
  - 状态：`pending/ready/running/completed/failed/retrying/paused/cancelled/skipped`。
  - `ready_nodes()` 只返回依赖已完成的节点。
- `agent/graph_runner.py`
  - 每步持久化 `graph_state.json`；支持断点恢复。
  - `request_control(state_path, "pause"|"cancel")`；执行器在每个循环检查外部控制文件。
  - `max_steps` 与每节点 `max_attempts` 双重上限，避免无限循环。
  - 失败分类 + 重试判定：只有 `timeout/resource_exhausted/transient` 可重试；权限/契约/安全/缺参失败不重试。
- `agent/failure.py`
  - 失败类别：`missing_parameter`, `invalid_path`, `permission_denied`, `model_missing`, `dataset_invalid`, `process_failed`, `timeout`, `resource_exhausted`, `contract_invalid`, `transient`, `security_violation`, `unknown`。
  - `retry_decision(failure, attempts, max_attempts)` 返回是否重试及下一次 attempt。

## 重规划边界

- 允许根据真实失败调整步骤（例如补充缺失参数后重新规划）。
- 不允许：扩大权限、修改原始数据/金标、改变评测口径、无界重试或自行放宽预算。
- 当前 `run_pipeline` 保留原有 2 次有界评测重试，并在失败步骤记录 `failure` 分类；新的 `graph_runner` 用于依赖图场景，二者都不执行任意 Shell。

## 验证

`test_agent_p7.py` 覆盖：拓扑排序/循环拒绝、瞬时失败重试后完成、权限失败一次即终止、暂停后断点恢复。
