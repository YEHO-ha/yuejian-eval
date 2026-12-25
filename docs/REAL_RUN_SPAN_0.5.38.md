# 真实装机端到端（定位侧）· 0.5.38 span_backend（2026-12-25）

出货铁律对 0.5.38 的关系侧已于 r380 补齐（dev2 2800，spans=[] → char_f1=0）。本文件补齐**定位侧**：用 **0.5.38 已装 wheel 的 `span_backend`** 在真实 span 模型 + 真实带字符金标的样本上跑端到端，并做**版本回归**（与旧预测逐 id 比对）。

## 环境
- 服务器 A10（CUDA_VISIBLE_DEVICES=4），torch 2.4.0-nv、transformers 4.51.3；**必须** `PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python`。
- `PYTHONPATH=/tmp/yj_soft/soft038:...`（soft038 = 0.5.38 wheel 离线 `pip install --target`）。
- 真实 span 模型：`/data/audio/yehaochuan/TTS-TraceBench/pretrained/lettucedect-v2-mmbert-base`（ModernBert token 分类，英语/多语 hallucination span）。
- 样本：`/tmp/yj_soft/spanw02/spans_w02_samples.jsonl`（**30 条 shipped 非历史样本**，带 `gold_spans` 字符坐标）；prompt `prompt_qa_prompt_cn.txt`；旧预测 `w02_h0_preds.jsonl`。

## 命令
```
CUDA_VISIBLE_DEVICES=4 PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python \
PYTHONPATH=/tmp/yj_soft/soft038:<v84libs51>:<v84libs> python3 -u _span038.py
```
（用 wheel 的 `span_backend.HFCharSpanBackend` + `char_span_prf` + `validate_spans`。）

## 结果（exit 0）
| 字段 | 值 |
|---|---|
| wheel / backend_module | 0.5.38 / `span_backend`（wheel 根模块） |
| n / status | 30 / completed 30 |
| 预测 span 数 / 坐标非法 | 17 / **0** |
| char TP/FP/FN | 59 / 4 / 14 |
| char **P / R / F1** | **0.9365 / 0.8082 / 0.8676** |
| clean 行（无金标）/ 误报 | 11 / **0 误报**（false_alarm_rate 0.0） |
| **版本回归**：old_f1 vs new_f1 / 变动 id 数 | **0.8676 vs 0.8676 / 0** |

**结论**：0.5.38 wheel 的定位路径在真实模型 + 真实字符金标上端到端跑通，**逐字符坐标全合法**、11 条干净行零误报；且与历史 shipped 预测**逐 id 完全等价**（0 变动）。→ 定位侧「真实装机端到端 + 版本回归」补齐。

## 边界（如实声明）
- 本测试 **仅 30 条 non-history 验证样本**，是 shipped 版本的回归等价验证，不是大规模能力评测。
- 更大规模真实字符结果（已记录，非本次重跑）：**L24 英文** dev AP .5889 / F1 .6091、test AP .559 / F1 .5605、test normal-row FPR .0203 / positive recall .7233（`/tmp/yj_soft/l24/service_card.json`）；**L26 粤语跨度** yue_test 3seed AP .9606+（`/tmp/yj_soft/l26/canto_3seeds.json`，s17 AP .9606/best_F1 .8975/eqFPR5 .7416/miss .0207）。粤语跨度≠自然粤语三态能力；粤语三态正式合格仍=0。
