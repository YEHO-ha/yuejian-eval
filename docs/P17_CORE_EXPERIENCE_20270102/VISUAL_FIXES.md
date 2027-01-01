# P17 视觉与交互修复记录

本文件只记录 P16 九张真实截图暴露、P17 已修复的 P0 缺陷。不是人工视觉验收；逐张开图确认仍待用户完成。

## 修复前（P16）

- 页面宽度在 1280–1920 之间出现横向溢出；header 的规划器控件把主内容挤窄。
- 数据治理与复核队列各渲染一份问题列表，用户不知道哪份完整；没有分页/筛选/状态统计。
- 模型诊断只有 KPI 和文本，缺少混淆矩阵、逐类指标、错误分布、配对净收益和可点击样本详情。
- 预测执行把整段 metrics JSON 显示在状态行，无法一眼读出有效行/覆盖率/acc。
- claim/粤鉴结果出现 `[object Object]`、`${max}` 字面量或原始 JSON 墙。
- 复核队列没有查看原文、没有状态动作、没有分页。
- 真实模型从 UI 无法完成从登记到 `REAL_MODEL` 的闭环；登记模型返回 alias 为空。
- P16 文档 s17/s29 配对方向写反。

## 修复后（P17 真实 Chrome）

| 页面 | 修复观察点 | 证据 |
|---|---|---|
| 首页 | 三核心入口、14 页保留、header 规划器折叠 | `screenshots/01_home_dark.png` |
| 数据导入 | 真实 dev2 2,800 行、SHA 前缀、只读源 | `02_dataset_import_dark.png` |
| 数据治理 | 总行数 2,800、问题总数 2,322、quick 覆盖 85.61%、近重复 186、未覆盖 403；概览+分页队列 | `03_data_governance_dark.png` |
| 预测导入 | 人类可读摘要：`2800/2800 行可评分 · acc 84.21% · macro F1 0.8155 · 覆盖 100%`；原始 JSON 折叠 | `04_prediction_import_dark.png` |
| 模型诊断 | s17 84.43%/0.8172、s29 84.21%/0.8155；混淆矩阵、逐类、错误分布、配对净收益 | `05_model_diagnostics_dark.png` |
| 错误样本 | 点击错误行显示 claim/evidence 原文、gold、两 seed 预测、原始 JSON 折叠 | `05b_error_sample_dark.png` |
| 单条核验 | claim 结果、实际方法、分数类型、依据分段、疑点 | `06_claim_check_dark.png` |
| 粤鉴规则回退 | `RULE_HEURISTIC / NOT_PROVIDED / HEURISTIC_UNCALIBRATED`，不伪装真实模型 | `06b_yuejian_pipeline_dark.png` |
| 模型登记 | 真实 `g25s4500_s17` 已登记、任务 `relation_eval`、别名/路径可见 | `06a_model_register_dark.png` |
| 粤鉴真实模型 | `REAL_NLI_MODEL / REAL_MODEL / RAW_MODEL_SCORE_UNCALIBRATED`，原始分数与逐阶段方法 | `06c_yuejian_real_model_dark.png` |
| 复核详情 | 原始样本 claim/evidence/gold/行号可见 | `07_data_review_detail_dark.png` |
| 复核全量导出 | 2,322 项完整导出，显示返回路径 | `07b_data_review_export_dark.png` |
| 可靠性报告 | 运行记录/模型/版本/dataset_sha256/answer_level 显示 | `09_reliability_report_dark.png` |
| 可靠性报告导出 | 生成 JSON 报告并显示路径与 run_id | `09b_reliability_report_export_dark.png` |
| light theme | 真实浅色首页，平均亮度 244.72 | `08_home_light.png` |

## 自动布局审计

`screenshots/layout_audit.json`：6 个核心页 × 4 个宽度（1280/1440/1600/1920）× dark/light = 48 项；`overflow_count=0`。该项只证明没有横向滚动溢出，不证明文字不截断或视觉美观。

## 仍需人工确认

- 本模型无图像输入能力，`read_image` 返回不支持；不能声称逐张视觉通过。
- 请用户按 `VISUAL_FIXES.md` 与 `screenshots/` 逐张确认：文字截断、遮挡、表格可读性、按钮反馈、light/dark 一致性、真实模型输出是否清楚。
- 最终状态：`VISUAL_DEFECTS_FIXED_PENDING_USER_CONFIRMATION`。
