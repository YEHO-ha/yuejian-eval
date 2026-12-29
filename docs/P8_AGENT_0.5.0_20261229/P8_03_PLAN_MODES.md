# P8-03 混合智能规划

## 四种模式

| 模式 | 触发 | 行为 |
|---|---|---|
| `auto` | 默认 | 简单清晰任务用规则；复杂/多步/含上下文任务用已配置 LLM；无可验证 LLM 时显式标记 `rule_fallback_unverified`，不冒充 LLM |
| `rule` | 离线/确定性 | 规则解析器，不调用任何模型 |
| `local_llm` | 本地 command 或 loopback endpoint | 真实本地 LLM；非本地传输被判 `BLOCKED` |
| `compatible_api` | 兼容 API | 必须 `authorized=true` + `remote_authorized=true` + `YJ_AGENT_ALLOW_LLM=1`；否则 `BLOCKED` |

## 减少重复

`agent/prompt_builder.py` 缓存静态工具卡与别名索引（`lru_cache`，上限 32），每次请求只拼接可变用户文本；`prompt_metrics` 记录 prompt 版本和字符数，不伪造 provider token 数。简单任务直接走规则，不产生 LLM 调用。

## 延迟基准

`agent/benchmarks/plan_mode_bench.py` 输出冷启动（清空缓存后的第一次）与热启动 P50/P95。真实数字（同一服务器、同一提示、3 次）：

| planner | cold | P50 | P95 | 成功 |
|---|---:|---:|---:|---:|
| rule（本地） | 1.5 ms | 0.2 ms | 0.2 ms | 3/3 |
| qwen3-8b（local_llm） | 39.9 s | 41.0 s | 52.0 s | 3/3 |
| qwen35-4b（local_llm） | 55.9 s | 57.3 s | 65.0 s | 3/3 |

**不要假设 4B 比 8B 快**：本机真实基准中 4B 比 8B 慢约 40%；模型选择以真实基准为准，而不是参数量。以上是规划调用延迟，不含执行模型推理。

## LLM 实际增益（同一挑战集，30+30 条）

`P8_03_LLM_GAIN.json` 是同一批挑战任务上的真实规划对比：简单 30 条取 A/B 类，复杂 30 条取 D/J/H/I 类（均非训练样例，challenge hash 未变）。

| 子集 | rule 计划正确 | 4B 计划正确 | 8B 计划正确 | auto 计划正确 |
|---|---:|---:|---:|---:|
| 简单 30（A/B） | 21/30 = 70.0% | 20/30 = 66.7% | 17/30 = 56.7% | 21/30 = 70.0% |
| 复杂 30（D/J/H/I） | 0/29 = 0.0% | 6/29 = 20.7% | 6/29 = 20.7% | 6/29 = 20.7% |
| 合计 60（端到端） | 22/60 = 36.7% | 26/60 = 43.3% | 23/60 = 38.3% | **27/60 = 45.0%** |

**结论不是“LLM 全面更好”**：简单任务上规则明显更准、更快；LLM 的真实增益只在复杂子集出现（+20.7pp 计划正确）。`auto` 在简单任务走规则（平均 1.3ms）、复杂任务走 LLM，60 条端到端 45.0%，高于纯规则 36.7%，平均规划延迟约 11.68s，低于纯 4B 31.73s/纯 8B 20.66s。这是混合规划的实际价值，不是把 LLM 当万能。

## 准确边界

- `local_llm`/`compatible_api` 仅在真实调用成功后才标记 `llm_verified=true`。
- 测试用 contract backend 只能标 `llm_contract_only`，不能算真实 LLM 验收。
- 兼容 API 没有授权时保持 BLOCKED；没有用 mock 冒充。
