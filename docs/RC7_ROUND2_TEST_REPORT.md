# RC7 Round 2 测试报告（Issue #2 / #3）

日期：2026-12-28 · 软件版本基线：0.5.98（Issue #4 再统一 bump）

## 1. 全量回归
```
python -m unittest discover -p "test_*.py"
Ran 1147 tests in 43.5s
OK
```
基线 RC7 第一轮 1129 条 → 本轮新增 18 条（adapter 10、inference 4、UI/UX 4），全绿；无语义指标定义变更。

## 2. Issue #2 统一 Model Adapter 与真实推理
| 项 | 结果 |
|---|---|
| 契约/CLI/SDK/Studio 共用 | PASS（`tools/model_adapter.py`，schema `rc7.adapter.v1`） |
| 词面基线 `baseline-heuristic` | PASS（明确 `is_model=false`，只验证流程） |
| 真实本地 Span 模型 `local-hf-span` | **PASS（真实 E2E）**：30/30，5.53s，权重 SHA `cdf71e6…`，preds SHA `9eea19c…` |
| 真实本地三分类 `local-hf` | **BLOCKED**：无可用三分类检查点；未用 mock 冒充 |
| OpenAI 兼容 `openai-compatible` | **BLOCKED**：无用户端点/凭据；协议单测 + dry-run 通过，未声称远端验收 |
| 批量推理 Job | PASS：预检、真实进度、取消、失败行隔离、覆盖率、产物 JSONL + meta + SHA |
| 产物持久化 | `_data_root/inferences/<id>/{preds,failed,meta}.json`；记录 dataset version/sha、adapter/model/sha、run/job id |
| UI | PASS：adapter 状态卡、数据集/配置、预检、进度、下载、进入评测 |
| 诚实边界 | Span 模型质量弱（char P .1500 / R .3288 / F1 .2060），**不作精度宣传**；G6 三分类/远端仍 BLOCKED |

真实证据：`docs/model_evidence/{local_eurobert_e2e.json,studio_real_span_job.json,preds_local_eurobert.jsonl}`；说明 `docs/RC7_MODEL_ADAPTER.md`。

## 3. Issue #3 UI/UX
| 项 | 结果 |
|---|---|
| 五页面统一视觉 | PASS（5 页 × 2 主题 × 2 视口 = 20 张真实截图） |
| 深浅主题 | PASS（localStorage + `?theme=`） |
| 数据集 Diff | PASS（id 对齐、字段级、Span 规范化、重复/缺失 id 明确报错） |
| 历史批量删除 | PASS（多选；只删记录保留数据集） |
| 实验 ZIP | PASS（manifest/metrics/report/per_sample/errors/log/SHA256SUMS；解压逐文件 SHA 校验一致） |
| 可访问性 | PASS（focus-visible、label/aria、1366/1920 `scrollWidth==innerWidth`） |

说明 `docs/RC7_UIUX.md`；截图 `docs/screenshots/ui1366_*`、`ui1920_*`。

## 4. 回滚点
- A `58da90a` adapter 契约
- B/C `9a96690` 真实本地 Span + OpenAI 守护 + CLI + 证据
- D `3d91749` Studio 推理 Job + UI
- Issue #3 单独提交（见 commit SHA，本报告随提交更新）

回滚任一阶段均不影响 RC6 只读产物（`_mvp_rc6/`）与 canonical `de4086e`。
