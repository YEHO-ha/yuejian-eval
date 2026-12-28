# ZIP 安全测试报告（R2/ZIP_SECURITY_TEST_REPORT）

- 版本：0.6.0rc1
- R2 代码提交：`eeb9f9b`
- 测试文件：`test_zip_security_r2.py`（3 项专用测试）
- 核心验收：**所有敏感测试值均不出现在 ZIP 字节内容中**。

## 一、测试用敏感值

| 类型 | 测试值（示意，已脱敏展示） |
|---|---|
| api_key | `sk-live-ABCDEFGH12345678` |
| token | `ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456` |
| password | `hunter2-SuperSecret` |
| authorization | `Bearer eyJhbGciOiJIUzI1NiJ9...signature123` |
| secret（普通字符串） | `plain-secret-value-999` |
| credential（常见 AWS 样式） | `AKIAIOSFODNN7EXAMPLE` |
| 数据集名内嵌值 | `sk-BADSHOULDNOTLEAK12345678` |

## 二、逐工件检查

实际调用 `/api/run_zip`，对 base64 解码后的 ZIP 原始字节做全文扫描：

| 工件 | 检查内容 | 结果 |
|---|---|---|
| `manifest.json` | run 元数据、params | 敏感值不出现 |
| `metrics.json` | 指标 | 不出现 |
| `report.md` | 实验报告 | 不出现 |
| `per_sample.csv` | 逐样本（含 3 行） | 不出现 |
| `errors.csv` | 错误行 | 不出现 |
| `run.log` | created/status/params（结构化 params 递归脱敏） | 不出现 |
| `preds.jsonl`（可选） | 预测文本 | 不出现 |
| `SHA256SUMS.txt` | 文件摘要 | 不出现 |

同时验证：

- ZIP 可被 Python `zipfile` 独立读取；
- `per_sample.csv` 行数 = 3（与输入一致）；
- `SHA256SUMS.txt` 每行 SHA256 与解压文件实际 SHA256 全部一致。

## 三、脱敏实现

1. `_sanitize_obj` 递归处理 dict/list，命中敏感键替换为 `***REDACTED***`，并记录其 value。
2. `_collect_secret_values` 从 run 的 params 和所有字符串的 `key=value` 形式收集敏感值。
3. `_sanitize_text` 替换：
   - 已收集敏感值；
   - 常见 Token 形态：`sk-...`、`ghp_...`、`github_pat_...`、`AKIA...`、`xox...`、`Bearer ...`、JWT；
   - 任意 `api_key/token/password/authorization/... = 或 : value`。
4. `_sanitize_files` 在 ZIP 写入前再次对所有文本 artifact 统一处理；`SHA256SUMS.txt` 在脱敏后计算，保证校验一致。

## 四、测试结果

```text
test_plain_string_and_key_value_in_free_text ... ok
test_sensitive_keys_values_and_formats_absent_from_zip ... ok
test_unit_sanitizer_patterns ... ok
Ran 3 tests ... OK
```

全量回归（含该文件）：`Ran 1165 tests ... OK`。

## 五、限制

- 若用户把任意“看起来像普通单词”的密码直接写入自由文本且没有任何 key、没有常见 token 形态，系统无法可靠识别；本报告保证的是敏感键值、常见 API token 形态、结构化 params 与 zip 全工件扫描。
- ZIP 不打包模型权重/原始大文件；敏感数据不应进入样例。
- 不宣称“任何秘密字符串都能自动识别”，但本轮列出的所有敏感测试值均不出现在 ZIP 字节中。

## 结论

**PASS（ZIP 安全整改与专用回归测试通过）；不改变模型/发布门禁结论。**
