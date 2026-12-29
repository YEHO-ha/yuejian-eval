# Evaluation Agent 0.3 P5 最终交付与恢复报告（2026-12-29）

## 1. 结论

- P0–P5 已按顺序完成；P5 冻结引擎审计、真实端到端、Studio 交互、通用任务、候选包独立运行均已完成。
- 真实 LLM planner 仍 **BLOCKED**：无授权真实 LLM 后端，规则规划器始终标 `rule_fallback_unverified`，未用 mock 冒充 LLM。
- 不改变六数 `40000/40000/14154/5600/3750/EN1·粤0`；粤语三态正式合格仍为 **0**。

## 2. 源码与回滚

| 项目 | 值 |
|---|---|
| 代码仓 | `YEHO-ha/yuejian-eval`（私有） |
| 分支 | `feature/evaluation-agent-0.3.0` |
| HEAD | 以远端分支最新提交为准；P5 证据提交 `2910357d92658c4a40be248dedfc435175f8e4f5`（本报告随最终文档提交更新） |
| P1 | `f516836` LLM planner transport（真实后端 BLOCKED） |
| P2 | `b5475f3` 通用 evaluation + RAGTruth 真实数据 |
| P3 | `994cc81` 可追溯研究诊断 |
| P4 | `27ca02e` Studio 0.3 |
| P5 安全 | `3b32000` |
| P5 引擎审计/真实证据 | `4f4bc22` / `2910357` |
| 备份分支 | `backup/agent-0.3.0-postfreeze-engine-1b8bc30` |

回滚：

```powershell
git checkout backup/agent-0.3.0-postfreeze-engine-1b8bc30
# 或仅回退 frozen.py 勘误
git checkout 1b8bc30 -- agent/frozen.py
```

## 3. 引擎恢复前后差异

权威源：正式 RC7-R2.1.1 wheel `yuejian_eval-0.6.0rc1-py3-none-any.whl`
SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`。

| 文件 | 恢复前工作树 | 恢复后/正式 wheel | 判定 |
|---|---|---|---|
| `yuejian_eval.py` | `175c88a9…` | `175c88a9…` | 逐字节一致（LF） |
| `backends.py` | `9608ff67…` | `9608ff67…` | 逐字节一致（LF） |
| `span_backend.py` | `70ddf787…` | `70ddf787…` | 逐字节一致（LF） |

`agent/frozen.py` 原期望值为 0.2 候选 zip 的 0.5.98 旧值
（`61d46b9…`/`ca270e3…`/`2437189…`），与正式 wheel 矛盾；已按正式 wheel 勘误，
未修改引擎逻辑、指标定义/分母、标签映射、字符坐标。详细逐项审计见
`P5_ENGINE_RESTORE_AUDIT_20261229.md`。

## 4. 测试与真实运行

| 项目 | 实际结果 |
|---|---|
| 全仓回归 | `Ran 1238 tests in 50.327s — OK (skipped=1)` |
| 0.3 候选独立解压测试 | `Ran 73 tests in 4.415s — OK (skipped=1)` |
| 真实 g25 smoke12 pipeline | `20261229-165441-1723e5fa` completed；preflight→eval→diagnose→report→acceptance 全 completed；acceptance **1/1**；12 行全部 gold supports，macro_f1=null 属预期 |
| 真实 g25 600 行 pipeline | `20261229-172345-c8570cb7` completed；均衡 devN03v2b 600 行（各 200），coverage 1.0；macro-F1 **0.8046092479**；per-class F1 supports .761644 / refutes .82 / insufficient .832184；acceptance true |
| Studio 真实 HTTP | job `2cd72d0d5b55`；bootstrap→plan→run→job→result 全通；state completed、acceptance true、report_len 2131 |
| 0.3 候选独立解压真实运行 | pipeline `20261229-170259-1723e5fa` completed；三引擎 SHA 与正式 wheel 一致 |
| 通用分类 RAGTruth 50 行 | accuracy 0.66 / macro-F1 0.648615（确定性基线） |
| 通用 span RAGTruth 50 行 | char P .040318 / R .955598 / F1 .077372（确定性基线） |
| 安全/取消/重试 | `test_agent_safety` 4 OK；`test_agent_security` 10 OK；`test_agent_orchestrator` 5 OK（含取消、未知控制拒绝、eval 二次重试恢复） |

真实运行使用模型 `g25`（`/data/audio/yehaochuan/v84work/g25s4500_s17`），
数据集 `/tmp/yj_soft/evalgen/candidate_smoke12.jsonl`；仅验证 Agent 链路/产物验收，
不构成模型质量结论。

## 5. 候选包与 SHA256

| 包 | SHA256 | 说明 |
|---|---|---|
| `AGENT_CANDIDATE_0.3.0rc1.zip` | `6409479cf80e65c78bdf9ef2f9f6d05a936013abc651169777746c19459627ec` | 636741 B；含正式 wheel 三引擎；无权重、无本地配置 |
| `AGENT_CANDIDATE_0.2.0rc1.zip` | `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086` | 回滚候选；其 zip 内 engine 为 0.5.98 旧版，不等价正式 wheel |

证据目录：`docs/P5_EVIDENCE_20261229/`（`agent030_live/smoke12`、`studio_api_smoke`、
`candidate_smoke`、`generic_cls`、`generic_span`、完整测试日志、候选包）。
私有同步仓：`YEHO-ha/yuejian-v7-archive` 分支
`codex/agent-0.3.0-sync-20261229`，包目录 `deepseek_build_v81/AGENT_0.3.0_20261229/`。

## 6. 禁止事项

- 未训练/微调、未删除金标或记录、未外发数据、未调用收费 API、未公开合并/发布。
- 不把 12 行 supports smoke 当模型质量结论；不把 mock/规则规划当真实 LLM；不修改冻结标准。
