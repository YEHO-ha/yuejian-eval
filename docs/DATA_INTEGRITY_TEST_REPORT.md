# 数据完整性与 ZIP 安全测试报告（DATA_INTEGRITY_TEST_REPORT）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`
- R2.1 审计：ZIP 安全测试补强与文档统一
- 测试文件：`test_product_audit.py`、`test_studio_uiux.py`、`test_zip_security_r2.py`、`test_release_consistency_r2.py`
- 全量回归：**1165 tests OK**

## 一、Diff 测试矩阵

| 用例 | 输入 | 预期 | 实测 |
|---|---|---|---|
| 多稳定 ID 字段 | 旧 `qid`，新 `uid` | 按 id 对齐 | PASS，未变 2 |
| 行顺序改变 | b,a → a,b | 不改判 modified | PASS，unchanged=2 |
| 缺 ID | 一侧无 id | 明确错误，不猜测 | PASS，error 含 “id” |
| 重复 ID | 同侧 id=x 两条 | 明确 duplicate 错误 | PASS，error 含 “duplicate” |
| schema 不兼容 | 无任何 id 字段 | 拒绝比较 | PASS |
| null vs 空串 | note=null → note="" | modified，保留 null/"" | PASS |
| 空数组 vs null | spans=[] → spans=null | span_changed，保留 []/null | PASS |
| Span 坐标修改 | [0,2] → [0,3] | span_changed，坐标原样 | PASS |
| 原始数据保护 | Diff 前后原文件 SHA256 | 完全不变 | PASS |

关键修复：`spans: []` 与 `spans: null` 曾被混同；`studio_rc7.dataset_diff` 现已区分 None 与 []，并新增回归测试。

## 二、ZIP 文件完整性

- ZIP 使用 `ZIP_DEFLATED`。
- 测试逐成员解压并读取 UTF-8 文本，不把压缩后的 raw bytes 当作证据。
- 包含 `manifest.json`、`metrics.json`、`report.md`、`per_sample.csv`、`errors.csv`、`run.log`、`preds.jsonl`、`SHA256SUMS.txt`。
- `SHA256SUMS.txt` 对除自身外的全部成员重新计算；解压内容 SHA256 逐项匹配。
- ZIP 可被 `zipfile` 独立解压读取，`per_sample.csv` 行数与输入一致。

## 三、脱敏测试

敏感测试值包括：

- `api_key`、`token`、`password`、`authorization`、普通字符串 `plain-secret-value-999`、凭证 `AKIAIOSFODNN7EXAMPLE`；
- 常见格式：`sk-...`、`ghp_...`、`github_pat_...`、`AKIA...`、`xox...`、`Bearer ...`、JWT；
- 嵌套 `run.params`、普通字符串、`key=value`、JSON 字段、预测附加字段、数据集名、`per_sample` 的 sample id。

验证结果：

- 每个 ZIP 成员解压后均不含测试秘密；
- 脱敏后 ZIP 仍完整可读、样本数正确、SHA256SUMS 全部匹配；
- 正常文本 `tokenization and password reset policy` 不被大范围误删；
- 预测的额外字段会真实进入 `preds.jsonl`，并在导出前脱敏。

## 四、R2/R2.1 加固

R2 已修复 `run.log` 结构化参数未递归脱敏的问题；R2.1 将安全测试改为：

1. 断言每个成员 `compress_type == ZIP_DEFLATED`；
2. 逐成员解压后扫描全部敏感值，而不是扫描原始字节；
3. 敏感值真实进入 run params、metrics、dataset name、预测附加字段和 sample id；
4. 反向验证普通文本不被过度删除；
5. 验证 `SHA256SUMS.txt` 对每个成员重新计算且全部匹配。

详见 `ZIP_SECURITY_TEST_REPORT.md`。

## 五、结论

数据完整性与 ZIP 安全测试通过。该结论只证明文件完整性、脱敏和导出链路的工程质量，不证明模型精度或模型质量；真实 Span F1 仍为 0.2060，模型质量限制保留在 `KNOWN_ISSUES.md`。
