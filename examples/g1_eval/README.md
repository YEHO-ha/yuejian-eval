# g1_eval demo（小样例，合成，非真实数据）

用工作台内置三分类评测工具 `g1_eval` 对一份概率 dump 做 macro-F1/accuracy/per-class/混淆/bootstrap 95%CI，并演示**置信闸门**与**claim 污染重叠门**。

- `probs.jsonl`：6 行 `{id,gold,order,probs}`（合成、故意含 3 个错判，便于看指标）。
- `samples.jsonl`：对应 `{id,claim,evidence,gold}`（overlap 用 claim）。
- `claims_ref.jsonl`：参考 claim 集（模拟 CFEVER claims，用于污染重叠门）。

```bash
python -m yuejian_tools.g1_eval --data examples/g1_eval/probs.jsonl \
  --samples examples/g1_eval/samples.jsonl --overlap-ref examples/g1_eval/claims_ref.jsonl \
  --gate 0.6 --out /tmp/g1_report.json
python -m yuejian_tools.g1_eval --selftest   # 确定性自检，无需任何数据
```

> 诚实：样例为**合成**、仅演示 I/O 与指标口径，无科研含义；真实评测须用自然标注数据（见研究仓 R_G1_PROTOCOL）。
