# W04 真实用户操作回执：自带文件 → 高亮/证据 → 比较 → 导出

本页记录一次**完整用户操作**：一个用户带着**自己的**样本与**两版预测**，用**装好的 wheel**（非源码树）
跑完「证据高亮 / 证据展示 / 基线对照 / 指标导出 / 脱敏导出 / 离线工作台」，并对产物做断言。
回执 JSON 见 `scripts/w04_receipt.json`（由 `scripts/w04_user_receipt.py` 生成，可复现）。

## 场景（用户自带，非仓库 demo）
3 条中文样本：s1 refutes（带字符 span）、s2 supports（带证据引用）、s3 insufficient（relation-only）。
两份预测 v1 / v2：
- v1：s2 关系判错、s1 span 起点偏 1；
- v2：修好 s1 span 与 s2 关系，但把 s3 判成 supports（制造 1 修复 + 1 回归）。

## 操作（在中性 cwd 下、`PYTHONPATH=<装好的 target>`，全部 `python -m ...` 走 wheel）
| # | 命令 | 退出码 | 产物 |
|---|---|---|---|
| 0 | `python -m yuejian_eval --version` | 0 | `yuejian-eval 0.5.36` |
| 1 | `python -m yuejian_eval my_samples.jsonl --predictions preds_v2.jsonl --baseline preds_v1.jsonl --html workbench_report.html --include-text --report summary.md --report-format md` | 0 | HTML（高亮+基线面板）、md 摘要 |
| 2 | `python -m yuejian_tools.studio_workbench sanitize --samples my_samples.jsonl --preds preds_v2.jsonl --out sanitized.json` | 0 | 脱敏 JSON（无正文，含输入 sha256） |
| 3 | `python -m yuejian_tools.studio_workbench build studio_wb.html` | 0 | 离线工作台单文件（62,928 B，span F1 .8676 / stress .9286） |

## 观测结果
- 评测 JSON：total=3, coverage=1.0, macro_f1=.5556, char_f1=1.0, span_scored=3, span_unknown=1；
  - s1 `span_ok: False → True`（**保持正确**，span 被修好）；
  - s2 `prediction: refutes → supports`、`relation_ok: False → True`（**修复**）；
  - s3 `relation_ok: True → False`（**回归**：v2 把 insufficient 误判 supports）。
- 断言（`scripts/w04_receipt.json` → `checks`，全部 `true`）：`all_exit_0`、`html_has_mark`（有 `<mark>` 高亮）、
  `html_has_baseline`（含「基线/回归」面板）、`html_no_remote`（无 http/https/外链脚本）、`report_has_metric`、
  `stdout_has_regression`、`sanitize_has_sha`、`sanitize_has_metrics`、`sanitize_no_text`（严格脱敏）、`studio_wb_bytes>0`。
- 输入 SHA-256：samples `1eb80c9a…`、preds_v1 `613cff64…`、preds_v2 `8daa9bd8…`（回执内）。

## 结论与边界
- **完整用户闭环可运行**：自带文件 → 关系/定位评测 → 证据高亮与引用 → 版本回归对照 → md/json/脱敏导出 → 离线工作台，
  从**装好的 wheel** 在 Windows 上跑通，产物真实（HTML 4,175 B 含 `<mark>`；md 477 B；脱敏 JSON 仅 id/标签/偏移/指标 + 输入 sha）。
- 边界：这是**接口/流程核验**（3 条夹具样本，含刻意制造的修复与回归），**不代表模型性能**；偏移与关系均为夹具。
  多用户并发、浏览器端文件导入的交互路径与打印/PDF 属手工验证，不在本回执断言内。
- 复现：`python scripts/w04_user_receipt.py --out scripts/w04_receipt.json`（须 `PYTHONPATH` 指向装好的 wheel，cwd 取中性目录以免用到源码树）。

## 跨平台：Linux 复核（0.5.37）
同一 scripts/w04_user_receipt.py 在 **Linux**（/usr/bin/python3、装好的 wheel、中性 cwd、PYTHONPATH=target）重跑：
RECEIPT_RC=0，全部 checks true；span F1 **.8676** / stress acc **.9286** 与 Windows 一致（HTML 4,158B、离线工作台 62,628B 因换行略有字节差）。
回执 scripts/w04_receipt_linux.json。⇒ 用户闭环在 Win/Linux 双平台均实跑通过。
