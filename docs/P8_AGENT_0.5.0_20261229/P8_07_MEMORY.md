# P8-07 实验记忆升级

`agent/memory_store.py` 在保留旧 `experiment_memory.py` 追加式索引的前提下增加：

- 项目隔离：`<runs_root>/_memory/projects/<safe_project>/events.jsonl`；不允许跨项目读取。
- 事件：`record`（运行记录）、`revision`（同 pipeline 新版本）、`note`（备注）、`tombstone`（受控清除）。
- 查询：关键词、任务、模型、数据集、状态、标签、时间范围。
- 导出：JSONL/JSON/Markdown；受控 purge 先导出再写 tombstone，不物理删除。
- 续跑：`resume_plan(record_id)` 返回草稿，`requires_confirmation=true`，不会自动恢复旧权限、训练任务或已撤回结论。
- 集成：`orchestrator.run_pipeline` 在配置含 `project` 时写 v2 项目记忆；无 project 保持旧路径，旧测试不变。

CLI：

```bash
python -m agent.cli memory v2-search --project my_proj --q g330 --tag reviewed
python -m agent.cli memory v2-note --project my_proj --record-id <id> --text "复核"
python -m agent.cli memory v2-resume --project my_proj --record-id <id>
python -m agent.cli memory v2-export --project my_proj --out memory.jsonl
```

测试：`test_agent_memory_v2.py`（项目隔离、搜索/标签/导出、purge tombstone、草稿续跑、revision）。

## 真实项目记忆

`P8_07_MEMORY_SEARCH.json` 是对 `p8_challenge` 项目真实运行记录的检索：`n=5`，记录含 `record_id`、`revision`、真实 `run_dir`、engine SHA、诊断摘要和 `next` 建议；数据来自 `/tmp/yj_soft/agent050_p8/runs/_memory/projects/p8_challenge/events.jsonl`，不是手写样例。

`P8_07_MEMORY_RESUME.txt` 是对其中一条真实记录执行 `memory v2-resume` 的输出：`status=draft`、`requires_confirmation=true`、`permissions_restored=false`，并明确警告不恢复旧权限/训练/已撤回结论。可恢复能力是“生成草案，需用户确认”，不是自动重跑。
