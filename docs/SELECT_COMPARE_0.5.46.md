# service_select_judge 0.5.46 — 外部选择器对比可视化（模型适配 → 可分享 HTML）

## 为什么
`service_select_judge` 原先把 rel/span 两类 K-证据压力曲线的**聚合臂**（oracle/all_mean/selected-coverage）画成离线 HTML。研究 RERANKER2_20261225 训练了一个重排器，其选择能力（真实大池检索）比训练无关覆盖度高约 +5pp。要把它变成**能演示/参赛的图**，需要让可视化支持**注任意外部选择器**。

## 做什么（新增，向后兼容）
- 新增 `--rel_scores name=path.jsonl`（可重复，`{id,scores[]}` 每候选分数）；每个外部选择器作为**额外曲线 + 表格列**，与覆盖度基线/oracle/all_mean 并排，同一离线 HTML（内联 SVG）。
- 外部选择用 `rerank_select.evaluate` 同口径（selector_acc / selected）；图仍只含曲线数值、不含原文。
- 不给 `--rel_scores` 时行为与 0.5.44 完全一致（旧测试全过）。

## CLI
```
python tools/service_select_judge.py --rel_dump bigpool_dump.jsonl --rel_scores rerank2=scores.jsonl --K 1,2,3,4,5 --out cmp.html
```

## 真实模型端到端（0.5.46 实测）
- 服务器用 `rerank2_s17`（真实训练重排器）为 600 行大池 dump 生成每候选分数；
- 本机**装好的 0.5.46 wheel** 消费该分数 → 离线 HTML：
  K5：oracle .8083、all_mean .3583、coverage selected .6317 / selacc .505、**ext(rerank2) selected .635 / selacc .585**（K2 .668/.650）。
  = 研究 RERANKER2_20261225 v2_s17(.5867/.6317) 逐位吻合 ⇒ "训练重排器→适配层→服务可视化"闭环、可分享。
- 实物：`SELECT_COMPARE_0.5.46/select_compare.html`（README 在同目录）。

## 测试
`test_service_select_judge.py` 新增外部选择器测试（=覆盖度时逐值相等 + 渲染含 `sel:` 系列）；全量单测 **840 通过**。wheel 803449B SHA256 3B606E36…。
