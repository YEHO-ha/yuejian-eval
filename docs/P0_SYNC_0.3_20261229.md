# P0 0.3.0 同步与审查记录（2026-12-29）

## 代码仓库

- 仓库：`YEHO-ha/yuejian-eval`（私有）
- 分支：`feature/evaluation-agent-0.3.0`
- HEAD：以远端分支最新提交为准（本记录写入时 `3c4f0d2`）
- 基础 P5：`4c440f5`
- 提交：
  - P1 `f516836` LLM planner transport（真实后端 BLOCKED 时明确标注，不拿 mock 冒充）
  - P2 `b5475f3` config-driven generic evaluation + RAGTruth 真实数据证据
  - P3 `994cc81` traceable research diagnostics
  - P4 `27ca02e` Studio 0.3 plan review/config/failure/error states
  - P5 `3b32000` safety/metric freeze/rollback manifest；P5 引擎审计/真实执行 `4f4bc22`
  - P0 audit `11b209e`；版本 `b1f7e10`
- 未合并公开主分支，未重写 Git 历史。

## 私有同步仓库

- 仓库：`YEHO-ha/yuejian-v7-archive`（私有）
- 分支：`codex/agent-0.3.0-sync-20261229`
- HEAD：以远端分支最新提交为准（本记录写入时 `eb77a4f`）
- 包目录：`deepseek_build_v81/AGENT_0.3.0_20261229/`
- 内容：
  - `SOURCE/agent`：P1–P5 源码（30 个文件，含 generic_eval/research_diagnose/safety/studio）
  - `TESTS`：18 个 `test_agent_*.py`
  - `DOCS`：P0–P5 记录与证据副本
  - `EVIDENCE`：P3 原始诊断 JSON、P4 smoke、FREEZE、ROLLBACK 记录
  - `CANDIDATES`：0.1/0.2 回滚候选、0.3 候选、P5 generic 候选（无权重）
  - `LOGS/AGENT_0.3_FULL_TEST_20261229.log`
  - `SHA256SUMS.txt`
- 校验：`git ls-remote --heads origin codex/agent-0.3.0-sync-20261229` 返回上述 HEAD；
  包内全文件 SHA256 已生成。

## 测试与候选包

- 全仓实际测试：`Ran 1238 tests in 50.327s — OK (skipped=1)`（`LOGS/AGENT_0.3_FULL_TEST_20261229.log`）。
- 0.2 候选 `AGENT_CANDIDATE_0.2.0rc1.zip` SHA256
  `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`；
  其 zip 内三 engine 文件为 0.5.98 旧版（`61d46b9…`/`ca270e3…`/`2437189…`），**不是**
  正式 RC7-R2.1.1 wheel；0.2 历史 smoke `20261229-025333-e415b8cb` 使用独立
  candidate_full（引擎 175c/9608/70dd）运行，不能写成 zip 与正式 wheel 逐字节一致。
- 0.3 候选 `AGENT_CANDIDATE_0.3.0rc1.zip` SHA256
  `6409479cf80e65c78bdf9ef2f9f6d05a936013abc651169777746c19459627ec`，包内为正式
  RC7-R2.1.1 wheel 三文件；独立解压后 `73 tests OK (skipped=1)`，并在服务器独立运行
  `20261229-170259-1723e5fa` completed/acceptance true。
- 0.1 回滚候选 `AGENT_CANDIDATE_0.1.0rc1.zip` 保留；`agent-v0.1.0rc1` / `595ffd5` 未移动。

## 审查结论与边界

- P0 文档审计：`docs/P0_DOCS_PRIVATE_INFO_AUDIT_20261229.json/.md`，历史文档内部路径/私人信息
  未删除、未改写历史，公开导出前需迁移或占位符。
- P5 已按正式 RC7-R2.1.1 wheel（`bf54350f…`）核对三引擎文件：工作树
  `175c88a9…`/`9608ff67…`/`70ddf787…` 与 wheel 一致；`agent/frozen.py` 旧映射曾误用
  0.2 候选的 0.5.98 旧值，已按 wheel 勘误，未修改引擎逻辑/指标/分母/标签/坐标。
  0.3 真实 pipeline `20261229-165441-1723e5fa` completed，acceptance 1/1；
  另有真实 g25 600 行 `20261229-172345-c8570cb7` completed、macro-F1 .804609、acceptance true；
  Studio 真实 HTTP job `2cd72d0d5b55` completed/acceptance true。
- 0.3 真实 LLM planner 仍 BLOCKED（无授权 LLM 后端），规则规划始终标记
  `rule_fallback_unverified`，未拿 mock 冒充。
- 不训练、不删数据、不外发、不调用收费 API、不伪造真人试用；不改变六数
  40000/40000/14154/5600/3750/EN1·粤0。
