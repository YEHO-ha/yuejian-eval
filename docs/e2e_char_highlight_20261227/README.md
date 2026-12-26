# 字符高亮（span 定位）真实 E2E｜2026-12-27

> 软件 P0 续接 r614：补齐流水线「**字符高亮**」阶段。复用既有工具 `span_backend.HFCharSpanBackend`（token-classification 真实后端），**不新增 CLI**（工具冻结）。

## 做法
- 后端 `HFCharSpanBackend("/data/audio/yehaochuan/v84work/l05_m1_span_reload")`（ModernBertForTokenClassification，`id2label {0:supported,1:hallucinated}`），真实权重、**device=cuda**。
- prompt 用包内 `yuejian_tools/data/span_w02/prompt_qa_prompt_cn.txt`。
- 案例：**16 条中文 CFEVER**（refutes 8 + supports 8；`answer=claim, evidence=[{text}]`）。

## 结果（真实前向）
- **16/16 status=completed**；**13 个字符 span**，9/16 案例命中；21.35s，**1.334 s/例**。
- span 全部经工具校验 `answer[start:end]==text`（Unicode 码点半开区间），`coverage` 正常。
- 产物：`spans.jsonl`（逐案例 span+prob）、`highlight.html`（自包含，`<mark>` 高亮 13 处）、`highlight_receipt.json`。

## 边界（诚实）
- span 模型为 **zh/en 训练**，案例为**中文**；**非粤语 span 能力声明**，仅证明「装好的 wheel + 真实 span 后端 → 字符级高亮 → 自包含 HTML」链路可跑。
- `min_prob=0.5` 过滤；prob 多在 0.55 附近（该 reload 模型的保守输出），未做阈值调优。
- 仍缺：证据检索（当前 evidence 随案例给）、claim 抽取、多模型对比（下一增量）。

## 复现
```
PYTHONPATH=INST:<libs> python3 _sw_highlight.py   # span_backend 在 wheel 顶层模块
```
