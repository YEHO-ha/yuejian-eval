# Version regression: rule-select evidence vs naive first-record (real g05 v4, D40K dev)

Real GPU run (CUDA4, g05_canto_model_v4, positional tristate). Predictions per sample from
`_server_run/run_regionsel.py`. Compare with `python tools/version_regression.py --base examples/regionsel/preds_first.jsonl --new examples/regionsel/preds_rule.jsonl`.

| selection (base → new) | acc | macro-F1 |
|---|---:|---:|
| 总选第一份 (base) | .4945 | .4789 |
| **规则选证据 (new)** | **.9613** | **.9564** |

Transitions (n=4000): **kept 1978 / fixed 1867 / regressed 0 / persistent 155** — 规则选证据修复 1867 条、无一条退化。

Per policy (base → new acc): revision .4969→.9677, region .4963→**.9545**, expiry .4903→.9618.

Interpretation: naive first-record selection is ~chance (version confusion). Deterministic rule
selection (`rule_select`) fixes it end-to-end, including region. Boundary: controlled synthetic,
no natural Cantonese gold; this is a relation proxy (D40K span head weights not on this server).
