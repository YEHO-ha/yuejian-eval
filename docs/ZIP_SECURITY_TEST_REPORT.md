# ZIP 安全测试报告（R2.1/ZIP_SECURITY_TEST_REPORT）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b`
- 测试文件：`test_zip_security_r2.py`（3 项专用测试，R2.1 重写）
- 核心验收：**ZIP 使用 ZIP_DEFLATED；每个成员解压后均不含测试秘密；不依赖压缩后 raw bytes 的扫描。**

## 一、测试用敏感值

| 类型 | 测试值 |
|---|---|
| api_key | `sk-live-ABCDEFGH12345678` |
| token | `ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456` |
| password | `hunter2-SuperSecret` |
| authorization | `Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.signature123` |
| secret（普通字符串） | `plain-secret-value-999` |
| credential（AWS 样式） | `AKIAIOSFODNN7EXAMPLE` |
| 数据集名/样本 id 内嵌值 | `sk-BADSHOULDNOTLEAK12345678` |

## 二、实际进入导出文件的位置

测试不把秘密放进“不会被导出的 samples”充数，而是真实注入：

- `run.params` 的嵌套字段：`api_key`、`nested.access_token`、`nested.password`、`authorization`、`secret`、`credential`；
- `run.metrics` 的结构化字段；
- 数据集名称；
- 预测文件 `preds.jsonl` 的附加字段：`note`、`api_key`、`authorization`、`nested.token`、`credential`；
- `per_sample.csv` / `errors.csv` 可见的 sample id（含 token/password 形态）；
- `report.md` 的 dataset 字段；
- `run.log` 的 params。

## 三、测试方法

1. 调用真实 `/api/run_zip` 得到 base64 ZIP。
2. 用 `zipfile.ZipFile` 打开并 `testzip()` 检查 CRC/完整性。
3. 断言每个 `ZipInfo.compress_type == zipfile.ZIP_DEFLATED`。
4. 对每个成员用 `zf.read(name).decode("utf-8")` 解压读取。
5. 在 `manifest.json`、`metrics.json`、`report.md`、`per_sample.csv`、`errors.csv`、`run.log`、`preds.jsonl`、`SHA256SUMS.txt` 的**解压后文本**中逐一搜索全部敏感值。
6. 解析 `SHA256SUMS.txt`，对除自身外的每个成员重新计算 SHA256，断言全部匹配且没有漏项。
7. 反向测试：对 `tokenization and password reset policy` 这类正常文本，要求原样保留、不得出现大面积 `***REDACTED***`。

## 四、测试结果

```text
test_plain_normal_text_is_not_over_redacted ... ok
test_sensitive_values_absent_after_decompressing_every_member ... ok
test_unit_sanitizer_patterns_and_nested_objects ... ok
Ran 3 tests ... OK
```

同时验证：

- ZIP 可被 Python `zipfile` 独立读取；
- `per_sample.csv` 行数 = 3；
- `SHA256SUMS.txt` 每个成员摘要与解压内容实际 SHA256 一致；
- 全量回归（含该文件）：`Ran 1165 tests ... OK`。

## 五、限制

- 测试保证本轮列出的敏感键值、普通字符串、常见 Token 格式、JSON/附加字段、结构化 params 和 ZIP 全成员解压扫描；不宣称可识别任意无 key、无格式的自由文本秘密。
- 安全测试通过只证明 ZIP 脱敏工程的正确性，不证明模型精度或模型质量。
- 本轮没有修改评测指标定义，也没有减少断言。

## 结论

**PASS（ZIP 安全整改与真实解压逐成员回归通过）；发布门禁仍为 CONDITIONAL PASS，四项外部阻塞不变。**
