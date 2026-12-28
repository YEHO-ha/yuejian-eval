# RC7 统一 Model Adapter 与批量推理（Issue #2）

## 1. 契约（CLI / SDK / Studio 共用）
`tools/model_adapter.py` · schema `rc7.adapter.v1`

| 方法 | 说明 |
|---|---|
| `metadata()` | adapter_id / display_name / adapter_type / is_model / task_types / model_id / weights_sha256 / schema_version |
| `validate_config()` | 配置与文件检查，返回 errors[{code,message,fix}] |
| `status()` | ready / missing_dependency / missing_model / auth_error / invalid_config / unavailable |
| `connect_test()` | 真实可用性检查；OpenAI 默认 dry-run 预览，不联网 |
| `predict_batch(samples, task, progress, cancel)` | 逐样本结果 + counts + status(success/partial/failed/cancelled) |

输出：`{"schema_version","task","status","adapter","counts","predictions":[{id,status,relation,spans,scores,error_code,message,retryable}],"failed":[…]}`。
**ID 必须稳定**：缺失/重复在预检即报 `missing_sample_id` / `duplicate_sample_id`；失败行绝不写成空预测。任务不匹配 → `task_mismatch`。

## 2. 已实现 Adapter
| adapter_id | 真实性 | 任务 | 状态（本机） |
|---|---|---|---|
| `baseline-heuristic` | 确定性词面基线，**非模型**（is_model=false） | classification | ready（仅流程验证，不计 G6） |
| `local-hf` | 真实本地 HF 三分类检查点 | classification | **BLOCKED**：无可用三分类本地检查点 |
| `local-hf-span` | 真实本地 token 分类模型（EuroBert 210M） | span | **PASS（真实 E2E）**，见 §4 |
| `openai-compatible` | 真实 OpenAI-compatible HTTP | classification | **BLOCKED**：无用户端点/凭据；dry-run 可预览 request |

## 3. 配置示例
```json
{"model_dir":"D:/models/my-3class","max_length":512,"device":"cpu"}
{"model_dir":"D:/models/eurobert","code_dir":"D:/models/eurobert_code","threshold":0.5}
{"base_url":"https://host/v1","model":"my-model","api_key_env":"MY_API_KEY","timeout":60,"max_retries":2}
```
密钥只从环境变量读取；UI/日志/导出只显示 `key_present`，不输出值。真实外网调用必须 `G_REMOTE=1` 且用户显式确认数据会离开本机。

## 4. 真实本地模型端到端（G6 证据）
- 模型：`V6-P2实际推理_20261204/cn_model_download`（EuroBertForTokenClassification 210M，`output/hallucination_detection_cn_210m`）
- 权重 SHA256：`cdf71e61576b35fec035483173bf01a06106b9844e26136c7b38ea56de006d18`
- 依赖：系统 Python 3.12 + torch 2.15.0+cpu + transformers 4.49.0（独立 ML 解释器；Studio 主进程仍零依赖）
- 数据：`tools/data/span_w02` 30 条 Span 样本
- 直接 Adapter：30/30 成功、4.9s、0.163s/条；引擎字符指标 **P .1500 / R .3288 / F1 .2060**（真实但弱，**不美化、不作模型宣传**）
- Studio Job（`http://127.0.0.1:8814`）：`status=done`，coverage 1.0，30/30，5.53s，preds SHA `9eea19cb…`；日志含“依赖由独立 ML 解释器提供”
- 证据文件：`docs/model_evidence/local_eurobert_e2e.json`、`studio_real_span_job.json`、`preds_local_eurobert.jsonl`
- 复现：`YJ_MODEL_PYTHON=<ml-python> YJ_LOCAL_MODEL_DIR=<model> YJ_LOCAL_MODEL_CODE_DIR=<code> python tools/studio_server.py --port 8814`

## 5. BLOCKED / NOT VERIFIED（诚实）
- `local-hf` 三分类：本机无三分类检查点 + DSH 运行解释器无 torch → **BLOCKED**；代码路径已实现，未用 mock 冒充。
- `openai-compatible` 真实端点：无凭据/端点 → **BLOCKED**；仅做协议单测与 dry-run，不声称远端验收。
- `local-hf-span` 模型不是本项目三态关系模型；它在 Span 任务上是真实推理，但指标弱（F1 .206），**不能作为产品精度结论**。

## 6. CLI
```
python -m tools.model_adapter list
python -m tools.model_adapter status --adapter local-hf-span --config cfg.json
python -m tools.model_adapter predict --adapter local-hf-span --config cfg.json --samples s.jsonl --task span --out preds.jsonl
python -m tools.model_adapter predict --adapter openai-compatible --config api.json --samples s.jsonl --dry-run
```
