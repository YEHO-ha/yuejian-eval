# P0 0.3.0 同步与审查记录（2026-12-29）

## 代码仓库

- 仓库：`YEHO-ha/yuejian-eval`（私有）
- 分支：`feature/evaluation-agent-0.3.0`
- HEAD：`b1f7e10d3c8218e3ecd783f08ac5b0a022fd1896`
- 基础 P5：`4c440f5`
- 提交：
  - P1 `f516836` LLM planner transport（真实后端 BLOCKED 时明确标注，不拿 mock 冒充）
  - P2 `b5475f3` config-driven generic evaluation + RAGTruth 真实数据证据
  - P3 `994cc81` traceable research diagnostics
  - P4 `27ca02e` Studio 0.3 plan review/config/failure/error states
  - P5 `3b32000` safety/metric freeze/rollback manifest
  - P0 audit `11b209e`；版本 `b1f7e10`
- 未合并公开主分支，未重写 Git 历史。

## 私有同步仓库

- 仓库：`YEHO-ha/yuejian-v7-archive`（私有）
- 分支：`codex/agent-0.3.0-sync-20261229`
- HEAD：`eb77a4f3be1278d772dd836faf0d7d02f6eb07e3`（同步包提交；源码 HEAD 见上）
- 包目录：`deepseek_build_v81/AGENT_0.3.0_20261229/`
- 内容：
  - `SOURCE/agent`：P1–P5 源码（30 个文件，含 generic_eval/research_diagnose/safety/studio）
  - `TESTS`：18 个 `test_agent_*.py`
  - `DOCS`：P0–P5 记录与证据副本
  - `EVIDENCE`：P3 原始诊断 JSON、P4 smoke、FREEZE、ROLLBACK 记录
  - `CANDIDATES`：0.1/0.2 回滚候选、P5 generic 候选（无权重）
  - `LOGS/AGENT_0.3_FULL_TEST_20261229.log`
  - `SHA256SUMS.txt`
- 校验：`git ls-remote --heads origin codex/agent-0.3.0-sync-20261229` 返回上述 HEAD；
  包内全文件 SHA256 已生成。

## 测试与候选包

- 全仓实际测试：`Ran 1236 tests in 52.434s — OK (skipped=1)`（`LOGS/AGENT_0.3_FULL_TEST_20261229.log`）。
- 0.2 候选 `AGENT_CANDIDATE_0.2.0rc1.zip` SHA256
  `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`；
  包内三冻结 engine 文件 SHA 与 `agent/frozen.py` 一致；真实 smoke pipeline
  `20261229-025333-e415b8cb` completed/exit 0/acceptance 1/1。
- 0.1 回滚候选 `AGENT_CANDIDATE_0.1.0rc1.zip` 保留；`agent-v0.1.0rc1` / `595ffd5` 未移动。

## 审查结论与边界

- P0 文档审计：`docs/P0_DOCS_PRIVATE_INFO_AUDIT_20261229.json/.md`，历史文档内部路径/私人信息
  未删除、未改写历史，公开导出前需迁移或占位符。
- P5 当前工作树 `yuejian_eval.py`/`backends.py`/`span_backend.py` 为 0.6.0rc1 后版本，
  与 `agent/frozen.py` 的 RC7-R2.1.1 冻结 SHA 不一致；执行器拒绝执行，**未绕过**。
  0.2 候选包内文件一致且 smoke 通过；0.3 新任务需恢复冻结源或经授权重新冻结。
- 不训练、不删数据、不外发、不调用收费 API、不伪造真人试用；不改变六数
  40000/40000/14154/5600/3750/EN1·粤0。
