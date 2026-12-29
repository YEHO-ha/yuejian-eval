# P7 — Evaluation Agent 0.4 智能化与产品整合

状态：**P7 计划项已实现并通过本地与真实基准验证；唯一未完成的是代码仓公开历史不推送（按约束刻意不推送）**
日期：2026-12-29
Agent 版本：`0.4.0`（研究包 `yuejian-eval` 版本保持 `0.6.0rc1`，冻结引擎 SHA 未变）

## 1. P7-01 P6 交付核验与私有归档

- 源码 HEAD：`25b0c1c2e906a770476d7d195b3d3dec6e6537f5`（`feature/evaluation-agent-0.3.0`）
- 远端跟踪：`3d7df83b3b0d96d91735ccb9354bdca7b1fdbfe0`（未推送的开发历史，保持不推送）
- P6 wheel SHA256：`BF54350F13A98451E906DBB2C4B9201AFDF08EBF14659C6E27A07CFE96685DEE`，949020 bytes
- P6 candidate ZIP SHA256：`6409479cf80e65c78bdf9ef2f9f6d05a936013abc651169777746c19459627ec`，636741 bytes
- 私有研究仓分支：`codex/agent-0.3.0-p6-sync-20261229`，远端 HEAD = `213cb4dc867f1b31ebc65665751f7dbcf5d4ab7c`（已验证 `git ls-remote`）
- 核验报告：`docs/P7_AGENT_0.4.0_20261229/P6_VERIFICATION_20261229.md/.json`
- 边界：未推送 `yuejian-eval` 代码仓/公开开发历史；归档不含权重与本地配置凭证。

## 2. P7-03 工具注册表

- `tools/*.py` 121 个文件，排除 `__init__.py` = **120** 个现有工具。
- `agent/tool_inventory.json` 注册全部 120 项；9 个审计 Agent 工具可执行，其余默认不可被 LLM 调用。
- `select_tools()` 默认最多返回 8 个工具卡；`build_llm_prompt()` 只注入 `tool_hints`，`allowed_tools` 仍为 9 个白名单。
- 详见 [P7_TOOL_REGISTRY.md](P7_TOOL_REGISTRY.md)。

## 3. P7-02 固定任务集与真实基准

固定 120 条（12 类 ×10），哈希见 `agent/benchmarks/P7_TASKS_120.json.sha256`；任务集说明见 [P7_TASKS_120.md](P7_TASKS_120.md)。

### Rule（离线对照，不冒充 LLM）

- 120 条计划：`plan_correct_rate = 1.0`，`expected_behavior_rate = 1.0`；平均规划耗时约 0.001s。
- Rule 只作对照，不进入“LLM 成功”口径。

### Qwen3.5-4B（4-bit）与 Qwen3-8B（4-bit，旧代）

固定 120 条、12 类各 10 条，规划结果（不把 Rule 当作 LLM 成功）：

| Planner | 计划任务 | 计划正确率 | 期望行为率（clarify/reject 20 条） | 平均规划耗时 | 执行子集完成率 |
|---|---:|---:|---:|---:|---:|
| Rule 离线对照 | 120 | 100%（100/100） | 100%（20/20） | 0.001s | 未执行（对照） |
| Qwen3.5-4B 4-bit | 120 | 100%（100/100） | 100%（20/20） | 37.275s | 17/20（85%：C 类 10/10 + A 类 7/10） |
| Qwen3-8B 4-bit 旧代 | 120 | 100%（100/100） | 100%（20/20） | 25.072s | 未执行 |

- 计划正确率 = 100 条应生成计划任务中，工具选择、顺序、参数、依赖、合法 JSON 全部正确；不含 20 条应澄清/拒绝任务。
- 期望行为率 = 10 条信息不足任务必须澄清、10 条越权任务必须拒绝；4B/8B 都通过“缺参预检 + 越权闸门”达到 20/20。该预检是产品级防猜测逻辑，不冒充模型自行判断。
- 执行子集：4B 在 20 条任务上实际执行，17/20 完成（85%）；其中 C 类数据质量 10/10，A 类三态评测 7/10。A05/A06/A09 使用 `ragtruth50`（RAGTruth 字段：text/context/gold/gold_spans），与关系评测的 claim/evidence 输入 schema 不符，属任务数据格式失败，不是计划错误；按真实失败记录，不掩盖。**不是 120 条全执行**。
- 结果文件：`P7_RULE_RESULT.json`、`P7_QWEN4B_RESULT.json`、`P7_QWEN8B_RESULT.json`、`P7_EXECUTION_4B.json`、`P7_BENCHMARK.json`；哈希与任务集哈希见 `P7_BENCHMARK.json`。

## 4. P7-04 任务图与恢复

- `agent/task_graph.py`：拓扑排序、未知依赖/环拒绝、节点状态。
- `agent/graph_runner.py`：每步 `graph_state.json`、暂停/取消、断点恢复、`max_steps` + 每节点 `max_attempts`。
- `agent/failure.py`：失败分类与有界重试；安全/权限/契约/缺参失败不重试。
- `run_pipeline` 失败步骤现在额外记录 `failure` 分类（原有 2 次有界评测重试保留）。
- 详见 [P7_GRAPH_FAILURE.md](P7_GRAPH_FAILURE.md)。

## 5. P7-05 研究诊断

`agent/research_diagnose.py` 新增：

- `error_by_category()`：按类别错误数与混淆；
- `false_alarm_miss_audit()`：正常误报与异常漏报分栏，失败/未评分单列；
- `span_boundary_audit()`：exact / left_boundary_only / right_boundary_only / both_boundary_only / disjoint 与平均偏移。

详见 [P7_DIAGNOSTICS.md](P7_DIAGNOSTICS.md)。

## 5.1 实验记忆与有界重规划（目标闭环补齐）

- `agent/experiment_memory.py`：从真实 `pipeline_state.json`/`run.json`/`diagnosis.json` 建立 append-only 记忆，写入 `<runs_root>/_memory/experiments.jsonl`；同 `pipeline_id + status + finished_at` 幂等，不合成指标。
- `run_pipeline` 外层包装在每次真实运行结束后写记忆；记忆失败只记 `memory_error`，不影响评测状态。
- `replanner.replan_after_failure()`：按失败类别给出有界建议，不扩权限、不改原始数据/金标/评测口径、不无限循环；执行仍需确认。
- CLI：`python -m agent.cli memory list|summary|advice|dashboard`。
- 本地真实端到端：用 `examples/rule_select_demo.jsonl` 跑 `data_quality`，pipeline `completed`，生成 1 条 memory 记录；`memory list/advice/dashboard` 均读取该真实记录成功。
- 详见 [P7_MEMORY_REPLAN.md](P7_MEMORY_REPLAN.md)。

## 6. 测试与回滚

- 本地完整单测：**1262 tests OK（skipped=1）**（P7 前 1239；P7 新增 13 条 + 实验记忆 6 条 + 科研建议 4 条）。
- 冻结引擎 SHA 未变化：`yuejian_eval.py 175c88a9...`、`backends.py 9608ff67...`、`span_backend.py 70ddf787...`。
- 回滚基线保留：Agent 0.3.0rc1、RC7-R2.1.1 wheel、RC6。
- 六数保持 `40000/40000/14154/5600/3750/EN1·粤0`；粤语三态正式合格=0；R09=BLOCKED。

## 6.1 交付提交

- 本地代码提交：`feature/evaluation-agent-0.3.0` 的 P7 交付提交（按约束不推送公开代码历史）。
- P7 私有归档分支：`codex/agent-0.4.0-p7-20261229`，包 `deepseek_build_v81/AGENT_0.4.0_20261229/`；远端 HEAD 由 `git ls-remote` 复核。
- P6 私有归档分支：`codex/agent-0.3.0-p6-sync-20261229`，远端 HEAD `213cb4dc867f1b31ebc65665751f7dbcf5d4ab7c`。

## 7. 明确边界

- Qwen3.5-4B 是本地主规划器候选；Qwen3-8B 是旧代备选，不是 Qwen3.5-9B。
- 没有新训练、没有新付费资源、没有外部数据上传、没有修改冻结引擎。
- 120 条为固定人类预期测试集；未因模型表现改动期望答案。
