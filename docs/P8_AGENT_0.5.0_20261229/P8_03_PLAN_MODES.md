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

## 准确边界

- `local_llm`/`compatible_api` 仅在真实调用成功后才标记 `llm_verified=true`。
- 测试用 contract backend 只能标 `llm_contract_only`，不能算真实 LLM 验收。
- 兼容 API 没有授权时保持 BLOCKED；没有用 mock 冒充。
