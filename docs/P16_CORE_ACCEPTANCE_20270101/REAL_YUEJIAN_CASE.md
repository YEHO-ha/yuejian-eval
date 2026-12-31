# P16-02 真实粤鉴AI深度案例

状态：`PASS_WITH_BOUNDARIES`
数据：`docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl`（锁定 dev2，2,800 行）
模型：`/data/audio/yehaochuan/v84work/g25s4500_s17`、`g25s4500_s29`（真实检查点，同配方不同 seed）
安装包：`1.0.0b4`（真实 wheel 安装；数值重算与 live smoke 均记录）

## 1. 数据与检查点

| 项 | 值 |
|---|---|
| dev2 行数 | 2,800 |
| 标签分布 | supports 800 / refutes 600 / insufficient 1,400 |
| 输入字段 | `id, claim, evidence, gold` |
| 标签顺序 | `["supports","refutes","insufficient"]`（位置序，绝不由 `id2label` 推断） |
| s17 / s29 | 同一训练配方，不同随机 seed，仅作稳定性比较 |
| 训练 | 本轮 0 次训练；只做推理与重算 |

## 2. 模型诊断结果

| 模型 | accuracy | macro F1 | coverage | missing |
|---|---:|---:|---:|---:|
| g25s4500_s17 | 0.844286 | 0.817211 | 1.0 | 0 |
| g25s4500_s29 | 0.842143 | 0.815505 | 1.0 | 0 |

逐类（s17）：

| 类别 | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| insufficient | 0.866152 | 0.961429 | 0.911307 | 1,400 |
| refutes | 0.758242 | 0.805 | 0.780922 | 600 |
| supports | 0.878489 | 0.668750 | 0.759404 | 800 |

逐类（s29）：

| 类别 | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| insufficient | 0.859885 | 0.960000 | 0.907189 | 1,400 |
| refutes | 0.761146 | 0.796667 | 0.778502 | 600 |
| supports | 0.880131 | 0.670000 | 0.760823 | 800 |

## 3. 配对与稳定性结论

- 按 `s17 → s29` 方向：修复 57 条、退化 63 条、净变化 -6 条；等价地 s17 独对 63 条、s29 独对 57 条。McNemar exact p `0.6482600518`。见 `ERRATA_20270102.md`。
- 两个 seed 的 accuracy 差 `0.2143pp`、macro F1 差 `0.1706pp`，远小于 seed 方差量级。
- 结论：这是同配方 seed 稳定性对比，**不构成架构优越性、不构成某个 seed 更好**。
- 任何“提升/下降”都不得只拿单 seed 当结论；P16 记录两者并报差值。

## 4. 共同错误与净修复/净回归

s17 混淆主方向：

| gold -> pred | 条数 |
|---|---:|
| supports -> insufficient | 148 |
| supports -> refutes | 117 |
| refutes -> insufficient | 60 |
| refutes -> supports | 57 |
| insufficient -> refutes | 37 |
| insufficient -> supports | 17 |

最突出的真实问题是 **supports recall 仅 0.66875**：800 条 supports 中有 148 条被降级为 insufficient、117 条被判 refutes。下一步应先做 supports/insufficient 边界的证据与标签复核，而不是直接重训。

## 5. 真实 g25 live smoke（安装包内调用）

- 取锁定 claim 数据前 20 条，真实模型目录 `g25s4500_s17`。
- 20/20 `actual_method=REAL_NLI_MODEL`，`model_status=REAL_MODEL`，无 fallback。
- 小样本 acc `0.75`，只作流程可用性证据；不足以作总体性能结论。
- 证据：`evidence/yuejian/yuejian_case_server_relation.json` 的 `claim_live_smoke`，每行含 claim/evidence 输入、gold、verdict、三路 scores。

## 6. 数据质量（真实数据治理）

| 数据集 | 行数 | 缺 id | 重复 id | 近重复组 | 扫描覆盖 |
|---|---:|---:|---:|---:|---:|
| CFEVER relation pool | 17,558 | 0 | 0 | 1,929 | 0.860861（quick） |
| d40k_v4_train | 40,000 | 0 | 0 | 0 | 0.33335（quick，`uncovered_reason=max_rows`） |

- 关系池复核队列 total `9,036`，导出样本 `review_samples.jsonl`（当前页 100 条，作为复核抽样，不冒充全量导出）。
- quick 扫描不是 full scan：40k quick 覆盖 33.335%，必须如实展示 `uncovered_reason=max_rows`；P15 deep 40,000 行覆盖 1.0 的历史证据保留。
- 修复前 b3 会把 `uid` 数据集每行报成 `missing_id`；b4 已修复，P16 关系池缺 id 为 0。

## 7. Claim / Evidence / 字符 Span

- claim-level devN03v2 230 行：真实模型 acc `0.878261`、macro F1 `0.860283`；规则基线 acc `0.473913`、macro F1 `0.316874`。
- 真实模型输出明确 `REAL_NLI_MODEL_RAW_SCORE` / `RAW_MODEL_SCORE_UNCALIBRATED`，不称校准概率。
- 字符 span：真实 span_model_bio 870 行，char P `0.679`、R `1.0`、F1 `0.8088`；span 例子与完整报告见 `evidence/yuejian/span_case.json`。
- claim/evidence 例子（含正确、supports→insufficient、refutes→supports 等）见 `evidence/yuejian/examples.json`；每条保留原文、probs、order、长度与 gold。
- 复核导出：`evidence/yuejian/review_samples.jsonl`；claim 明细见 `evidence/yuejian/claim_level_case.json`。

## 8. 证据驱动的下一轮建议

1. **先做 supports 错误切片复核**：优先抽 148 条 `supports→insufficient` 与 117 条 `supports→refutes`，逐条核验证据是否真的充分；不先调阈值、不先重训。
2. **refutes→supports 57 条**：检查否定/数量/实体范围是否在证据中缺失；用规则短名单加人工复核，不把规则短名单当标签。
3. **s17/s29 作为稳定性基线**：后续任何配置变化必须与两个 seed 的同配方基线一起比较，并报均值/差值；单 seed 提升不晋级。
4. **claim 层先校准再上线**：真实模型 .878 可用作研究起点，但 raw score 未校准；在独立校准集上做校准前不称“可信概率”。
5. **span 精确率优先**：F1 .8088 但 P .679，误报较多；先做 span 精确率/干净行误报复核，不把 span 召回 1.0 当整体正确。
6. **自然粤语仍不达标**：没有独立人工 gold 前保持 `UNVERIFIED_NO_HUMAN_GOLD`，不把锁定白话/内部集结果外推为自然粤语三态能力。

## 9. 明确不宣称

- 不宣称 s17/s29 中某一个架构更优；不宣称自然粤语三态达标；不宣称模型概率已校准；不宣称外部英文 RAGTruth 结果等于粤语结果。
