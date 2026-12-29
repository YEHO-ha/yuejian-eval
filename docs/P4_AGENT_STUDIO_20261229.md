# P4 完善既有 Agent Studio（0.3，2026-12-29）

## 1. 结论

不推倒既有 `agent/studio_server.py` + `agent/studio_ui.py`，在原有真实后端之上补齐 0.3 的
配置可见性、完整计划审阅、错误分析、失败/取消状态和 0.3 版本标识。没有把前端改造成静态 mock，
也没有在 JS 里重算评测指标。

## 2. 真实后端能力

| 用户动作 | 后端路径 | 真实性 |
|---|---|---|
| 输入自然语言任务 | `POST /api/agent/plan` → `plan_task` | 规则或（已授权）LLM planner；无后端时明确 rule fallback |
| 选择模型/数据 | `GET /api/agent/bootstrap` | 返回本地配置的模型 alias/path/task/family/authorization 与 dataset alias/path |
| 审阅计划 | 计划中的 `steps[]` 字段 | 每步显示 tool、params、permissions、budget、acceptance、depends_on |
| 勾选批准 | UI 复选框 + `POST /api/agent/run` | 服务端再次 `validate_plan`，拒绝非法工具/权限/空步骤 |
| 实时进度 | `GET /api/agent/job?id=` 轮询 `pipeline_state.json` | 真实步骤状态、attempt、error；非静态进度条 |
| 错误分析 | `GET /api/agent/result` 的 `diagnosis/errors` | 来自真实 `diagnosis.json` 的错误样本 |
| 恢复 | `POST /api/agent/resume` | 真实 `run_pipeline(..., resume=True)` |
| 报告导出 | `GET /api/agent/export?format=md|json` | 导出当前 run 的真实 `agent_report.md` / 结果 JSON |
| 历史 | `GET /api/agent/history` | 扫描 `runs_root/*/pipeline_state.json`，读取真实状态与指标 |

## 3. 0.3 修改

- `_bootstrap` 版本改为 `0.3.0`，增加 `path`、`labels`、`max_length`、`capabilities`；
  前端选择模型后显示本地路径/任务/授权状态。
- `_plan` 支持 task=`data_quality`，支持 `max_length`/`device`/`labels` 覆盖；`_start_run` 先
  `validate_plan`，拒绝空步骤/非 allow-list 工具/越权权限。
- 计划审阅从步骤 chip 扩展为表格：tool、params、permissions、budget、acceptance 全部可见。
- 结果区增加 `failure`（failed/cancelled/budget_exhausted/paused）和 `errors` 前 20 条真实错误样本；
  空结果/读取失败/加载中/取消均有明确文案，不补造指标。
- 历史记录读取真实 state 状态，而不是一律显示 completed。
- 统一深/浅色主题仍使用同一套 CSS 变量；主题选择持久化到 localStorage。

## 4. 测试与证据

- `python -m unittest test_agent_studio` → **5 tests OK**：UI 交互元素（含 0.3 计划表格/错误分析）、
  bootstrap 0.3 能力与模型路径、plan、data_quality 选择数据集、history、空步骤计划拒绝。
- 0.2 真实 HTTP smoke（既有，未修改引擎）：job `acd98cf58c68`，pipeline
  `20261229-025401-fe5e3bc2`，`/bootstrap → /plan → /run → /job → /result` 全链路 completed，
  acceptance true；证据 `P4_STUDIO_API_SMOKE_20261229.json`、`P4_STUDIO_API_SMOKE_PIPELINE.json`、
  `P4_STUDIO_API_SMOKE_ACCEPTANCE.json`、`P4_STUDIO_API_SMOKE_REPORT.md`。
- **0.3 真实 HTTP smoke**：在正式 RC7-R2.1.1 引擎上运行 job `2cd72d0d5b55`，真实
  `bootstrap → plan → run → job → result` 全通，state completed、acceptance true、report_len 2131；
  证据在 `P5_EVIDENCE_20261229/agent030_live/studio_api_smoke/`。这补上了 P4 早期只有 0.2
  HTTP smoke、0.3 仅单测的缺口；0.3 UI 交互仍不改变冻结 engine。

## 5. 边界

- Studio 只绑定 `127.0.0.1`；模型/数据来自本地 Git 忽略配置。
- LLM planner 无真实授权后端时显示 rule fallback，不拿 mock 充当真实 LLM。
- 不训练、不删除数据、不自动发布；导出只含当前运行的真实产物。
