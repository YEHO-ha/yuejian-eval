# P17 验收记录

状态：`P17_CORE_EXPERIENCE_ACCEPTANCE_COMPLETED_WITH_BOUNDARIES`
版本：`1.0.0b5`（P16 `1.0.0b4` 基线保留）
源码/标签：`6dcc87945829a15d06b2bf91d3413b3cde4aa81c` / `p17-1.0.0b5-final`
日期：2027-01-02
原则：真实输入优先；不编造指标；不把夹具、计划、未提交草案或自动截图写成人工验收成功。

## 1. 验收范围

P17 只收敛三个核心工作台：

1. 模型诊断：导入数据集/模型/预测，运行真实评测，查看逐样本诊断。
2. 数据治理：只读扫描、复核队列、分页筛选、原始样本详情、全量导出。
3. AI 可靠性核验：claim/evidence 核验、真实模型优先、规则回退显式标识。

保留 P15/P16 的全部既有页面、接口、插件与历史 wheel；不新增普通页面，不训练，不扩大研究。

## 2. P0 缺陷修复（对应 P16 九张截图）

| ID | P16 截图暴露的问题 | P17 修复 | 证据 |
|---|---|---|---|
| P0-01 | 1600 宽布局在窄屏横向溢出，header 规划器控件抢占宽度 | `.page`/卡片/表格/输入框统一 `min-width:0;max-width:100%`；规划器折叠为 `规划器设置`；工作台状态长 JSON 可断行 | `screenshots/layout_audit.json`：48 项，`overflow_count=0` |
| P0-02 | 数据治理重复问题列表、无分页/筛选、复核队列静默截断 | 概览只显示统计；问题明细统一到分页复核队列；增加状态/问题/关键字筛选、状态统计、全量导出 | `screenshots/03_data_governance_dark.png`、`acceptance.json` 的 `data_governance` |
| P0-03 | 模型诊断只有原始 JSON/表格，没有混淆矩阵、逐类、错误分布、配对净收益 | 增加 macro F1、混淆矩阵、逐类指标、错误分布条、高置信错误、配对修复/退化/净变化；原始 JSON 只进 `details` | `screenshots/05_model_diagnostics_dark.png`、`model_diagnostics` 文本 |
| P0-04 | 预测执行结果整屏 JSON、指标不可读 | 改为「行可评分/acc/macro F1/覆盖率/运行记录」摘要，原始 JSON 折叠 | `screenshots/04_prediction_import_dark.png` |
| P0-05 | claim/粤鉴结果 `[object Object]`、原始 JSON 墙、规则分被误读成置信 | 人类可读依据、限定/冲突/疑点分段；明确 `实际方法`/`模型状态`/`分数类型`；原始 JSON 只进 details | `screenshots/06_claim_check_dark.png`、`06b_yuejian_pipeline_dark.png` |
| P0-06 | 复核队列无法看原文、没有状态、没有操作 | 查看原文、状态徽标、确认/待修复/忽略、状态统计、分页与关键字筛选 | `screenshots/07_data_review_detail_dark.png`、`data_review_detail.has_detail=true` |
| P0-07 | 真实模型无法从 UI 走到 `REAL_MODEL`，别名/路径/标签顺序不清 | 修复登记模型 alias 丢失；UI 选择真实关系模型、标签顺序、能力状态；结果区分 `REAL_MODEL` 与规则回退 | `screenshots/06c_yuejian_real_model_dark.png`、`real_model_gui.real=true` |
| P0-08 | 图表/卡片出现 `${max}` 等占位符 | 混淆矩阵最大值文本修正；所有图表从真实 diagnostics 字段生成 | `05_model_diagnostics_dark.png`、P17 回归测试 |
| P0-09 | P16 文档把 s17/s29 方向写成「s17 独对 57、s29 独对 63」 | 统一到 s17→s29：修复 57、退化 63、净 -6；s17 独对 63、s29 独对 57 | `docs/P16_CORE_ACCEPTANCE_20270101/ERRATA_20270102.md` |

## 3. 真实模型 GUI 循环（核心验收）

- 构建并安装 `dist_p17/yuejian_eval-1.0.0b5-py3-none-any.whl`（1,297,128 B，SHA256 `2c6ecb0a23faafaeb2e3b2b868fe3a5bf95b3165551bf5d0da2c9ec077ac5cf2`）。
- Linux 远端 Python 3.10，`PYTHONPATH=/tmp/p17_pkg:/data/audio/yehaochuan/v84libs:/data/audio/yehaochuan/v84libs51`，`CUDA_VISIBLE_DEVICES=4`，启动真实 `agent.studio_server --port 8879 --no-open`。
- 在真实 Chrome 中登记模型 `g25s4500_s17`，目录 `/data/audio/yehaochuan/v84work/g25s4500_s17`，任务 `relation_eval`，标签顺序 `supports,refutes,insufficient`。
- 点击「用真实模型核验」后，结果实际返回：
  - `verdict=insufficient`
  - `actual_method=REAL_NLI_MODEL`
  - `model_status=REAL_MODEL`
  - `score_type=RAW_MODEL_SCORE_UNCALIBRATED`
  - `scores={supports:0.2997, refutes:0.0346, insufficient:0.6658}`（真实运行时的原始分）
- 逐阶段表显示：声明抽取/限定分析/证据选择/字符疑点定位为规则方法；三态核验为 `REAL_NLI_MODEL / REAL_MODEL`。
- 证据：`screenshots/acceptance.json` 的 `real_model_gui`，`real=true`；`screenshots/06c_yuejian_real_model_dark.png`。

## 4. 真实数据与统计

- 数据：`docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl`，2,800 行；SHA256 `36bbdd37a7cf7fd4df1e1755e5c784344166e5927648970908d9a2b4a730db9c`。
- 真实预测：`s17_dev2_pos.jsonl`、`s29_dev2_pos.jsonl`，均 2,800 行，coverage 100%；导入后 `valid_scored_rows=2800`。
- s17：acc `0.844286`、macro F1 `0.817211`；s29：acc `0.842143`、macro F1 `0.815505`。
- 配对方向固定 `s17→s29`：修复 `57`、退化 `63`、净变化 `-6`；s17 独对 `63`、s29 独对 `57`；McNemar p `0.6482600518`。
- 结论边界：这是同配方不同 seed 的稳定性基线，不是架构优劣；不把 -0.21pp 解释为真实能力下降。

## 5. 自动化与安装包

- 全量测试：`1442 tests OK (skipped=1)`（P17 新增回归覆盖混淆矩阵/宏 F1/错误分布、复核筛选/状态统计、只读源/扫描覆盖、probs 预测对齐、模型 alias）。
- Windows：隔离 `_p17_venv` 安装 wheel，启动真实 Studio；`windows_walkthrough/acceptance.json` 9 张截图、48 项布局审计、0 溢出。
- Linux：远端安装 wheel 并启动真实 Studio；`screenshots/` 10 张截图（含真实模型）48 项布局审计、0 溢出。
- 真实 Chrome：CDP 驱动，真实文件上传、真实 API、真实模型推理；不是静态 HTML 截图。
- 视觉：本模型无图输入，`read_image` 不可用；像素审计仅验证非空/非全黑白屏。最终状态 `VISUAL_DEFECTS_FIXED_PENDING_USER_CONFIRMATION`，需用户开图确认。

## 6. 总体验收判定

`P17_CORE_EXPERIENCE_ACCEPTANCE_COMPLETED_WITH_BOUNDARIES`

三个核心工作台已形成真实数据→真实预测→真实模型→诊断/治理/核验的可操作闭环；P0 视觉/交互缺陷有真实 Chrome 证据；真实模型 GUI 循环真实返回 `REAL_MODEL`；数据方向与哈希一致。未完成项保留边界：人工视觉逐张确认、自然粤语人工 gold、真人试用、公开发布授权。
