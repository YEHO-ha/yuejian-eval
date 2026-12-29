# P8 — Evaluation Agent 0.5（候选）实施说明

本目录保存 P8 的真实产物、测试证据和验收记录。历史 P7 原始结果不覆盖；所有指标均来自真实执行或明确标为 `BLOCKED` / “不可计算”。

## 任务状态（按实际交付）

| 任务 | 交付 | 证据 |
|---|---|---|
| P8-01 P7 指标修复 | 原 P7 文件只读复制并 SHA256 固化；完整计划正确率纳入 JSON 合法性；澄清/拒绝/异常失败分开 | `P8_01_P7_REPAIR.json/md`、`P8_CANONICAL_METRICS.json`、`test_agent_p8_repair.py` |
| P8-02 LLM 价值检验 | 独立 100 条挑战集（10 类、30 条执行任务）；规划结果与真实执行结果分开记录；30 条真实尝试 20 完成 | `P8_CHALLENGE_100.json`、`P8_CHALLENGE_RESULT_*.json`、`P8_02_EXECUTIONS_30.json`、`P8_02_EXECUTION_SUMMARY.json`、`test_agent_p8_challenge.py` |
| P8-03 混合智能规划 | `auto/rule/local_llm/compatible_api` 四模式；简单任务规则、复杂任务 LLM；prompt 缓存；冷/热延迟基准 | `agent/planner.py`、`agent/prompt_builder.py`、`P8_PLAN_MODE_BENCH_*.json`、`P8_03_LLM_GAIN.json` |
| P8-04 数据与工具兼容性 | 字段映射、任务类型、标签空间、证据/跨度能力描述；执行前不兼容闸门；不静默改金标 | `agent/dataset_profile.py`、`agent/compatibility.py`、`test_agent_dataset_profile.py` |
| P8-05 科研诊断 | 跨语言差异、证据充分性、配对净修复/退化、错误聚类、污染审计；缺数据 BLOCKED | `agent/research_diagnose.py`、`test_agent_p8_diagnostics.py` |
| P8-06 Studio 产品 | 首页/Agent/数据集/模型/计划/运行/结果/对比/错误/记忆/导出/设置 12 页面；统一主题与导航；本地 API | `agent/studio_ui.py`、`agent/studio_server.py`、`test_agent_studio_p8.py` |
| P8-07 实验记忆 | 追加式事件、项目隔离、搜索/过滤/备注/导出/tombstone/revision/续跑草案 | `agent/memory_store.py`、`test_agent_memory_v2.py` |
| P8-08 安装与最终验收 | 完整候选 wheel、独立安装校验、Windows/Linux 验证、五项流程验收 | `verify_agent_install.py`、`P8_08_INSTALL.md`、`P8_ACCEPTANCE_MATRIX.json` |

## 边界

- 兼容 API 未显式授权时保持 `BLOCKED`，不伪造远端调用。
- 人工试用若没有参与者保持 `BLOCKED`；不虚构人工结果。
- 1262（现为更多）单元测试只作回归证据，不作为“产品完整”的证明；产品验收以下方真实安装和五项流程为准。
- 本目录不包含内部服务器地址、密钥或权重；私有归档另行同步。
