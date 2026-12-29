# P7-03 统一工具注册表与分层检索

## 盘点结果

- `tools/*.py` 共 **121** 个文件；排除 `__init__.py` 后为 **120** 个现有工具。
- 统一注册表：`agent/tool_inventory.json`（由 `agent/tool_inventory.py` 生成，`existing_tool_count=120`）。
- Agent 可执行白名单：**9** 个 `agent_tools`；120 个研究/工程工具默认 `callable_by_agent=false`，不直接暴露给 LLM。

## 注册字段

每个工具记录：`tool_id`, `module`, `purpose`, `input_schema`, `output_schema`, `preconditions`, `risk_level`, `dependencies`, `resource_need`, `entrypoint`, `callable_by_agent`, `notes`。

`risk_level` 限定为：`read_only`, `run_dir_write`, `local_model_read`, `network`, `training`, `destructive`。高风险工具不进入规划上下文。

## 分层检索

`select_tools(text, task_type=None, k=8)`：

1. 从注册表取候选；
2. 默认只保留 `callable_by_agent=true` 的 9 个审计工具；
3. 按任务类型默认链 + 关键词/用途匹配排序；
4. 返回至多 `k=8` 个工具卡，不把 120 项说明塞进 prompt。

`build_llm_prompt()` 在 prompt 中增加 `tool_hints`（最多 8 个），但 `allowed_tools` 只含 9 个审计工具；执行器仍以 `tool_registry`/allowlist 为准，LLM 只输出结构化 `steps`。

## 执行边界

- `build_commands()` 使用 argv 列表，不启用 `shell=True`。
- `validate_plan()` 拒绝步骤或 `params` 中出现 `argv`、`command`、`shell`、`shell_command`、`cmd`。
- 工具 ID 不在审计白名单时直接 `AgentError`。
- 研究工具可以登记、检索、人工调用；不会因“在注册表里”自动获得执行权限。
