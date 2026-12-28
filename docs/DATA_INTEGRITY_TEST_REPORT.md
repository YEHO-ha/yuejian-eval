# 数据完整性与 ZIP 安全测试报告（DATA_INTEGRITY_TEST_REPORT）

- 版本：0.6.0rc1（质量审计构建 `28ef78d`）
- 测试文件：`test_product_audit.py`、`test_studio_uiux.py`
- 实际测试：13 项 UI/数据/产品审计测试 + 3 项 R2 ZIP 安全测试全部 OK；全量回归 1165 OK。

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

关键修复：原实现把 `spans: []` 与 `spans: null` 都规范化为空列表，导致漏报。质量审计中已修正为“None（未知）≠ []（已知为空）”，并加入回归测试。

## 二、ZIP 完整性 / 脱敏检查

使用真实 `/api/run_zip` 生成 ZIP，逐项验证：

| 检查项 | 判据 | 实测 |
|---|---|---|
| SHA256 完整性 | `SHA256SUMS.txt` 每行 SHA 与文件实际 SHA 一致 | PASS（逐文件重算） |
| 样本数正确 | `per_sample.csv` 行数 = 输入样本数 3 | PASS |
| 日志脱敏 | 敏感键名/值替换 | PASS |
| 不含密钥 | 含 `sk-SECRET...` 的数据集名不出现在 ZIP 字节 | PASS |
| 独立解压读取 | manifest/report 可独立 JSON/Markdown 解析 | PASS |
| 必备文件 | manifest/metrics/report/per_sample/errors/run.log/SHA256SUMS | PASS，8 文件 |
| 可选预测 | `include_preds=true` 时含 `preds.jsonl` | PASS |

脱敏实现：`_sanitize_obj` 递归处理 dict/list，键命中 `api_key|token|secret|password|authorization|credential` 替换为 `***REDACTED***`；字符串命中 `sk-...` 或 `Bearer ...` 也替换。`manifest.json`、`metrics.json`、`report.md`、`run.log` 均在打包前处理。

## 三、原始数据保护

- Diff 只读数据集文件，不写回。
- 测试计算 Diff 前后 `samples.jsonl` 的 SHA256，两者一致。
- ZIP 只读取运行记录，不修改数据集或运行历史。
- 数据集删除/复制为独立操作，需显式调用。

## 四、边界与限制

1. Diff 只按稳定 ID 对齐；没有稳定 ID 时不做模糊匹配，宁可报错。
2. CSV 导入的嵌套字段（如 evidence）需要 JSON 字符串列，否则按字符串处理。
3. ZIP 不打包原始大文件/模型权重；这是为避免误分发敏感数据。
4. `run.log` 是结构化摘要，不是完整调试日志；不会写入 API key。
5. 目前无数据库，历史 ZIP 索引为本地 JSON。

## 五、结论

数据导入/Diff/ZIP 的完整性、脱敏和原始保护测试全部通过。此次审计发现并修复了 `null` 与空数组被混同的真实缺陷，已纳入 `28ef78d` 提交与回归测试。


## 六、R2 加固（run.log 结构化参数）

R2 发现并修复：旧实现只对 
un.log 做 sk-/Bearer 字符串过滤，
un.params 中的 pi_key/token/password/authorization 值可能原样残留。现在：

- 
un.params 在写入日志前先递归 _sanitize_obj；
- 所有 ZIP 文本 artifact 在写入前统一 _sanitize_files；
- 覆盖 manifest.json、metrics.json、
eport.md、errors.csv、
un.log、per_sample.csv、preds.jsonl；
- 专用测试 	est_zip_security_r2.py 验证 6 类敏感键、普通字符串、常见 token 格式、数据集名内嵌值均不出现在 ZIP 字节中；
- 脱敏后 ZIP 仍可独立解压，per_sample.csv 样本数正确，SHA256SUMS.txt 全部匹配。

详见 ZIP_SECURITY_TEST_REPORT.md。
