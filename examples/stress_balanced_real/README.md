# Balanced 3-class stress (real D40K, g05 v4)

900 pairs (300 supports / 300 refutes / 300 insufficient), `imbalance_ratio=1.0`.
Real GPU run (g05_canto_model_v4). Report via `python tools/stress_report.py examples/stress_balanced_real/preds_balanced.jsonl`.

| metric | value |
|---|---|
| accuracy | .9733 (Wilson [.9606,.9820]) |
| macro-F1 | .9733 |
| supports F1 | .9724 |
| refutes F1 | .9592 |
| insufficient F1 | .9882 |

Construction: supports/refutes from real D40K dev rows with rule-selected applicable evidence; insufficient = same-claim evidence removed (`（无提供证据）`). Insufficient is *remove-stress* (easy) — this is an upper bound for "rule-select + easy-insufficiency", not natural robustness. Boundary: controlled synthetic, no natural Cantonese gold.
