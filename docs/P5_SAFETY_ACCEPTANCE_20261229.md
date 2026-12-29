# P5 安全、指标冻结与回滚验收（0.3，2026-12-29）

## 1. 指标定义冻结

`agent/safety.py` 声明 `METRIC_SPEC_VERSION=0.3.0`，并输出：

- 指标定义 SHA256：`8dc02aefd388548cb071ccd0eeafe317061c7362e046cabbfb1f670e8bceaf75`
- 冻结 engine SHA（正式 RC7-R2.1.1 wheel，来源 `agent/frozen.py` 勘误后）：
  - `yuejian_eval.py` `175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09`
  - `backends.py` `9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c`
  - `span_backend.py` `70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c`
- 关系/字符 Span/通用分类/通用字符定位的必需字段在 `metric_spec()` 中固定；
  `safety-check --metrics ... --kind ...` 可检查实际 metrics 是否缺字段。

## 2. 安全边界

`agent/safety.py` 的 policy 明示并不可绕过：

- 不训练/微调，不调用收费 API，不外发数据，不自动改金标，不自动删除记录，不伪造真人试用。
- `agent/planner.guard_request` 对训练、删除、发布/外发、修改金标、读取密钥等请求在规划前拒绝；
  不会把这些请求交给执行器。
- `agent/executor` 仍要求在规划/执行前校验冻结 engine SHA、模型 allow-list、真实路径/符号链接、
  授权范围、数据 roots 和运行目录；CLI/Studio 不提供绕过开关。

## 3. 回滚基线

`agent/safety.py` 固化并保留：

| 基线 | 引用 |
|---|---|
| RC6 canonical | `de4086e15d293110aa6e3c2801c0a1f23bb73194` |
| RC7 R2.1.1 | `2e0bc08827903f5be99518102d1e760217a7127a` |
| Agent 0.1.0rc1 | `595ffd5af99b9addea80754c7890f3d03efe4fbe` |
| Agent 0.2.0rc1 | `c51334e`（分支 `feature/evaluation-agent-0.2.0` HEAD） |

`AGENT_ROLLBACK_EVIDENCE_20261229.json` 记录 Agent 0.1 变更范围仅 `agent/` 和
`test_agent_*.py`、冻结引擎 diff 为空；`FREEZE_RECORD_0.6.0rc1.json` 记录 RC7-R2.1.1
tag/commit 与 wheel SHA。0.1/0.2 回滚基线未移动、未重写历史。

## 4. 独立测试

- `python -m unittest test_agent_safety` → **4 tests OK**：
  - 指标指纹稳定；
  - 关系/通用 Span schema 通过，缺字段拒绝；
  - manifest 含回滚基线与 policy；
  - `guard_request` 拒绝训练/删除/外发。
- 其他阶段独立测试：P1 14、P2 4、P3 4、P4 5；全仓回归实际 **1238 tests OK（skipped=1）**，
  日志 `_tmp/AGENT_0.3_FULL_TEST_20261229.log`。
- `test_agent_orchestrator` 增加并实际通过：取消/控制标记、未知控制拒绝、eval 首次失败第二次重试恢复。
- 合成数据只做功能测试；RAGTruth P2 是真实外部数据，明确 MIT 许可；P5 不把合成夹具当泛化成绩。

## 5. 完整轨迹与证据

- 0.2 真实候选 `AGENT_CANDIDATE_0.2.0rc1.zip`：SHA256 `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`；
  该候选 zip 内三 engine 文件为 0.5.98 旧版（`61d46b9…` / `ca270e3…` / `2437189…`），
  **不是**正式 RC7-R2.1.1 wheel；详见 `P5_ENGINE_RESTORE_AUDIT_20261229.md`。
- 0.3 候选包 `AGENT_CANDIDATE_0.3.0rc1.zip` SHA256
  `6409479cf80e65c78bdf9ef2f9f6d05a936013abc651169777746c19459627ec`（636741 bytes）；
  解压到独立目录后 73 tests OK（skipped=1）；独立解压到服务器真实运行
  pipeline `20261229-170259-1723e5fa` completed，acceptance true。
- 当前 0.3 真实 pipeline：`20261229-165441-1723e5fa`，12 行 g25 smoke12，状态 completed，
  steps `eval → diagnose → report → acceptance` 全部 completed，acceptance 1/1；产出
  `report.json`、`predictions.jsonl`、`diagnosis.json`、`agent_report.md`、`acceptance.json`。
  12 行全部 gold supports，macro_f1=null 属预期，不能当模型质量结论。
- **真实 600 行 pipeline**：`20261229-172345-c8570cb7`，g25 在均衡 `devN03v2b` 600 行
  （supports/refutes/insufficient 各 200）completed，coverage 1.0，macro-F1 **0.8046092479**；
  per-class F1：supports .761644 / refutes .82 / insufficient .832184；acceptance true。
  该 600 行由 `devN03v2b.jsonl` 仅做字段映射得到（原文/证据/金标不变，脚本
  `docs/P5_EVIDENCE_20261229/agent030_live/real600/convert_devN03v2b.py`），不训练、不改金标。
- 当前 0.3 Studio 真实 HTTP：job `2cd72d0d5b55`，`bootstrap → plan → run → job → result`
  全通，state completed、acceptance true、report_len 2131。
- 通用数据集任务（当前 0.3 代码）：RAGTruth 50 行 `ragtruth_cls` accuracy 0.66 / macro-F1 0.648615；
  `ragtruth_span` char P .040318 / R .955598 / F1 .077372（确定性基线，不是模型能力）。
- 轨迹/验收证据：`docs/P4_EVIDENCE_20261229/`、`docs/P5_EVIDENCE_20261229/`、`docs/P5_SAFETY_MANIFEST_20261229.json`；
  本轮真实产物见 `_mvp_outside/p5_agent030_20261229/`（smoke12、studio_api_smoke、generic_cls、generic_span）。
- 运行产物保留 `run.json`、`predictions.jsonl`、`metrics.json`、`diagnosis.json`、`agent_report.md`、
  `acceptance.json` 和 pipeline state；没有补造数字。

## 6. 冻结引擎恢复结论

正式 RC7-R2.1.1 wheel（SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`）
内三文件为 `175c88a9…` / `9608ff67…` / `70ddf787…`；工作树三文件与 wheel 逐字节一致（LF）。
恢复前 `agent/frozen.py` 的期望值是 0.2 候选 zip 内的 0.5.98 旧值
（`61d46b9…` / `ca270e3…` / `2437189…`），与正式 wheel 矛盾。已按正式 wheel 勘误期望映射，
未修改引擎逻辑、指标、分母、标签或字符坐标；`agent.executor.assert_frozen_engine()` 实测通过。
`AGENT_CANDIDATE_0.2.0rc1.zip` 保留为回滚候选，但其旧引擎不能作为 RC7-R2.1.1 等价证据。
详见 `P5_ENGINE_RESTORE_AUDIT_20261229.md`。

## 7. 判定

- 安全策略、指标 schema、回滚引用、独立测试、冻结引擎：**通过**。
- 真实端到端：当前 0.3 工作树在正式 wheel 引擎上已跑通 g25 12 行 pipeline：
  `eval → diagnose → report → acceptance` 全部 completed，acceptance 1/1；
  Studio HTTP 真实交互 `job 2cd72d0d5b55` completed、acceptance true。
- 不改变六数 40000/40000/14154/5600/3750/EN1·粤0；粤语三态正式合格仍为 0。
