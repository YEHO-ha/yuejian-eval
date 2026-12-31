# P15 核心功能专精 · 1.0.0b3

本目录记录 `1.0.0b2`（P14）之后的 P15 核心功能专精、评估正确性、真实数据治理深度与 UI 整改。软件仍是私有 Beta 候选；公开发布等待用户明确确认，人工试用保持 `BLOCKED_NO_REAL_PARTICIPANT`。

## 交付概览

- 版本：package/Agent `1.0.0b3`；冻结引擎 `0.6.0rc1`（字节未改）。
- 候选 wheel：`dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl`，`1,291,301` B，SHA256 `fb3a610d6445f83656fcec56aacefaea5364e49ec6edf18d467e0f547cf77dcc`。
- 回滚基线：P11 / P13 `1.0.0b1` / P14 `1.0.0b2` wheel 与 SHA256 保留；P14 历史文档、历史运行结果不改。
- 功能台账：`202` 个 agent/tools 模块（core 33 / professional 49 / foundation 57 / experimental 63），audit.ok=true。
- 全量测试：`1434 passed`（`skipped=1`），新增 P15 测试 25 个。
- 真实 Chrome：9 张截图 + `screenshots/acceptance.json`，核心步骤全部 `COMPLETED`；dark/light 对比度自动检测与像素亮度审计见 `screenshots/visual_audit.json`。
- Windows/Linux：安装 P15 wheel 后 HTTP/API 各 11 步全部 `COMPLETED`，见 `http_check_windows.json`、`http_check_linux.json`。

## 三项核心验收

### 1. 评估正确性（P15-01）

- 稳定行键：`_row_key` / `_row_index` / `_occurrence`，重复 ID 不再被字典覆盖。
- `alignment_status` 明确 `OK` / `DUPLICATE_ID_AMBIGUOUS` / `DUPLICATE_ID_EXPLICIT_KEY`；重复 ID 或 gold 冲突时 `trustworthy_pairing=false`，配对结论抑制。
- 指标同时报告 `dataset_total_rows`、`valid_scored_rows`、`coverage`、`accuracy_valid`、`accuracy_full_as_wrong`，缺预测不再被静默省略。

### 2. Claim 核验语义（P15-02）

- 数值不在证据中 **不再等于反驳**；返回 `insufficient` / `pending`，原因码 `NUMBER_NOT_IN_EVIDENCE`。
- 高词面重叠 **不再等于支持**；主体、事件、指标、时间、地点、单位、统计范围、限定词分开比较。
- 规则分标注 `HEURISTIC_UNCALIBRATED`，不叫“校准置信”；模型失败时 `actual_method=RULE_HEURISTIC_FALLBACK`，模型真实运行才是 `REAL_NLI_MODEL`。
- 逐层输出 `actual_claim_level`、`layer_methods`；缺失层为 `NOT_PROVIDED`。

### 3. 粤鉴AI 真实模型与专项插件（P15-03）

- `agent/yuejian_config.py`、`agent/yuejian_pipeline.py`：五阶段可选配置（claim_extractor / qualifier / evidence_selector / relation_verifier / doubt_localizer）。
- 关系模型必须显式 `label_order`；g25 检查点名义 `id2label=entailment/neutral/contradiction`，实际训练位置顺序是 `[supports, refutes, insufficient]`，插件不猜。
- 可靠性评测页可直接从已登记模型中选择真实关系模型运行；结果卡显示 `actual_method`、`model_status`、raw 分数类型与逐阶段实际方法；未选模型或模型失败时明确显示规则回退及原因。
- 状态接口 `/api/agent/yuejian/status` 与运行/比较接口；每个阶段返回 `status`、`actual_method`、`version`、模型 SHA256（可用时）或 `NOT_PROVIDED`。

### 4. 数据治理深度（P15-04）

- `quick` 有界扫描与 `deep` MinHash/LSH 扫描；如实报告 `eligible_rows`、`sampled_rows`、`skipped_rows`、`candidate_pairs_generated/compared`、`coverage`、`uncovered_reason`。
- 40k 真实数据：quick `5.15s`，抽样 13,334/40,000（33.34%，`max_rows`），1077 个完整问题项；deep `140.48s`，40,000/40,000（100%），29,229 对候选比较，0 个 ≥0.9 近似组。
- 关系池 17,558 行：quick 15,115 可扫描（86.08%；2,443 行因文本过短显式排除），1,929 个近似组，candidate_pairs 34,816。
- 复核队列 `total` 完整统计、分页、`row_indexes` / `original_ids` / `occurrences` / `stable_record_ids` / `locator`，可回读原始样本；原始文件 SHA 前后一致。

## 真实验收结果

| 项目 | 数据 | 结果 |
|---|---|---|
| 模型诊断 s17 | dev2 2,800 | acc .844286，macro F1 .817211，coverage 1.0 |
| 模型诊断 s29 | dev2 2,800 | acc .842143，macro F1 .815505，coverage 1.0 |
| 配对（s29 vs s17） | n=2,800 | Δ -0.21pp；only_a 63 / only_b 57；McNemar p=.64826 |
| claim 级（g25s17） | devN03v2 230 | acc .878261，macro F1 .860283；规则基线 .473913 / .316810 |
| 字符级（span_model_bio） | yue_misattr 870 | char F1 .8088，P .6790，R 1.0；unknown 0 / failed 0 |
| 回答级（P13 mDeBERTa） | RAGTruth50 | acc .68，保留 P13 原结果 |
| UI dark 对比度 | 真实 Chrome | 主按钮 8.81:1，面板 13.00:1，body 16.08:1 |
| UI light 对比度 | 真实 Chrome | 主按钮 5.93:1，面板 16.50:1，body 15.36:1 |

完整机器可读结果：`real_acceptance.json`、`claim_level_acceptance.json`、`answer_level_acceptance.json`、`data_governance_40k_quick.json`、`data_governance_40k_deep.json`、`data_governance_relation_quick.json`、`evidence/real/span_misattr_report.json`。

## 与 P14 的关系与更正

- P14 的历史文档、截图、运行结果、wheel 全部保留，未改写。
- P14 示例“claim 数值缺失 => refutes”已被 P15 语义规则取代：数值缺失现在为 `insufficient` / `pending`，原因码 `NUMBER_NOT_IN_EVIDENCE`；见 [P14_CORRECTION.md](P14_CORRECTION.md)。
- P14 的启发式 claim 层仍保留兼容字段，但 P15 不再把它表述为已校准或真实模型。

## 文件索引

- [ACCEPTANCE.md](ACCEPTANCE.md)：验收摘要
- [MODEL_CAPABILITY.md](MODEL_CAPABILITY.md)：真实模型能力与边界
- [KNOWN_ISSUES.md](KNOWN_ISSUES.md)：已知问题与不声称项
- [PERFORMANCE.md](PERFORMANCE.md)：P14 性能保留与 P15 quick/deep 扫描记录
- [LICENSE_AUDIT.md](LICENSE_AUDIT.md)：许可与包内扫描
- [SECURITY_REPORT.md](SECURITY_REPORT.md)：导入/插件/本地服务边界
- [ROLLBACK.md](ROLLBACK.md)：回滚
- [screenshots/](screenshots/)：dark/light 真实截图与 `acceptance.json`
- [evidence/real/](evidence/real/)：真实数据/预测/字符级结果

## 复现

```powershell
python -m agent.studio_server --port 8899 --no-open
python scripts/p15_acceptance.py --base-url http://127.0.0.1:8899 --out-dir docs/P15_PRODUCT_1.0.0b3/screenshots --chrome "C:\Program Files\Google\Chrome\Application\chrome.exe" --dataset docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl --pred-a docs/P15_PRODUCT_1.0.0b3/evidence/real/g25s4500_s17_normalized.jsonl --pred-b docs/P15_PRODUCT_1.0.0b3/evidence/real/g25s4500_s29_normalized.jsonl
python scripts/p15_http_check.py --out docs/P15_PRODUCT_1.0.0b3/http_check_windows.json
```

真实模型推理在服务器 6×A10 上以已有授权检查点运行，未训练、未下载新权重、未使用未授权数据。Synthetic 行只用于边界测试，不作为真实泛化。
