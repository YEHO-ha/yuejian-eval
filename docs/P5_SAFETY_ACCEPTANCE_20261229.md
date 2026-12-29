# P5 安全、指标冻结与回滚验收（0.3，2026-12-29）

## 1. 指标定义冻结

`agent/safety.py` 声明 `METRIC_SPEC_VERSION=0.3.0`，并输出：

- 指标定义 SHA256：`8dc02aefd388548cb071ccd0eeafe317061c7362e046cabbfb1f670e8bceaf75`
- 冻结 engine SHA（产品基线，来源 `agent/frozen.py`）：
  - `yuejian_eval.py` `61d46b9d1979f371c9ea3ff12163a7b3480c98f9d2105d83c8697887d4c61671`
  - `backends.py` `ca270e3ec592efb579366bfc074027bf904efa054073ea1a3bbfb6c4d9d75796`
  - `span_backend.py` `24371897ff9634e634e782d6ed35950f19980b64a54f4930587ee780d7b024e5`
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
- 其他阶段独立测试：P1 14、P2 4、P3 4、P4 5；全仓回归在 P5 收口时统一跑并记录实际总数。
- 合成数据只做功能测试；RAGTruth P2 是真实外部数据，明确 MIT 许可；P5 不把合成夹具当泛化成绩。

## 5. 完整轨迹与证据

- 0.2 真实候选 `AGENT_CANDIDATE_0.2.0rc1.zip`：SHA256 `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`；
  候选包内三个冻结 engine 文件 SHA 与 `agent/frozen.py` 完全一致（已用 zip 内文件重算）。
- 候选包真实 smoke：pipeline `20261229-025333-e415b8cb` completed / exit 0 / acceptance 1/1；
  Studio HTTP smoke job `acd98cf58c68` / pipeline `20261229-025401-fe5e3bc2` completed。
- 轨迹/验收证据：`docs/P4_EVIDENCE_20261229/`、`docs/P5_EVIDENCE_20261229/`、`docs/P5_SAFETY_MANIFEST_20261229.json`。
- 运行产物保留 `run.json`、`predictions.jsonl`、`metrics.json`、`diagnosis.json`、`agent_report.md`、
  `acceptance.json` 和 pipeline state；没有补造数字。

## 6. 当前阻塞（必须如实记录）

当前 `feature/evaluation-agent-0.3.0` 工作树的 `yuejian_eval.py` / `backends.py` / `span_backend.py`
SHA 为后 0.6.0rc1 audit 版本（`175c88a9…` / `9608ff67…` / `70ddf787…`），与
`agent/frozen.py` 的 RC7-R2.1.1 基线不同。`agent.executor.assert_frozen_engine` 会正确拒绝执行：

```
frozen engine mismatch before execution: yuejian_eval.py, backends.py, span_backend.py
```

这不是可以静默跳过的错误。P5 的 0.2 候选包已验证三个冻结 engine SHA 完全一致且 smoke 通过；
若要用当前 0.3 源码执行新任务，必须先（经用户授权）从 RC7-R2.1.1/0.6.0rc1 冻结源恢复 engine，
或建立新的冻结记录并重新计算 SHA。本轮不修改冻结 engine、不伪造执行结果。

## 7. 判定

- 安全策略、指标 schema、回滚引用、独立测试：**通过**。
- 真实端到端执行：0.2 候选包 **通过**；当前 0.3 工作树 **BLOCKED**（engine SHA 不一致），
  待恢复/重新冻结后复跑。
- 不改变六数 40000/40000/14154/5600/3750/EN1·粤0；粤语三态正式合格仍为 0。
