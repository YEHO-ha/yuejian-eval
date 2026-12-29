# P2 通用科研评测（2026-12-29）

## 目标与边界

解除对 YueJian 预设模型、标签和字段的硬编码。任务由本地 JSON 配置声明，支持：

- 数据集路径与字段映射（`fields`）；
- 输入模板（`input_template`）；
- 标签映射（`labels.mapping`）；
- 模型目录与 Adapter（`model.path`，`adapter.type=python|command|precomputed`）；
- 推理参数（`inference`）；
- 评测协议（`protocol.kind=classification|character_span` 及指标）；
- 输出目录（`output_dir` 或 `--out`）。

真实外部任务使用 **RAGTruth**（MIT License，Copyright 2023 Particle Media）：
`examples/ragtruth_generic/` 为其 test split 的 50 行可审计子集（25 个有标注 span、25 个无），
构造脚本为 `_tmp/make_ragtruth_generic.py`（未入库的临时脚本），原始语料仍在私有服务器。
没有新增或改写标签。

合成数据只用于 `test_agent_generic_eval.py` 的功能测试；真实任务结果来自 RAGTruth。

## 实现

- `agent/generic_eval.py`
  - `load_task` 校验 task/kind/dataset/fields/template/labels/protocol/output_dir。
  - `build_adapter` 支持：
    - `builtin:lexical_overlap_classifier`（确定性分类基线）；
    - `builtin:unsupported_ngram_span`（确定性字符定位基线）；
    - `python` Adapter：`predict(rows, task)`，要求 `authorized=true` 且可限制 `adapter_roots`；
    - `command` Adapter：argv 读取 JSONL，要求 `authorized=true`，不走 shell；
    - `precomputed`：读取真实模型已经生成的预测文件（按 id 对齐），不训练、不加载权重。
  - 写 `predictions.jsonl`、`metrics.json`、`run.json`、`report.md`；拒绝非空输出目录覆盖。
  - `run.json` 记录 dataset SHA256、adapter、model 身份、inference、protocol、no_training/network。
- `agent/cli.py` 增加 `generic-eval --config ... --task ... --confirm`。

## 真实任务验证

命令：

```bash
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_cls_model --confirm
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_span_model --confirm
```

真实模型：`lettuce-large`（RAGTruth_Eval，model revision `bbd77832f52f9bd87546a3924c032467921f5c34`）；
预测来自已授权的服务器预计算，repo 不含权重；`precomputed` Adapter 只读取按 id 对齐的预测。

| 任务 | 数据 | Adapter | 指标 |
|---|---|---|---|
| 分类 | RAGTruth 50 行 | lettuce-large 预计算 | accuracy **0.920000**，macro-F1 **0.920000**（faithful 23/25，hallucinated 23/25） |
| 字符定位 | RAGTruth 50 行 | lettuce-large 预计算 | char precision **0.585805**，char recall **0.711712**，char-F1 **0.642650**，exact match 23/50 |

对照（确定性基线，**不是模型能力声明**）：

| 任务 | Adapter | 指标 |
|---|---|---|
| 分类 | lexical_overlap_classifier | accuracy 0.660000，macro-F1 0.648615 |
| 字符定位 | unsupported_ngram_span | char precision 0.040318，char recall 0.955598，char-F1 0.077372 |

完整 `metrics.json` / `run.json` / `report.md` 见 `docs/P2_EVIDENCE_20261229/`。

## 测试

`python -m unittest test_agent_generic_eval`：4 tests OK。
覆盖：分类字段/模板/指标；字符定位指标；Python Adapter + model path；非空输出拒绝。
合成 fixture 只测试代码路径，不作为真实任务成绩。

## 结论与限制

- 通用配置、分类流程和字符定位流程均已在真实 RAGTruth 数据上跑通；真实模型预测可按配置接入。
- 结果仅说明该 50 行子集上的流程和既有 lettuce-large 预测表现，不是 YueJian 粤语模型达标、不是官方 benchmark 复现，也不是模型优越性声明。
- 更大规模评测需用户确认数据范围、模型授权与输出目录后执行。
