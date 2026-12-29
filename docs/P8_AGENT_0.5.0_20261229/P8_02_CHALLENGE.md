# P8-02 独立 100 条挑战集与 LLM 价值检验

## 挑战集

`agent/benchmarks/P8_CHALLENGE_100.json`：100 条，任务类别 A–J，覆盖自然语言中英文粤语、多轮/省略参数、多模型/多数据集、条件任务、未知字段、不兼容模型/数据集、运行中失败/依赖失败、历史续跑、复杂诊断。所有任务与 `agent/prompts` 的 few-shot 示例隔离；重建后哈希：

`08ffa3332f969d92829fa2e56c5fd076126d3c51cf6e2c34efa20105d3d8404f`

严格标记 `execute=true` 的 30 条为端到端执行分母（规划失败的也计入）。

## 规划结果（真实 LLM，同一服务器/同一挑战集子集）

受单次可用 GPU 时长限制，30 条规划子集结果：

| planner | n | plan_tasks | 完整计划正确率 | 说明 |
|---|---:|---:|---:|---|
| rule | 30 | 30 | 0.0% | 规则解析器在复杂子集；完整计划参数/工具顺序不达标 |
| qwen3-8b | 30 | 30 | 56.7% | 真实 8B 生成；17/30 完整计划正确 |
| qwen35-4b | 30 | 30 | 66.7% | 真实 4B 生成；20/30 完整计划正确 |

**不要按参数量假设**：真实基准中 4B 的完整计划正确率高于 8B（66.7% vs 56.7%），但单次延迟更慢（见 P8-03）。这只是该 30 条子集结果，不作普适结论。

## 执行结果

30 条 `execute=true` 任务全部真实尝试（不重复 id），但执行器只把 `attempted` 计入尝试，未完成不冒充完成。实际结果见 `P8_02_EXECUTIONS_30.json`：

- 30 条不同任务，`attempted=30`，`completed=20`，`completion_rate=66.7%`。实际尝试来源：4B 15 条、8B 1 条、规则 14 条；不是把同一批机器结果重复计数。
- 失败 10 条：7 条 compare 任务因“需要至少两个模型”的 preflight 拒绝（说明计划/参数不完整，未执行模型）；3 条 relation_eval 执行失败，保留原始错误。
- 测量文件 `P8_02_MEASUREMENTS.json`：计划正确 17/30（56.7%），端到端正确 17/30；已完成执行平均 22.35s（0–43s，n=20）。`human_interventions` 未测（脚本 `confirm=True` 启动，不冒充真人）；`recovery.recovered=0`（max_attempts=1，失败保留失败）；VRAM 实测 `P8_02_VRAM.json`：g25 smoke12 在单张 A10 上峰值 1363 MiB（1s 采样，含加载/推理），不是估算。执行时间取 `P8_02_RUN_DURATIONS.json` 的真实开始/结束时间。
- 另有独立完整的真实 `compare` 验收：`P8_08_COMPARE_ACTUAL.json`，g25 与 g18b 在同一 smoke12 上各完成 12 条，`status=completed`；该文件只作 compare 流程证据，不替代上面的 30 条分母。

规划成功和实际执行成功分栏记录：

- `plan_correct_full_rate`：任务、工具、工具顺序、参数、依赖、JSON 合法性全部通过的比例。
- `execution_completion_rate`：`execute_completed / 30`（规划失败或未执行仍计入分母）。
- `end_to_end_correct_rate`：真实执行正确或（未要求执行时）完整计划正确的比例。

## 独立验收

`test_agent_p8_challenge.py` 检查 100 条、10 类、恰好 30 条执行标记、哈希冻结、类别分布和提示隔离。
