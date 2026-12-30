# P10 · Evaluation Agent 0.7.0 (2026-12-30)

本目录记录 Evaluation Agent 0.7 的外部泛化验收与产品质量收敛。核心原则：**只用真实数据、真实模型和真实指标；缺资源就登记 BLOCKED，不用合成数据冒充。**

## 任务状态

| 任务 | 状态 | 证据 |
|---|---|---|
| P10-01 私有归档同步 | PASS | `P10_01_SYNC.json` |
| P10-02 Auto/规则规划 + 40 条冻结 holdout | PASS | `P10_02_HOLDOUT_RULE.json`、`P10_02_HOLDOUT_QWEN4B.json`、`P10_02_HOLDOUT_QWEN8B.json`、`P10_02_HOLDOUT_AUTO.json`、`P10_02_AUTO_DIAGNOSIS.json` |
| P10-03 真实外部 NLP 案例 | PASS（AG News/MNLI/XNLI 资源审计为 BLOCKED） | `P10_03_NLP.json`、`P10_03_RESOURCE_AUDIT.json`、`p10_nlp/` |
| P10-04 真实 MVTec AD 图像异常检测 | PASS | `P10_04_IMAGE_ANOMALY.json`、`P10_04_REAL_DATA_AUDIT.md`、`p10_image/` |
| P10-05 3DMatch 点云配准指标契约 | BLOCKED（真实点云缺失；插件契约 PASS） | `P10_05_POINTCLOUD.json`、`P10_05_DATA_AUDIT.md`、`P10_05_INTAKE_CONTRACT.md` |
| P10-06 14 页 Studio + 双语教程/模板/错误帮助 | PASS | `P10_06_UX.json`、`P10_06_FIRST_USE_SMOKE.json`、`USER_TUTORIAL_*.md`、`PLUGIN_TUTORIAL_*.md`、`templates/` |
| P10-07 0.7.0rc1 wheel + 清洁安装 + 真实流程 | 见 `P10_07_INSTALL.json` | wheel、`P10_07_INSTALL.json` |

## P10-02 说明

40 条冻结挑战集 SHA256 `8c91ef033756a24d155de7d4e574133ef599bcbc98a144cd6ba258e465cf51ec`。规则规划 40/40（简单 1.0、复杂 1.0、LLM 调用 0）；精确 Qwen3.5-4B 40 题 0.95（4 个本地 4-bit 常驻服务分片并行，按行合并）；Auto 1.0（无可用 LLM 时全部确定性 rule_fallback；简单题 LLM 调用 0）。Qwen3-8B 的真实低分 `0.25` 也保留，未隐藏。P9 Auto 的 2 条 compare 误路由（`P9D13`/`P9D14`）已在 `P10_02_AUTO_DIAGNOSIS.json` 逐条归因；P10 还修复了 `F_data_quality` 因“字段/缺失”字样误调 LLM 的问题。

## P10-03 说明

- 普通文本分类：HateXplain 600 行，mDeBERTa zero-shot（未微调），accuracy `0.356667`、macro-F1 `0.315244`；低分如实报告，不声称模型优越。
- NLI：ANLI 300 行，accuracy `0.686667`、macro-F1 `0.682737`。
- RAGTruth：分类 accuracy/macro-F1 `0.92`，字符跨度 F1 `0.64265`（P9 真实外部预测）。
- ToxicSpans：字符跨度 F1 `0.444904`（P9 真实外部预测）。
- AG News、MNLI/XNLI：本地无数据缓存，Hugging Face HTTP 探测在 TCP 连接后被重置，许可证未核实；`P10_03_RESOURCE_AUDIT.json` 记录本次实际检查，明确 BLOCKED，未用替代数据冒充。

## P10-04 说明

使用真实 MVTec AD 测试图片、真实 ground-truth mask、已有 DTSNet checkpoint，无训练。Bottle 83 张：image AUROC `0.999206`、pixel AUROC `0.987902`；Carpet 117 张：image AUROC `1.0`、pixel AUROC `0.992716`。与 DTSNet 自身 `last_metrics.json` 的 AUROC 差值分别为 `6.35e-06` / `1.82e-06` 和 `0` / `1.57e-05`。热力图、overlay、mask 全部来自真实推理。

## P10-05 说明

实现 inlier ratio、feature matching recall、registration recall、rotation/translation error 的指标契约，并有合成小数组的**契约测试**；真实 3DMatch `.pth` 点云缺失，因此真实泛化状态为 `BLOCKED`，不以合成数据替代。

## P10-06 说明

保留 14 个 Studio 页面（不新增页面）。新增中英用户教程、中英插件教程、文本分类/NLI/图像异常/点云配准四类模板，以及 `MISSING_LABEL`、`NO_MASK`、`MODEL_TASK_MISMATCH`、`PATH_OUTSIDE_ALLOWED_ROOTS`、`BLOCKED_REAL_DATA` 五类错误帮助。

## P10-07 说明

版本 `0.7.0rc1` / Agent `0.7.0`；最终 wheel SHA256 `5f04e89b5a6073bac74016e00d545df81d95acde72aa288a52f3c909dfa99a0e`（1,176,499 bytes），清洁 venv 安装、`verify_install.py` 全步骤 `ok=true`；安装后用 wheel 内 `agent.generic_eval` 跑真实外部预测评测（600 行，accuracy `0.356667`）。人工试用因无真实参与者保持 `BLOCKED`。

## 边界

RC7 冻结引擎三文件字节不变；本阶段没有大训练、没有未授权 GPU、没有编造结果；P10 内部历史只进私有归档，不推公开源码仓。
