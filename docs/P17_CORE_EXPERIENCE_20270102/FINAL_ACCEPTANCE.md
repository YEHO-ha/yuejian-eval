# P17 最终验收约束与四项门禁

状态：`BETA_CANDIDATE_READY_FOR_USER_REVIEW`
版本：`1.0.0b5`
日期：2027-01-02
原则：**工程测试、视觉复核、真实模型调用、人工试用分别记录，不合并为一个 PASS。**

## 1. 七个 P0 问题（全部修复，真实 Chrome 证据）

| 编号 | 问题 | 修复证据 |
|---|---|---|
| P0-1 | 1280/1440/1600/1920 横向溢出、header 拥挤 | `screenshots/layout_audit.json` 48 项，`overflow_count=0`；`01_home_dark.png` |
| P0-2 | 数据治理重复列表、无分页/筛选 | `03_data_governance_dark.png`；复核队列 2,322 项分页筛选 |
| P0-3 | 模型诊断缺少图表/样本解释 | `05_model_diagnostics_dark.png` + `05b_error_sample_dark.png`（混淆矩阵、逐类、错误分布、claim/evidence 原文） |
| P0-4 | 预测执行整屏 JSON | `04_prediction_import_dark.png`：人类摘要 + 折叠原始 JSON |
| P0-5 | `[object Object]` / JSON 墙 | `06_claim_check_dark.png`、`06b_yuejian_pipeline_dark.png`；`object_object=false`、`json_wall=false` |
| P0-6 | 复核无原文/状态/导出 | `07_data_review_detail_dark.png` + `07b_data_review_export_dark.png`：2,322 项全量导出，路径见 acceptance |
| P0-7 | 真实模型 UI 无法闭环 | `06a_model_register_dark.png` + `06c_yuejian_real_model_dark.png`：登记/选择/核验返回 `REAL_NLI_MODEL / REAL_MODEL` |

另：P0-8 修正 `${max}` 占位符（`05_model_diagnostics_dark.png`）；P0-9 修正 P16 s17/s29 文字方向（`../P16_CORE_ACCEPTANCE_20270101/ERRATA_20270102.md`）。

## 2. 指标与标签一致性（A）

- 模型真实权重：`g25s4500_s17/model.safetensors`，1,115,271,284 B，SHA256 `8128f0827416b46f82785817c590524b85904d2c7324fe500b0b4f5e81fcae55`。
- 训练脚本 `train_g25s.py` 定义 `POS = ['supports','refutes','insufficient']`；评测器规范顺序同为这三类；UI 显式传该顺序。
- `config.json` 的 `id2label` 是基座继承的 `entailment/neutral/contradiction`，不能当训练顺序使用；已记录映射说明：[model_label_audit.json](evidence/model_label_audit.json)。
- 独立重算（不调用项目 metric 代码）：s17 `0.844286 / 0.817211`、s29 `0.842143 / 0.815505`，全部匹配：[independent_recompute.json](evidence/independent_recompute.json)。
- 运行记录保存 `app_version=1.0.0b5`、`dataset_alias`、`prediction_alias`、`label_order`、`label_order_source`、`dataset_sha256`：[runs_s17/run.json](evidence/runs_s17/run.json)、[runs_s29/run.json](evidence/runs_s29/run.json)。
- P16 配对方向：s17→s29 修复 57、退化 63、净 -6；s17 独对 63、s29 独对 57；p `0.6482600518`。

## 3. 三项独立工作台（B + C）

1. **模型诊断**：真实 dev2 导入 → 外部 s17/s29 预测导入 → 2,800 行对照 → 混淆矩阵、逐类、错误分布、错误样本 claim/evidence 原文。
2. **数据治理**：2,800 行只读扫描（quick 85.61% 覆盖、186 近重复、403 未覆盖）→ 2,322 项复核队列分页/筛选/看原文 → 全量导出 2,322 项（SHA256 `a2e0ad42da5b11bdbed39b65d02110b53b38d30f2a5d156d5ef376431ca5f9a8`）。
3. **AI 可靠性核验**：真实模型 GUI 核验返回 `REAL_NLI_MODEL / REAL_MODEL / RAW_MODEL_SCORE_UNCALIBRATED`；可靠性报告已生成并保存：[reliability_report.json](evidence/reliability_report.json)；报告含 `run_id`、`app_version`、`model`、`dataset`、`dataset_sha256`、`label_order`。

真实 Chrome 操作记录：[screenshots/acceptance.json](screenshots/acceptance.json)（14 个业务/审计步骤，15 张截图，48 项布局审计，0 溢出）。Windows 隔离 venv 走查：[windows_walkthrough/acceptance.json](windows_walkthrough/acceptance.json)（13 张截图，48 项布局审计，0 溢出；无本地 GPU 所以真实模型步骤明确 `BLOCKED_REAL_MODEL_NOT_PROVIDED`）。

## 4. 四项门禁（分别记录）

| 门禁 | 状态 | 证据 |
|---|---|---|
| 工程测试 | **PASS** | `1442 tests OK (skipped=1)`；最终 wheel 安装/启动；真实 API 与 Chrome 操作 |
| 视觉复核 | **AUTOMATED_LAYOUT_PASS，HUMAN_PENDING** | 15 张真实截图、48 项布局检查 0 溢出、无 `[object Object]`/JSON 墙；本模型无图输入能力，**不能宣称逐张视觉 PASS**，状态 `VISUAL_DEFECTS_FIXED_PENDING_USER_CONFIRMATION` |
| 真实模型调用 | **PASS** | `REAL_NLI_MODEL / REAL_MODEL / RAW_MODEL_SCORE_UNCALIBRATED`；原始分 supports .2997/refutes .0346/insufficient .6658 |
| 人工试用 | **BLOCKED_NO_REAL_PARTICIPANT** | 没有真人 participant 记录；不把自动截图/规则/夹具当人工试用 |

## 5. 总体判定

`BETA_CANDIDATE_READY_FOR_USER_REVIEW`，**不是正式用户验收完成**。可交用户做逐张视觉确认和真人试用；未经用户确认不公开 `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
