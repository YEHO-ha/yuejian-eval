# P16-04 持出样本正确性独立复核

状态：`PASS`（11/11）
证据：`evidence/correctness_holdout.json`
复核对象：安装包 `1.0.0b4`；持出外部 RAGTruth 200 行 + 边界夹具（不参与修复规则设计）

## 1. 复核项

| # | 检查 | 期望 | 结果 |
|---|---|---|---|
| 1 | 重复 ID 不得字典覆盖 | duplicate flagged，pairing 不可信 | PASS |
| 2 | 缺失预测不得稀释 | coverage 0.5、missing 1、full metric 保留 | PASS |
| 3 | 乱序预测按稳定 id 对齐 | 3/3 matched、trustworthy true | PASS |
| 4 | 非法 gold/预测标签 | invalid_gold/invalid_pred 均被报告，不计有效覆盖 | PASS |
| 5 | 证据缺数字不得判 refute | insufficient + NUMBER_NOT_IN_EVIDENCE | PASS |
| 6 | 高词汇重合但实体不同不得 support | `A公司` vs `B公司` => insufficient；confidence null | PASS |
| 7 | heuristic 不得称概率 | `RULE_HEURISTIC` / `HEURISTIC_UNCALIBRATED` / confidence null | PASS |
| 8 | 模型加载失败不得伪装真实推理 | `RULE_HEURISTIC_FALLBACK` / `FAILED` / 有 fallback_reason | PASS |
| 9 | 非法字符坐标不得静默裁剪 | 越界 span 计数 failed，不进入 TP/FP | PASS |
| 10 | quick scan 不得冒充 full scan | quick coverage 0.33335 < deep 1.0，uncovered_reason=max_rows | PASS |
| 11 | 外部 200 行对齐 | missing 0、coverage 1.0 | PASS |

## 2. 发现并修复的实际缺陷（b3 → b4）

### P16-FIX-01：`uid` 数据集被误报 missing_id

- 现象：`diagnose_dataset` 已识别 `field_map.id=uid`，但底层 `audit` 只读 canonical row 的 `id`；关系池 17,558 行被报 `missing.id=17558`。
- 修复：`_canonical_rows` 将 `uid/row_id/sample_id` 复制到 canonical `id`，同时保留 `_original_id`。
- 复测：关系池缺 id `0`；`test_p16_regressions.test_uid_is_kept_as_canonical_id_for_governance_audit`。

### P16-FIX-02：非法 gold 标签被当作有效行计分

- 现象：gold `"not-a-label"` 时 `invalid_gold=0`、`valid_scored_rows` 虚增，coverage/accuracy 可能被污染。
- 修复：当声明 `labels` 存在且 gold 不在标签空间时，计入 `invalid_gold` 并从 valid 排除；full denominator 仍计入错误。
- 复测：`invalid_gold=1`、`valid_scored_rows=1`、`coverage=0.5`；新增回归测试。

### P16-FIX-03：同数字模板、不同实体前缀被判 supports

- 现象：`A公司2023年营业收入同比增长6.8%` vs `B公司2023年营业收入同比增长6.8%` 在旧规则下 `supports`，属于高词汇重合误判。
- 修复：在首数字前取短前缀作为实体线索；两侧前缀不同且不互相包含时，加入 `entity_prefix` scope mismatch，返回 `insufficient`。该规则不把 subject/event 的正常匹配改坏。
- 复测：A/B 例 `insufficient`；同实体普通例仍 `supports`；新增回归测试。

## 3. 持出与公平性

- 外部 200 行是独立 RAGTruth 子集，未用于修复规则设计或训练；只做对齐/覆盖检查。
- 边界夹具只验证控制流，不当作真实数据性能。
- 真实粤鉴数值由锁定 dev2 重算；s17/s29 只作 seed 稳定性，不作架构比较。
- 未将 heuristic 分数当真实模型概率；未将规则回退当真实模型。
- 未以 quick scan 覆盖冒充 deep scan；40k 快速扫描明确标记覆盖 33.335%。

## 4. 测试与包

- 新增 `test_p16_regressions.py` 3 条；全量 `1437 tests OK (skipped=1)`。
- 修复触发 `1.0.0b4`；b3 保留不覆盖。
- 未训练、未新增页面、未扩大研究。
