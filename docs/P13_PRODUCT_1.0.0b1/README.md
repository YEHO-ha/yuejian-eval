# P13 产品收敛 · 1.0.0b1

本目录记录基于 P11 `0.8.0rc1` / 私有提交 `530f170` 的产品收敛与真实验收。冻结引擎仍为 `0.6.0rc1`，P11 的 `dist_p11` wheel 保留为回滚基线。人读验收报告见 [ACCEPTANCE.md](ACCEPTANCE.md)，机器报告见 [acceptance.json](acceptance.json)，许可与独立候选审计见 [LICENSE_AUDIT.md](LICENSE_AUDIT.md)。

## 交付概况

- 功能台账：`docs/FEATURE_CATALOG.json`，覆盖 `agent/*.py` 与 `tools/*.py`，共 `190` 个模块，`audit.ok=true`。
  - core 33、professional 49、foundation 45、experimental 63（具体计数见台账）。
- 首页三个核心入口：模型诊断、数据诊断、可靠性评测；现有 14 个页面全部保留。
- 新增核心模块：
  - `agent/model_diagnostics.py`
  - `agent/data_diagnostics.py`
  - `agent/data_versions.py`
  - `agent/reliability_eval.py`
  - `agent/provenance.py`
- 可选专项插件：`examples/yuejian_plugin/`，默认关闭，不进入通用 wheel，不绑定内部路径。
- 浏览器点击验收：`tools/ui_click_acceptance.py` + `scripts/p13_acceptance.py`，真实 Chrome headless 点击、截图、trace。
- 测试：`1391` 个 unittest，`OK (skipped=1)`。
- 候选 wheel：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`（1,233,739 B，SHA256 `8f56e40c…a930`），Windows venv 与 Linux `--target` 均已安装并跑通真实数据路径。

## 真实验收结果（本机，2026-12-31）

### 模型诊断

同一数据集：RAGTruth 公开样本 50 条。

| 模型 | 来源 | Accuracy |
|---|---|---:|
| `lettuce-large` | 授权服务器真实预计算（无权重入库） | 0.92 |
| `mDeBERTa-v3-base-mnli-xnli` | 服务器真实本地推理（无训练） | 0.68 |

配对结果：n=50，Δ=-24.0pp，仅 A 对 15 条、仅 B 对 3 条，McNemar p=0.007538。报告见 `acceptance.json` 的 `model_diagnostics`。

### 数据诊断

真实数据集：`examples/ragtruth_generic/ragtruth_generic_dev.jsonl`（50 行）。

- 字段映射自动识别：claim=`text`、evidence=`context`、label=`gold`。
- 发现：2 个近似重复组、10 条冲突信号（数字缺失/低重合），标签分布 25/25。
- 人工复核队列：10 条，已导出 JSONL（`_review/*.jsonl`）。
- 数据版本：生成不可变 manifest，源文件字节未修改。

### 可靠性评测

真实跑 `ragtruth_cls_model`（声明级）与 `ragtruth_span_model`（字符级）两层：

- 声明级：`lettuce-large` accuracy `0.92`（50 条）。
- char precision `0.585805`
- char recall `0.711712`
- char F1 `0.64265`
- 证据分析通过字符级 span 与错误归类字段呈现；缺失层仍明确 `NOT_PROVIDED`，不混填。

## 真实 UI 截图

- `screenshots/01_home.png`：三个核心入口
- `screenshots/02_model_entry.png`：模型诊断入口
- `screenshots/03_model_diagnostics.png`：逐样本/净收益/高置信错误
- `screenshots/04_data_diagnostics.png`：数据诊断与复核队列
- `screenshots/05_reliability.png`：可靠性评测结果

`screenshots/click_trace.json` 记录每一步的页面 id 和结果摘要；截图由真实 Chrome 生成，不是 HTML 模拟。

## 复现

```powershell
python scripts/build_feature_catalog.py --check
python scripts/p13_acceptance.py --config _tmp/p13_accept_config.json `
  --out docs/P13_PRODUCT_1.0.0b1 `
  --server-python _tmp/p13_venv/Scripts/python.exe --server-cwd "$env:TEMP" `
  --model-runs "docs/P2_EVIDENCE_20261229/ragtruth_cls_model,docs/P13_PRODUCT_1.0.0b1/runs/mdeberta_ragtruth50" `
  --dataset ragtruth_dev `
  --reliability-run "docs/P2_EVIDENCE_20261229/ragtruth_cls_model" `
  --reliability-span-run "docs/P2_EVIDENCE_20261229/ragtruth_span_model"
```

## 边界

- 不训练、不下载新模型、不使用未授权 GPU。
- 没有真实参与者时，人工试用仅标记 `BLOCKED_NO_REAL_PARTICIPANT`。
- 缺失置信度输出 `confidence_unavailable`；缺失层输出 `NOT_PROVIDED`；没有质量问题输出 `NO_FINDING`。
- 不公开推送；只同步私有仓库和交接记忆。
