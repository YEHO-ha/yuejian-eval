# P16 验收记录

状态：`PASS_WITH_BOUNDARIES`
版本：`1.0.0b4`
日期：2027-01-01
原则：真实输入优先；不编造指标；不把夹具/计划/未提交草案写成验收成功。

## P16-01 同步 P15 完整源码、候选轮子与证据

- P15 源码 `83f72aec` 已推到软件仓两个私有远端；wheel 同步后 `96bd112a`。
- 远端 tag readback：`p15-1.0.0b3-final -> 83f72aec`、`p15-1.0.0b3-synced -> 96bd112a`。
- 独立私有克隆回读 HEAD `96bd112a`；wheel blob `1,291,301` B；SHA256 `fdcdb174c36ac097b5a8db7e45e7471d7db47c53c4eda3cfba8184317afce887`。
- P13/P14 目录与轮子保持字节不变；P15 历史未覆盖。
- 证据见 `SYNC_EVIDENCE.json`；交接仓已记录 P16-01 块。

## P16-02 真实粤鉴AI深度案例

- 真实数据：`docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl`，2,800 行；锁定 dev2。
- 真实检查点：`g25s4500_s17`、`g25s4500_s29`，同一训练配方不同 seed。
- s17：accuracy `0.844286`，macro F1 `0.817211`，coverage `1.0`，missing `0`。
- s29：accuracy `0.842143`，macro F1 `0.815505`，coverage `1.0`，missing `0`。
- 配对方向固定为 `s17 → s29`：修复（s29 对且 s17 错）`57`、退化（s17 对且 s29 错）`63`、净变化 `-6`；等价地 s17 独对 `63`、s29 独对 `57`。McNemar p `0.6482600518`；结论是 seed 内波动，不是架构优劣。见 `ERRATA_20270102.md`。
- 真实 g25 live smoke：20 条全部 `REAL_NLI_MODEL`，20/20 实际方法正确，无静默回退；小样本 acc `0.75`。
- 数据治理：关系池 17,558 行、缺 id `0`、重复 id `0`、近重复组 `1,929`；40k quick 40,000 行、缺 id `0`、扫描覆盖 `0.33335`。
- claim-level：真实模型 acc `0.878261` / macro F1 `0.860283`；规则基线 acc `0.473913` / macro F1 `0.316874`；分数明确为未校准原始模型分。
- 字符 span：真实 span 模型 870 行，char P `0.679` / R `1.0` / F1 `0.8088`。
- 复核样本：`evidence/yuejian/review_samples.jsonl`（当前页 100 条样本；关系池复核队列 total `9,036`）。
- 详见 `REAL_YUEJIAN_CASE.md`。

## P16-03 外部独立案例

- 外部数据：RAGTruth 公开英文测试集，确定性 200 行；排除 P13 已用的 50 个 id；字段映射和源 SHA256 记录在 `evidence/external/manifest.json`。
- 真实导入：`/api/agent/imports/dataset` 与 `/api/agent/imports/predictions`，dataset 200 行；两个 prediction 导入 coverage `1.0`、alignment `OK`。
- factcg：acc `0.78`，macro F1 `0.662525`，hallucinated class F1 `0.463415`。
- lettuce_v2_mmbert：acc `0.75`，macro F1 `0.629684`，hallucinated class F1 `0.418605`。
- 数据诊断：200 行，复核问题 `40`，导出 reviews `40` 条。
- 报告：`/api/agent/reliability` 返回 answer_level / character_level / claim_level / error_taxonomy / robustness / limitations；导出 `external_reliability.json`。
- 外部数据不是粤鉴内部别名/格式/服务器路径；满足独立泛化案例要求。
- 详见 `REAL_EXTERNAL_CASE.md`。

## P16-04 持出正确性独立复核

- `correctness_holdout.json`：`11/11 PASS`。
- 覆盖：重复 id、缺失预测、乱序稳定对齐、非法 gold/预测、缺数字不得 refute、高词汇重合实体不一致不得 support、heuristic 不得称概率、模型失败显式回退、非法字符坐标、quick 不得冒充 deep、外部 200 行对齐。
- 发现并修复 3 个**实际缺陷**（b3 → b4）：
  1. `data_diagnostics` 对 `uid/row_id/sample_id` 数据集把每行报成 `missing_id`；
  2. `classification_metrics_v3` 对不在声明标签空间的 gold 仍按有效行计分；
  3. `claim_semantics` 对 `A公司` vs `B公司` 同数字模板按词汇重合判 supports。
- 修复后新增 `test_p16_regressions.py`；全量 `1437 tests OK (skipped=1)`。
- 未做任何训练；持出外部 200 行没有参与修复规则设计。

## P16-05 安装包真实 Chrome 体验

- 使用安装后的 b4 wheel 启动真实 Studio；真实 Chrome CDP 自动走 8 个流程/9 张截图：
  `home`、`dataset_import`、`data_governance`、`prediction_imports`、`model_diagnostics`、`claim_check`、`yuejian_pipeline`、`review_queue`，另含 light theme。
- 页面规模：14 pages / 4 个主导航入口 / 8 个表格 / 反馈消息 7 个；字体 body `14px`；dark/light 对比度均高于 WCAG AA（最低 dark 8.81，light 5.93）。
- 像素审计 `visual_audit.json` 9/9 张通过非空、非全黑白屏检查。
- 本模型没有图像输入能力，`read_image` 返回模型不支持；因此逐张开图人工视觉复核为 `VISUAL_REVIEW_BLOCKED_NO_VISION`，`HUMAN_REVIEW_REQUIRED`。自动化像素审计不能替代人工视觉验收。
- 详见 `UX_AUDIT.md`。

## P16-06 冻结、文档、许可与回滚

- 只因为实际缺陷修复而生成 `1.0.0b4`；不因版本号重建包。
- b4 wheel 已离线安装并跑通 API/Chrome；P13/P14/P15 轮子原样保留。
- 交付文档：核心功能说明、教程、插件教程、已知限制、数据许可、包内许可审计、安全报告、回滚说明、版本 hash 台账。
- 公开发布：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`；人工试用：`BLOCKED_NO_REAL_PARTICIPANT`。
- 未新增普通功能，未扩大研究，未反向重训，未未授权训练。

## 总体验收判定

`P16_CORE_BETA_ACCEPTANCE_COMPLETED_WITH_BOUNDARIES`：三个核心工作台形成真实科研闭环；外部独立案例可导入、评测、诊断、导出；正确性持出复核通过并修复 3 个实际缺陷。P16-05 的人工视觉逐张复核仍受本模型无视觉能力限制，需人工确认；自然粤语人工 gold 与公开 release 仍未完成。
