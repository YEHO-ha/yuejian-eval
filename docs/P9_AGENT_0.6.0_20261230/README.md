# P9 — Evaluation Agent 0.6 泛化能力与产品成熟度建设

Baseline: P8 private archive `9268e6a`, Agent `0.5.0`, package `0.6.0rc2`.
P9 candidate: Agent `0.6.0`, package `0.6.0rc3`, branch `feature/evaluation-agent-0.6.0`.

## Scope and honest status

| Item | What was delivered | Status |
|---|---|---|
| P9-01 | Ten P8 failure repairs: compare model promotion, binary relation projection, context inheritance, task/tool mismatch, exact rerun | PASS (10/10 reruns completed) |
| P9-02 | Structured intent/task graph/plan schema, context management, tool retrieval, compare guard, 120-task independent challenge, 30-task fair comparison set | See `P9_02_*` (honest planner-specific rates) |
| P9-03 | Six plugin categories, registry, manifests, contract tests, no frozen-engine edits | PASS |
| P9-04 | JSONL/JSON/CSV + optional Parquet/HF, six model-access adapters, deny-by-default custom code | PASS (optional deps blocked explicitly) |
| P9-05 | RAGTruth real closed loop, ToxicSpans real char-span baseline, E–G plugin validation | PARTIAL: 2 real datasets / 1 external pretrained model; A/B/E/F/G datasets missing -> BLOCKED |
| P9-06 | Traceable RAGTruth/ToxicSpans diagnostics, image/point-cloud plugin contracts, association-not-causation policy | PASS with image/pointcloud data blocked |
| P9-07 | Studio 14 pages, plugin manager, task wizard, field mapping, compatibility/GPU/metric display | PASS (local server tests) |
| P9-08 | Installer, dependency list, tutorials, SHA256, install end-to-end | PASS (see install evidence) |
| Human trial | No real participants available | BLOCKED |

## Files

- `P9_01_RERUN_RULE.json`, `p9_01/P9_01_RERUN_4B.json`: exact P8 failed tasks rerun.
- `P9_02_CHALLENGE_RESULT_*.json`: planner challenge results.
- `P9_03_PLUGINS.json`: plugin registry/manifests.
- `P9_04_ADAPTERS.json`: dataset/model adapter matrix.
- `P9_05_EXTERNAL_GENERALIZATION.json`: A–G resource and metric evidence.
- `P9_06_RESEARCH_DIAGNOSTICS.json`: traceable diagnostics.
- `P9_07_STUDIO.json`: 14-page Studio evidence.
- `P9_08_INSTALL.json`, `P9_08_SHA256.txt`: wheel/install evidence.

## Important boundaries

- The RC7 frozen engine files were not edited. Package/Agent versions advance independently.
- Missing external datasets (AG News, MNLI/XNLI, CIFAR-10, MVTec AD, 3DMatch) are recorded as `BLOCKED`, not replaced with synthetic substitutes.
- All percentages are measured plan correctness on the named challenge; they are not claims about YueJian model quality.
- Human trial is `BLOCKED` until real participants are available.
