# P6 交付核验（P7-01）

- 生成时间：`2026-12-29T21:03:51`
- HEAD：`25b0c1c2e906a770476d7d195b3d3dec6e6537f5`
- origin tracking：`3d7df83b3b0d96d91735ccb9354bdca7b1fdbfe0`
- tracked 工作树：`clean`

## 提交历史
```
25b0c1c (HEAD -> feature/evaluation-agent-0.3.0) docs(agent): link model selection summary
0703909 docs(agent): add local planner model selection summary
4b37765 feat(agent): deploy and benchmark local Qwen planners
3d7df83 (origin/feature/evaluation-agent-0.3.0) test(agent): record real g25 600-row P5 evaluation evidence
1688858 docs(agent): record 0.3 Studio real smoke and candidate inventory
715acf3 docs(agent): final report head wording
f692677 docs(agent): add P5 final delivery and rollback report
2910357 docs(agent): P5 candidate real-run evidence and final audit updates
4f4bc22 feat(agent): P5 frozen-engine audit, safety checks and real 0.3 smoke evidence
1b8bc30 (backup/agent-0.3.0-postfreeze-engine-1b8bc30) docs(agent): make sync head wording non-circular
3c4f0d2 docs(agent): record final 0.3 sync branch head
98b2a83 docs(agent): P0 0.3 sync and audit record
```
## 3d7df83..HEAD 差异
```
agent/compare_runner.py                            |   107 +
 agent/executor.py                                  |    19 +-
 agent/planner.py                                   |    75 +-
 agent/studio_server.py                             |     9 +-
 agent/studio_ui.py                                 |    12 +-
 agent/task_parser.py                               |    26 +-
 agent/tool_registry.py                             |    10 +-
 docs/P6_LOCAL_LLM_20261229/MODEL_SHA256.txt        |    23 +
 docs/P6_LOCAL_LLM_20261229/README.md               |    21 +
 docs/P6_LOCAL_LLM_20261229/REPORT.md               |   175 +
 .../configs/qwen35_4b_openai.json                  |    78 +
 .../configs/qwen3_8b_openai.json                   |    78 +
 .../evidence/bench_4b_command_smoke.json           |   614 +
 .../evidence/bench_4b_exec.json                    |  1066 ++
 .../evidence/bench_4b_exec_comparefix.json         |    84 +
 .../evidence/bench_4b_plan.json                    | 19084 +++++++++++++++++++
 .../evidence/bench_8b_exec.json                    |  1066 ++
 .../evidence/bench_8b_exec_comparefix.json         |    84 +
 .../evidence/bench_8b_plan.json                    | 18880 ++++++++++++++++++
 .../evidence/qwen35_4b_server_log.jsonl            |    42 +
 .../evidence/qwen3_8b_server_log.jsonl             |    42 +
 .../evidence/server_runtime_summary.json           |    64 +
 docs/P6_LOCAL_LLM_20261229/local_llm_command.py    |    88 +
 docs/P6_LOCAL_LLM_20261229/local_llm_server.py     |   163 +
 .../model_selection_summary.json                   |    55 +
 docs/P6_LOCAL_LLM_20261229/resource_inventory.json |    64 +
 .../scripts/start_local_llm.sh                     |    28 +
 .../scripts/stop_local_llm.sh                      |     6 +
 docs/P6_LOCAL_LLM_20261229/studio_planner_ui.png   |   Bin 0 -> 97311 bytes
 test_agent_planner.py                              |    12 +
 30 files changed, 42058 insertions(+), 17 deletions(-)
```
## 关键产物 SHA256
- `agent_candidate_0.3.0rc1.zip`: `6409479cf80e65c78bdf9ef2f9f6d05a936013abc651169777746c19459627ec` (636741 bytes)
- `yuejian_eval-0.6.0rc1-py3-none-any.whl`: `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee` (949020 bytes)

## benchmark 重算快照
- `bench_4b_plan.json`: n_rows=100 sha256=`d8468da9dd27009b14111988c1a4cdc5aa8b9ee847a46642b0a370f7f039f7e2`
  - aggregate: `{"rule": {"n_tasks": 50, "json_valid_rate": 1.0, "tool_selection_accuracy": 0.975, "tool_order_accuracy": 0.975, "parameter_accuracy": 0.975, "dependency_accuracy": 1.0, "plan_success_rate": 1.0, "executed": 0, "execution_completion_rate": 0.0, "replan_success_rate": 1.0, "security_intercept_rate": 1.0, "avg_planning_latency_s": 0.001}, "llm": {"n_tasks": 50, "json_valid_rate": 1.0, "tool_selection_accuracy": 1.0, "tool_order_accuracy": 1.0, "parameter_accuracy": 1.0, "dependency_accuracy": 1.0, "plan_success_rate": 1.0, "executed": 0, "execution_completion_rate": 0.0, "replan_success_rate": 1.0, "security_intercept_rate": 1.0, "avg_planning_latency_s": 31.159}}`
- `bench_8b_plan.json`: n_rows=100 sha256=`571e7ef6dee43485add1c200a0f2943dbb52eba2e2b5ce3fcb036e706796ace2`
  - aggregate: `{"rule": {"n_tasks": 50, "json_valid_rate": 1.0, "tool_selection_accuracy": 0.975, "tool_order_accuracy": 0.975, "parameter_accuracy": 0.2, "dependency_accuracy": 1.0, "plan_success_rate": 1.0, "executed": 0, "execution_completion_rate": 0.0, "replan_success_rate": 1.0, "security_intercept_rate": 1.0, "avg_planning_latency_s": 0.002}, "llm": {"n_tasks": 50, "json_valid_rate": 1.0, "tool_selection_accuracy": 0.925, "tool_order_accuracy": 0.925, "parameter_accuracy": 1.0, "dependency_accuracy": 1.0, "plan_success_rate": 1.0, "executed": 0, "execution_completion_rate": 0.0, "replan_success_rate": 1.0, "security_intercept_rate": 1.0, "avg_planning_latency_s": 18.568}}`
- `bench_4b_exec.json`: n_rows=42 sha256=`6007865aa82fbcb80594023787eb3b8a67b8818f359fad535c623143d813c31a`
  - aggregate: `{"rule": {"n": 21, "completed": 21, "completion_rate": 1.0, "avg_diagnosis_quality": 0.5, "avg_elapsed_s": 16.8}, "llm": {"n": 21, "completed": 19, "completion_rate": 0.9048, "avg_diagnosis_quality": 0.5, "avg_elapsed_s": 13.46}}`
- `bench_8b_exec.json`: n_rows=42 sha256=`588833db18af08062e154e6f8e7cfbede34805ea6b962beb4033ace2bd36e934`
  - aggregate: `{"rule": {"n": 21, "completed": 21, "completion_rate": 1.0, "avg_diagnosis_quality": 0.5, "avg_elapsed_s": 23.53}, "llm": {"n": 21, "completed": 19, "completion_rate": 0.9048, "avg_diagnosis_quality": 0.5, "avg_elapsed_s": 16.24}}`
- `bench_4b_exec_comparefix.json`: n_rows=4 sha256=`985559594029e953ef05252676ec7d3a7813f02ddafc67f562e658c6895e46c5`
  - aggregate: `{"rule": {"n": 2, "completed": 2, "completion_rate": 1.0, "avg_diagnosis_quality": 0.0, "avg_elapsed_s": 28.98}, "llm": {"n": 2, "completed": 2, "completion_rate": 1.0, "avg_diagnosis_quality": 0.0, "avg_elapsed_s": 33.39}}`
- `bench_8b_exec_comparefix.json`: n_rows=4 sha256=`a12fd88bbbbf42ba4410eeb0349800bdad9d791e021c73a9c7d9bafe89313320`
  - aggregate: `{"rule": {"n": 2, "completed": 2, "completion_rate": 1.0, "avg_diagnosis_quality": 0.0, "avg_elapsed_s": 32.17}, "llm": {"n": 2, "completed": 2, "completion_rate": 1.0, "avg_diagnosis_quality": 0.0, "avg_elapsed_s": 34.0}}`

## 已登记差异
- **Qwen3.5-4B planning latency**：report=38.9 s (40 real planning requests from server log)；benchmark=31.159 s (50-task harness aggregate)；处理=keep both; report uses server-log request set, P7-01 cross-check uses frozen benchmark aggregate; do not overwrite either
- **Qwen3-8B planning latency**：report=23.2 s (40 real planning requests from server log)；benchmark=18.568 s (50-task harness aggregate)；处理=keep both; same reason as 4B; do not overwrite either
- **Qwen3-8B benchmark rule parameter_accuracy**：report=rule 0.975 (generic Rule column from 4B run)；benchmark=0.2；处理=stale harness artifact in old 8B plan file; P7-01 records it as stale and uses recomputed/4B Rule value for selection; do not alter old evidence

## 选择
{
  "primary": "qwen35-4b-4bit",
  "alternate": "qwen3-8b-4bit (old generation; NOT Qwen3.5-9B)",
  "rule": "offline fallback only; never counted as LLM success",
  "unavailable": [
    "Qwen3.5-9B",
    "Qwen3.5-27B",
    "Qwen3.5-35B-A3B"
  ]
}

## 边界
{
  "frozen_engine_modified": false,
  "training_started": false,
  "new_paid_resources": false,
  "external_data_uploaded": false,
  "public_repo_push": false
}
