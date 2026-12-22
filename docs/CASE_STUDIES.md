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

## 8. Sampling QA and batch rework (`audit_plan.py` + `service_pipeline.py`)
Random sample audits do not raise accuracy by themselves: on the official test set (989 auto-archived, 8.19% error) auditing 36 items only fixes ~3 errors (.8547 -> .8570). What matters is **detect-then-batch-rework**: 36 audits give ~95% detection; reworking the whole auto-archived batch lifts accuracy **.8547 -> .9157** (ideal full rework .9186).

```bash
python tools/audit_plan.py --auto-n 989 --err-rate 0.0819 --target 0.95 --audited 36
python tools/service_pipeline.py --probs test_probs.jsonl --out pipeline.json --html pipeline.html
```

Rule of three: 300 zero-error samples bound the error rate at ~1% (95% confidence).

## 9. Human-review budget to hit accuracy targets (`human_loop.py --targets`)
| scenario | model-only | .90 | .93 | .95 |
|---|---:|---|---|---|
| official test (binary) | .855–.871 | ~7.6% | ~17.4% | ~25.0% |
| dev2 (tristate) | .815 | 16.2% | 23.9% | >30% |
| Cantonese hard-legal | .919–.934 | — | — | 6.2–7.8% |

Harder scenarios need more human review; tristate costs ~8–9pp more review than binary at the same target. Combined with §7/§8: sampling QA governs the *batch*, budget planning governs the *item*.

## 10. Choosing an operating plan under a target and a work budget (`service_pipeline.py --plan`)
Given a target accuracy and a max human-work fraction, the planner compares five strategies (accept all /
audit-then-rework-if-error / full batch rework / review everything / uncertainty-first item review) and returns
the cheapest feasible one, or `null` when the target is unreachable.

| set | target | budget | recommended | work | acc |
|---|---|---:|---|---:|---:|
| official test | .93 | 25% | human_review_top_uncertain | 19.7% | .9305 |
| dev2 (tristate) | .90 | 20% | human_review_top_uncertain | 16.2% | .9000 |
| Cantonese hard-legal | .95 | 20% | human_review_top_uncertain | 7.8% | .9535 |

On all three sets uncertainty-first item review was the cheapest way to hit the target; sampling QA +
batch rework only wins when the auto-archived batch has a high error rate and batch rework is acceptable.

## 11. Coverage/accuracy frontier with `archive_sweep.py`
`python tools/archive_sweep.py --probs rows.jsonl --mode binary|argmax --targets 0.90,0.95,0.98`
returns, per confidence threshold, how many rows would be auto-archived and how accurate that archived
subset is, plus the largest coverage reaching each target.

| scenario (real probs) | conf | auto-archived coverage | auto-archived accuracy |
|---|---:|---:|---:|
| official test, binary (g17) | .80 | 92.65% | 90.62% |
| official test, binary (g17) | .96 | 71.56% | 95.25% |
| dev2, tristate (g18b) | .80 | 62.29% | 94.27% |
| Cantonese hard-legal (g18)* | .80 | 78.68% | 98.52% |

\* gold is all `insufficient` in that controlled set, so the high archived accuracy is not tristate ability.

Harder scenario → less auto-archiving. In binary mode the margin gate is redundant (`margin = 2·conf − 1`), so `conf` alone drives the frontier.

## Caveats
- Single-seed prediction files unless stated; small n per domain; semi-natural/synthetic sets are constructed, not human gold.
- No claim of beyond-native ability or Cantonese qualification.
