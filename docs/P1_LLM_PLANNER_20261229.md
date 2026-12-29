# P1 真实 LLM Planner（2026-12-29）

## 状态

**BLOCKED（真实 LLM 验收）**：当前环境没有经用户授权的真实 LLM 端点/本地模型命令，也没有 `YJ_AGENT_ALLOW_LLM=1` 的运行授权。因此不声称 LLM Planner 已验证；不拿 mock 或测试桩冒充真实 LLM。

可执行部分已完成：pluggable transport、统一结构化计划、权限/预算/验收字段、五类规划契约测试和确定性回退。

## 实现

- `agent/llm_backend.py`
  - `openai_compatible`：OpenAI 兼容 HTTP，支持本地回环和经授权的远端；拒绝未授权远端；API key 只从环境变量读取，不写入状态/日志。
  - `command`：本地 argv 程序，prompt 从 stdin 进入，stdout 必须是 JSON。
  - 双闸：配置 `llm.authorized`（远端另需 `remote_authorized`）+ 环境 `YJ_AGENT_ALLOW_LLM=1`。
- `agent/planner.py`
  - `LLMPlanner` 只在真实调用成功后标记 `llm_verified=true`；测试 transport 只能标 `llm_contract_only`。
  - `validate_plan` 强制每个 step 包含工具、参数、依赖、权限、预算、验收；拒绝未知工具、网络/训练权限、循环依赖、超步数/超工具调用。
  - `guard_request` 拒绝训练、删除数据、发布/外发、改金标/实验记录、读取/导出凭证等需另行授权的请求。
  - 无 LLM 时 `plan_task(..., "auto")` 明确返回 `rule_fallback_unverified`，不静默冒充。
- `agent/data_quality_runner.py` + `agent/data_quality.py`：数据质量任务可真实执行，输出 `data_quality.json`。
- `agent/local_config.example.json` 增加 LLM transport 示例（所有授权默认 false）。

## 验证（全部为本地契约/执行测试，不是真实 LLM 验收）

运行：`python -m unittest test_agent_planner test_agent_llm_backend`（本地 Python 3.12）。
结果：13 tests OK。

覆盖：
1. 多模型比较：`test_llm_contract_multi_model_plan`、`test_multi_model_plan_has_independent_subtasks`。
2. 数据质量检查：`test_llm_contract_data_quality_and_diagnosis`、`test_data_quality_is_really_executable`（真实读取本地 2 行 JSONL，输出 `data_quality.json`）。
3. 评测结果后的诊断选择：`test_replan_after_failure_keeps_metadata` 与 `replanner.propose_next` 的 `diagnose/report` 路径。
4. 工具失败后的重新规划：失败结果返回 `inspect_model` / `inspect_dataset`，且不自动执行，需再次确认。
5. 无效/越权拒绝：`test_plan_contract_rejects_unauthorized_and_invalid_requests`（训练/删除/发布；未知工具 `shell`；网络权限）。

## BLOCKED 证据

`YJ_AGENT_CONFIG=agent/local_config.example.json python -m agent.cli planner --planner llm` 输出：

```json
{
  "available": false,
  "verified": false,
  "kind": "llm",
  "status": "blocked",
  "reason": "LLM endpoint is not authorized in local config"
}
```

要解除 BLOCKED，需要用户提供/授权真实端点或本地模型命令，并显式设置：
- 配置 `llm.authorized=true`；
- 远端另设 `remote_authorized=true` 且 API key 环境变量已由用户注入；
- 运行时设置 `YJ_AGENT_ALLOW_LLM=1`；
- 用真实调用返回的合法计划重新验收，不以本轮测试桩结果替代。
