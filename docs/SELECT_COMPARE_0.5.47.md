# service_select_judge 0.5.47 — 选择器对比小结 + 集成 listwise 重排器

## 增量
1. **选择器对比小结**（`selector_summary`）：在 K=Kmax 给出每个选择器（coverage 基线 + 所有注入的外部选择器）的 `selector_acc / selected_acc / Δselacc vs coverage`，标 best，渲染进 HTML 并写入 `--json_out`。多选择器一眼看相对增益。
2. **集成 r419 listwise 重排器（LISTWISE_20261226，有效机制）**：`--rel_scores` 可重复，注入 v2 逐点 + listwise 两臂，生成三臂对比 HTML。
- 向后兼容：无外部选择器时小结不出、行为同旧版。

## 真实模型端到端（0.5.47 实测，600 行大池 dump，g25 判关系）
本机装好的 0.5.47 + 服务器两个真实模型分数（`rerank2_s17` 逐点、`list_s17` listwise）→ HTML 小结（K=5）：
| 选择器 | selector_acc | selected_acc | Δ vs coverage |
|---|---|---|---|
| coverage（训练无关） | .505 | .632 | 0 |
| rerank2（v2 逐点） | .585 | .635 | +.080 |
| **listwise（r419）** | **.617** | .637 | **+.112（best）** |
| oracle | .808 | — | — |
⇒ 展示"coverage → v2(+8pp) → listwise(+11.2pp) → oracle .808"的完整研究进展；用正式发布包 + 真模型可分享。

## 测试
`test_service_select_judge.py` 扩到 6 测试（小结结构/K/Δ=0/HTML 含小结）；全量单测 **841 通过**。wheel 804098B SHA256 F403C87A…。实物：`SELECT_COMPARE_0.5.47/{select_compare.html,.json,rerank2_s17_scores.jsonl,list_s17_scores.jsonl,README.md}`。
