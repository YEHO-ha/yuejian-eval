# P17 证据一致性

## 1. 版本与 wheel

| 项目 | 值 |
|---|---|
| 候选版本 | `1.0.0b5` |
| wheel | `dist_p17/yuejian_eval-1.0.0b5-py3-none-any.whl` |
| 大小 | `1,297,128` B |
| SHA256 | `2c6ecb0a23faafaeb2e3b2b868fe3a5bf95b3165551bf5d0da2c9ec077ac5cf2` |
| 全量测试 | `1442 tests OK (skipped=1)` |
| P16 基线 wheel | `dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`，`1,291,776` B，`9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`（保留不动） |

## 2. 真实数据

| 项目 | 值 |
|---|---|
| 数据 | `docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl` |
| 行数 | `2,800` |
| SHA256 | `36bbdd37a7cf7fd4df1e1755e5c784344166e5927648970908d9a2b4a730db9c` |
| 真实预测 | `s17_dev2_pos.jsonl`、`s29_dev2_pos.jsonl`；均 2,800 行，coverage 100% |
| s17 | acc `0.844286` / macro F1 `0.817211` |
| s29 | acc `0.842143` / macro F1 `0.815505` |
| 方向 | s17→s29：修复 57、退化 63、净 -6；s17 独对 63、s29 独对 57 |

## 3. P17 实机证据

| 证据 | 路径 | 关键结果 |
|---|---|---|
| 真实 Linux 安装包 + 真实模型 Chrome 走查 | `screenshots/acceptance.json` | `status=COMPLETED`；10 张截图；`real_model_gui.real=true`；48 项布局审计 0 溢出 |
| P17 布局审计 | `screenshots/layout_audit.json` | `overflow_count=0` |
| P17 像素审计 | `screenshots/visual_audit.json` | 10/10 非空；light 平均亮度 244.82；不是人工视觉验收 |
| Windows 隔离 venv 走查 | `windows_walkthrough/acceptance.json` | 9 张截图；48 项布局审计 0 溢出 |
| P16 勘误 | `../P16_CORE_ACCEPTANCE_20270101/ERRATA_20270102.md` | 方向文字修正，原始指标文件未改 |

## 4. 口径检查

- `model_diagnostics` 的 s17/s29 指标和 P16 `model_metrics.json` 一致（0.844286 / 0.817211；0.842143 / 0.815505）。
- 真实模型 UI 结果与直接 API `POST /api/agent/yuejian/run` 一致：`REAL_NLI_MODEL`、`REAL_MODEL`、原始分数 0.2997 / 0.0346 / 0.6658。
- 数据治理 2,322 问题是完整统计，分页队列只是显示形态；导出走全量队列。
- 未把 `CONFLICT_SIGNAL`/规则疑点称为标签错误；它们是复核候选。
- 未把单 seed 差异、启发式分数或自动截图写成能力结论。
