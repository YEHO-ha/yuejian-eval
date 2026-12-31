# P14 产品深度 · 1.0.0b2

本目录记录 `1.0.0b1`（P13）之后的 P14 第二轮核心功能深度打磨与真实验收。软件仍是私有 Beta 候选；公开发布等待用户明确确认。

## 交付概览

- 版本：package/Agent `1.0.0b2`；冻结引擎仍为 `0.6.0rc1`（字节未改）。
- 私有基线：`1.0.0b1` / `dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`，`1,233,739` B，SHA256 `8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930`，保留可回滚。
- P14 wheel：`dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl`，`1,265,680` B，SHA256 `b8cc75e7f0742a0f9bbd5ffce850115050244358922e35249e5a061e35d510b4`。
- 功能台账：`197` 个模块（core 33 / professional 49 / foundation 52 / experimental 63），`docs/FEATURE_CATALOG.json`，`audit.ok=true`。
- 测试：`1409` 个 unittest，`OK (skipped=1)`；新增 P14 测试 18 个。
- 真实 Chrome：7 张截图、`screenshots/acceptance.json`，8 个步骤全部 `COMPLETED`。
- Windows 与 Linux：真实 wheel 安装后通过 HTTP/API 端到端；结果见 `http_check_windows.json`、`http_check_linux.json`。
- 人工试用：`BLOCKED_NO_REAL_PARTICIPANT`，未伪造真人样本或真人结论。

## 三个核心工作台

1. **模型诊断**：直接选择/导入运行记录，逐样本 drill-down，比较协议 `COMPARABLE / COMPARABLE_WITH_WARNINGS / NOT_COMPARABLE` 明确呈现；数据不一致时抑制配对结论，不静默比较。高置信错误、薄弱切片和建议对象均来自真实运行产物。
2. **数据治理**：上传数据后自动识别 field roles，给出重复 ID、重复内容、近似重复、缺字段、标签冲突、训练/评测污染与来源风险；每条问题都有 `row_ids`、`review_id` 和复核动作。原始数据文件只读，不修改源文件。
3. **AI 可靠性评测**：明确分开 `answer_level`（分类/幻觉检测）与 `claim_level`（声明抽取 + 限定理解 + 证据比较 + 三态判定 + 字符级疑点）。没有真实 NLI 模型时标注 `EXPERIMENTAL_HEURISTIC`；缺失层 `NOT_PROVIDED`，不混填。

## 真实演示结果

演示数据 12 行（位于 `demo_workspace`，含重复 ID、重复内容、缺字段、标签冲突、近似重复和限定词样本）。模型 A 为正确预测，模型 B 为错误预测；通过真实 UI 的预测导入与执行评测生成运行目录。

- 模型 A：accuracy `1.00`，n=12；模型 B：accuracy `0.50`，n=12。
- 配对（pred_ui vs DemoModelB）：n=11，Δ `-45.45pp`，净修复 0，净退化 5，McNemar `p=0.0625`（演示用，不作为模型优劣结论）。
- 数据治理：12 行、11 个复核项，含 `DUPLICATE_ID`、`DUPLICATE_CONTENT`、`NEAR_DUPLICATE`、`MISSING_FIELD`、`LABEL_CONFLICT`、`CONFLICT_SIGNAL`。
- claim 核验示例：claim 为「某市2023年地区生产总值同比增长6.8%」，证据写 `9.9%`，判定 `refutes`，疑点定位到 `6.8%`（数值不在证据中）。
- 40k 性能（服务器 `/data/audio/yehaochuan/v84work/d40k_v4_train.jsonl`，40000 行）：`7.989s`，`5006.64 rows/s`，峰值 RSS `424.7 MB`；近似重复采用有界抽样（sampled 13334、skipped 26666、compared_pairs 133、未截断）。证据见 `performance_40k.json`。

## 文件索引

- [ACCEPTANCE.md](ACCEPTANCE.md)：人读验收摘要
- [acceptance.json](acceptance.json)：真实 Chrome 步骤与 DOM 结果摘要
- [screenshots/](screenshots/)：7 张真实截图与 `acceptance.json` 副本
- [review_queue.jsonl](review_queue.jsonl)：真实演示复核队列（未做真人决定）
- [MANUAL_REVIEW_SHEET.md](MANUAL_REVIEW_SHEET.md)：人工复核工作表，全部保持 open
- [performance_40k.json](performance_40k.json)：40k 性能证据
- [http_check_windows.json](http_check_windows.json) / [http_check_linux.json](http_check_linux.json)：Windows/Linux HTTP/API 结果
- [VERSION_HASH_LEDGER.md](VERSION_HASH_LEDGER.md) / [VERSION_HASH_LEDGER.json](VERSION_HASH_LEDGER.json)：版本与哈希台账
- [LICENSE_AUDIT.md](LICENSE_AUDIT.md)：许可与包内扫描
- [SECURITY_PLUGIN.md](SECURITY_PLUGIN.md)：插件与导入边界
- [PERFORMANCE.md](PERFORMANCE.md)：性能说明
- [FAILURE_LIST.md](FAILURE_LIST.md)：真实失败/修复与保留限制
- [ROLLBACK.md](ROLLBACK.md)：回滚步骤

## 复现

```powershell
python scripts/p14_demo.py --workspace docs/P14_PRODUCT_1.0.0b2/demo_workspace --config docs/P14_PRODUCT_1.0.0b2/demo_config.json
python -m agent.studio_server --port 8899 --no-open
python scripts/p14_acceptance.py --base-url http://127.0.0.1:8899 --out-dir docs/P14_PRODUCT_1.0.0b2/screenshots --chrome "C:\Program Files\Google\Chrome\Application\chrome.exe" --dataset docs/P14_PRODUCT_1.0.0b2/demo_workspace/demo_source.jsonl --prediction docs/P14_PRODUCT_1.0.0b2/demo_workspace/pred_a.jsonl
python scripts/p14_http_check.py --out docs/P14_PRODUCT_1.0.0b2/http_check_windows.json
```

## 边界

- 不训练、不下载新模型、不使用未授权 GPU。
- 声明级启发式不是已校准服务模型；没有真实 NLI 模型时明确标注 `EXPERIMENTAL_HEURISTIC`。
- 数据治理发现是待人工复核的短名单，不声称检测准确率；没有真人样本时不声称人工验收。
- 不公开推送；只同步私有仓与交接记忆。公开发布门：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
