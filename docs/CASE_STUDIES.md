# Case studies — real-data evidence for the workbench tools

These numbers come from **real model predictions on real data** (official CFEVER test, Cantonese hard-legal subset, partial-evidence set, semi-synthetic n03), not fixtures. Reproduce with the JSON files under the research repo `deepseek_build_v81/EVID_SENS_20261220/service_integration/`.

## 1. `stress_report.py` — official CFEVER test (n=1266, g17)
```
accuracy .8547   macro-F1 .8590   Wilson95 [.8342, .8730]
supports P .9113  R .8935  F1 .9023
warning: stress set imbalanced (ratio=1.55) -> single accuracy over-estimates
```
Receipt: `SOFT_STRESS_g17_test.json`.

## 2. `version_regression.py` — v4 → g17 on official test
| | v4 | g17 |
|---|---:|---:|
| accuracy | .8578 | .8547 |
| macro-F1 | .8558 | **.8590** |
| transitions | kept 1022 / fixed 60 / regressed 64 / persistent 120 |

**Verdict: neutral on binary test.** g17's real gains are on Chinese n03, partial evidence and Cantonese legal — not on the official binary test. Receipt: `SOFT_VERREG_v4_vs_g17.json`.

## 3. `version_regression.py` — v4 → g18b on n03 (n=230, 3-class)
| | v4 | g18b |
|---|---:|---:|
| accuracy | .5696 | **.8522** |
| macro-F1 | .5908 | **.8230** |
| transitions | kept 113 / fixed 83 / regressed 18 / persistent 16 |

Receipt: `SOFT_VERREG_n03_v4_g18b.json`.

## 4. `stress_report.py` + `version_regression.py` — partial evidence (n=144, gold all insufficient)
```
g17: accuracy .9931   macro-F1 .9965
v4 -> g17: .0000 -> .9931 (fixed 143, regressed 0)
```
Shows the effect of partial-negative training (v4 never emits `insufficient`). Receipts: `SOFT_STRESS_g17_partial.json`, `SOFT_VERREG_partial_v4_g17.json`.

## 5. Cantonese hard-legal (n=258 = 129 legal + 129 remove)
| model | legal-insuff | remove-insuff |
|---|---:|---:|
| g18 (3 seed mean) | **.8475 ± .0146** | 1.000 |
| g18b | .7855 ± .0096 | 1.000 |

`version_regression` g18→g18b: .9186 → .8915, legal .8372 → .7829, regressed 11 / fixed 4 → **g18b regresses on Cantonese**. Receipts: `SOFT_STRESS_canto_legal_g18.json`, `SOFT_VERREG_canto_g18_g18b.json`.

## 6. Per-domain diagnostic (`V9_DOMAIN_TEST_20261222.json`)
g17 gains on 文化 (+7.6pp) / 工程 (+5.6pp) but loses on 宗教 (−20.7pp) / 世界地理 (−8.9pp). **Do not auto-route by domain** — dev-derived per-domain routing scored .8468 < v4 .8578 on test (see `V9_DOMAIN_ROUTE_20261222.json`).

## 7. Auto-archive + human-in-the-loop workload curve (`annotate_kit auto_archive`)
On dev2 (n=2800, semi-natural tristate, g18b s17), sorting human review by model uncertainty (top1−top2 margin):

| human review | hybrid accuracy |
|---:|---:|
| 0% (model only) | .815 |
| 20% | .916 |
| 30% | .947 |
| 40% | .969 |
| 100% | 1.000 |

And a fixed high-confidence gate `conf≥.9 & margin≥.5` auto-archives **36.1%** of items at **98.4%** accuracy; the same gate gives 96.2% (n03) and 100% (Cantonese hard-legal). This is the operational "AI-first, human reviews the uncertain minority" workflow.

## Caveats
- Single-seed prediction files unless stated; small n per domain; semi-natural/synthetic sets are constructed, not human gold.
- No claim of beyond-native ability or Cantonese qualification.
