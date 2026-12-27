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

## 12. Scenario configuration + per-scenario calibration (`service_config.py` + `service_pipeline.py --config/--temp`)
One JSON drives a whole deployment study: each scenario names its own probs dump, decode mode, thresholds,
optional prior correction and optional temperature.

```bash
python tools/service_pipeline.py --config examples/service_configs_v9.json --sweep --out v9.json --html v9.html
```

Real numbers from the V9 study (single seed, probs produced by the research side):

| scenario | mode | gate | temp | accuracy | auto-archived | archived acc | human |
|---|---|---|---:|---:|---:|---:|---:|
| 中文三态 g25 dev2 (n=2800) | argmax | conf≥.90 & margin≥.50 | 1.0 | .8354 | 48.1% | 96.6% | 1452 |
| 中文三态 g25 n03_v2b (n=600) | argmax | conf≥.90 & margin≥.50 | 1.0 | .7867 | 48.5% | 93.5% | 309 |
| 中文二分类 g17 test (n=1266) | binary | conf≥.90 | 1.0 | .8831 | 87.1% | 91.8% | 163 |
| **粤语 legal g18 (n=258)** | argmax | **conf≥.95** | **0.7** | .9186 | **72.9%** | **99.5%** | **70** |
| 粤语 legal g18, same rows | argmax | conf≥.90 | 1.0 | .9186 | 65.5% | 100% | 89 |
| 中文三态 **g25s4500** dev2 (n=2800×3seed) | argmax | **conf≥.95 & margin≥.00** | 1.0 | .8444 | 52.1% | **95.5%** | 4026 |
| 中文三态 **g25s4500** n03_v2b (n=600×3seed) | argmax | conf≥.95 & margin≥.00 | 1.0 | .8061 | 54.0% | **92.5%** | 828 |
| **粤语真实 123 条 (g25s4500)** | argmax | **conf≥.95 & margin≥.00** | 1.0 | **.8076** | 56.1% | **92.8%** | 54 |
| 粤语真实 123 条 (g25 1500), same rows | argmax | conf≥.90 & margin≥.50 | 1.0 | .7819 | 47.2% | 89.7% | 65 |

**Arm A note (L47).** Upgrading arm A from the 1500-step artifact to `g25s4500_s17` is *not* a drop-in swap: the better-trained model is more confident, so under the old `conf≥.90 & margin≥.50` gate it auto-archived 48%→67% of dev2 while archived accuracy fell **.9632→.9284** — a silent change of operating point. The gate was refitted **per artifact** (declared rule: maximise coverage subject to archived accuracy ≥ .95, fitted on dev2, verified on two holdouts), giving `conf≥.95 & margin≥.00` for g25s4500. On the 123 real Cantonese items the new artifact is +2.57pp macro-F1 (.7819±.0185 → .8076±.0034) and +2.6pp archived accuracy at comparable coverage — but that 123-item delta is **not significant on its own** (McNemar p=.109); the significance rests on dev2. The old configuration stays available as A_legacy.

**Why the temperature matters, and why only for Cantonese.** The Cantonese legal checker is
*systematically under-confident*: its top-1 probability never exceeded **.9265** on that set (p99 .9256),
so a raw `conf≥.95` gate auto-archives **0 of 258 rows** — a confidence ceiling, not a bad threshold.
Held-out (2-fold, no leakage) NLL is minimised at **T≈0.7**; sharpening lifts `conf≥.95` coverage from
0% to **72.9% @ 99.5%** without changing a single argmax decision. The Chinese tristate model needs the
opposite: held-out NLL is already minimal at **T=1.0**, and sharpening drops archived accuracy from 96.3%
to 88–93% — so it stays raw. **Temperature scaling is a per-scenario calibration decision, never a global
toggle.**

Also note the gate semantics: in binary mode `margin = 2·conf − 1`, so a margin gate adds nothing there;
in tristate it is a real second constraint. `--sweep` prints both the exact prefix frontier (`targets`)
and the deployable threshold grid (`table`, identical to `archive_sweep`), so the two tools can never
disagree on the same rows.

Verifying a config before trusting it:
```bash
python tools/service_config.py examples/service_configs_v9.json   # validate + resolved paths
```
(the loader rejects unknown modes, non-positive priors and out-of-range thresholds; 197 unit tests cover
the loader, the temperature transform and the frontier/table agreement.)

## 13. Surface-feature diagnosis of supports↔refutes confusion (`slot_features.py`)
The residual error of the tristate models is almost entirely supports↔refutes. Before paying for new
training, we asked whether cheap surface slots explain it. On dev2 (1400 gold sup/ref rows) the model
flips 13.2% to the wrong side and abstains 16.1%; **flips are asymmetric: supports→refutes 16.5% vs
refutes→supports 8.8%**, the known cost of refutes oversampling.

| feature (claim side unless noted) | rows hit | flip rate | lift vs 13.2% base |
|---|---:|---:|---:|
| negation polarity mismatch (claim vs evidence) | 192 | 15.6% | 1.18× |
| negation only in claim | 96 | 13.5% | 1.02× |
| direction words (increase/decrease/above/below…) | 11 | 27.3% | 2.06× (n too small) |
| comparative words (most/more/among) | 206 | 13.1% | 0.99× |
| claim number missing from evidence | 386 | 14.5% | 1.10× |

Takeaway: surface slots explain almost nothing (1.0–1.2×), and the one feature that lifts (direction
words) is too rare in these infobox-fragment evidences. So **don't bolt surface features onto the model**;
the controllable lever is the class trade-off (g22 for supports recall, g25 for refutes recall, prior τ in
between). Any real gain needs *paired* positive/negative evidence for the same claim or explicit
direction/negation-scope annotation — a single-input probability margin was already falsified (research r168).

The five new features (`neg_claim`, `neg_evidence`, `neg_flip`, `direction`, `compare`) ship in
`tools/slot_features.py`, torch-free and explainable, so the same diagnosis can be re-run on any dump.

## 14. Stratified reliability — accuracy and auto-archive by evidence length (`stratified_eval.py`)
A single global accuracy hides which rows are safe to auto-archive. `stratified_eval.py` joins a probs
dump with the raw rows and reports, per evidence-length bucket: accuracy, auto-archive coverage and
auto-archive accuracy.

```bash
python tools/stratified_eval.py --probs g25_dev2.jsonl --data dev2.jsonl --by len \
       --mode argmax --conf 0.9 --margin 0.5 --out strat.json
```

Real runs (3 seeds averaged for g25; g17 single seed):

| set | len bucket | n | accuracy | auto coverage | auto accuracy |
|---|---|---:|---:|---:|---:|
| dev2 (g25) | 0–50 | 1784 | .8722±.0045 | 52.0% | .9774 |
| dev2 (g25) | 50–100 | 722 | .7525±.0036 | 41.3% | .9304 |
| dev2 (g25) | 100–200 | 237 | .7229±.0268 | 41.9% | .9333 |
| test1266 (g17, binary) | 0–50 | 287 | .9129 | 88.5% | .9252 |
| test1266 (g17, binary) | 50–100 | 475 | .8568 | 85.3% | .9012 |
| test1266 (g17, binary) | 100–200 | 376 | .8963 | 87.0% | .9358 |

Two findings: (a) the fixed gate conf≥.90 keeps **archived accuracy ≥.90 in every stratum with enough
rows**, so the gate does not need per-length retuning for production; (b) the model's own accuracy is
**much lower on 50–200 char evidence** in the semi-natural dev (12–15pp below the <50 char bucket, stable
across seeds), so longer evidence deserves a higher audit rate. The official test shows a much smaller
spread, so this is a property of the constructed dev, not a natural-distribution law. Strata with a
handful of rows (e.g. 4 rows at 400–800 chars) must never be quoted as a result.

## 15. Multi-evidence aggregation: naive pooling fails, `p(insufficient)` selects (`aggregate.py`)
A claim usually arrives with several candidate evidences. `aggregate.py` pools per-evidence probabilities
(mean / max / noisy_or / top1 / weighted). On the 1266-row official test set we gave each claim its own
evidence plus **two distractors drawn from other claims**, scored all 3798 pairs with the tristate model:

| strategy | accuracy |
|---|---:|
| own evidence only (baseline) | **.8507** |
| mean / max / noisy_or / top1 / weighted | **.0118 / .0829 / .0158 / .0829 / .0126** |
| distractor evidence only | .0063 |
| oracle (any item correct) | .8523 |

Naive pooling is catastrophic. The reason is measurable: distractors get **mean p(insufficient)=.919**
versus .101 for the own evidence, and the most-confident item is the own evidence only **8.2%** of the
time — so any confidence-based pooling pushes `insufficient` to the top (the test gold has no
insufficient rows, so everything becomes wrong).

What does work is **select-then-classify**: rank items by `p(insufficient)` (a relevance signal), take the
least-insufficient item and use its own argmax → **.8523**, i.e. the oracle ceiling (+0.16pp over the
single-evidence baseline), and filtering at p(insuff)≤.5 then mean-pooling holds the baseline (.8507).

Caveat: the distractors here are random other-claim evidences, far easier to reject than real retrieval
candidates, so +0.16pp is an optimistic ceiling and must not be sold as a retrieval/aggregation gain. What
the experiment does establish: (1) never pool unfiltered candidates; (2) `p(insufficient)` is a usable
relevance score while max probability is not.

**Re-run with realistic distractors (same wiki page / same topic) — the gain disappears.** We rebuilt the
same experiment drawing the two distractors from *other claims on the same page* (166 groups, mean 7.6
claims each), the closest thing to a real retrieval candidate set:

| strategy | random distractors | same-page distractors |
|---|---:|---:|
| own evidence only | .8507 | .8507 |
| mean | .0118 | .4352 |
| max / top1 | .0829 | .5055 |
| noisy_or / weighted | .0158 / .0126 | .4431 / .4431 |
| distractor only | .0063 | .3171 |
| oracle (any item correct) | .8523 | **.8752** |
| selection R@1 (most confident = own) | .0821 | .3839 |
| select least p(insufficient) then argmax | .8523 | **.8499** |

So under realistic candidates: naive pooling still loses 35–41pp; the `p(insufficient)` selector no longer
beats the single-evidence baseline (.8499 vs .8507, −0.08pp); the own evidence is picked only 38% of the
time. The oracle ceiling rises to .8752 (+2.45pp), which says the headroom is in **evidence selection /
retrieval**, not in the pooling rule. Bottom line for the workbench: ship per-evidence scoring and an
explicit "insufficient / needs human" path; do **not** advertise multi-evidence aggregation as a gain.

## 16. Multi-seed acceptance table (`acceptance.py`)
A service promise ("auto-archive at conf≥.90 stays ≥.90 accurate") must hold **across seeds**, so
`acceptance.py` takes one probability dump per seed per scenario and reports per-seed metrics plus
mean±std, and can render the table as markdown:

```bash
python tools/acceptance.py \
  --scenario "A=$S/s17.jsonl,$S/s29.jsonl,$S/s43.jsonl" \
  --scenario "B=$S/b17.jsonl,$S/b29.jsonl,$S/b43.jsonl" \
  --conf 0.9 --margin 0.5 --mode argmax --out acc.json --md acc.md
```

Real 3-seed run on the shipped models:

| scenario | gate | accuracy | auto coverage | auto accuracy |
|---|---|---:|---:|---:|
| A tristate zh (dev2) | conf≥.90 & margin≥.50 | .8274±.0057 | 48.27%±2.00% | **.9632±.0043** |
| A2 tristate zh (n03_v2b) | same | .7833±.0072 | 48.94%±1.40% | **.9354±.0038** |
| B binary zh (official test) | conf≥.90 | .8881±.0039 | 88.78%±1.32% | **.9196±0.25%** |
| C canto legal (T=.7) | conf≥.95 | .9238±.0073 | 73.00%±0.80% | **.9947±0.01%** |

Every scenario keeps archived accuracy ≥.90 across seeds, so the gate is defensible; the caveats (C's gold
is all insufficient, A/A2 are semi-natural, no cross-decoding comparisons) travel with the table.

## 17. Conflict audit: cheap rules + low confidence as a review queue (`audit_data.py --conflict-report`)
`--conflict-report` flags claim/evidence pairs with three explainable signals (negation polarity opposite,
claim number missing from evidence, lexical overlap < .15). It **never relabels** (a unit test asserts the
input file is byte-identical after the CLI runs).

Measured on dev2 (g25 s17, 1175 sup/ref rows the model also called sup/ref, base accuracy .8426):

| subset | n | accuracy |
|---|---:|---:|
| all rows (base) | 1175 | .8426 |
| negation polarity opposite | 199 | .8241 |
| number missing ≥1 | 319 | .8213 |
| negation opposite **and** overlap < .30 | 113 | .8142 |
| model confidence < .90 only | 709 | .7786 |
| **rule hit and confidence < .90** | **79** | **.7468** |

So single rules are nearly useless as error detectors (≤2pp). The usable form is the *combination*: rows
that trip a rule **and** are low confidence cover 6.7% of cases with a 25.3% error rate — 1.6× the base
error rate — which is what a human-review queue wants. Note the methodological point: the "2.3× negation
enrichment" from the failure catalogue is a *post-hoc* split by known error direction and must not be read
as predictive power. The real errors (argument-role reversal, entity swap) are invisible to these rules.

## 18. Audit queue: rule hit AND low confidence (`service_pipeline.py --conflict-queue`)
`--conflict-queue` (with `--data` for the raw claim/evidence rows) emits the human-review priority queue:
rows that trip a cheap rule **and** whose model confidence is below `--conf`. It reports queue volume, the
error rate inside the queue and the share of the model's errors the queue catches.

> **Correction (2026-12-22, review finding).** Earlier revisions of this section reported 90.82% error
> recall for this queue. That was a **denominator bug**: `total_err` was accumulated only over rows that
> tripped a rule, so the ratio was `errors caught / errors among flagged rows`, not `errors caught / all
> errors`. The function now counts every known-gold row once, reports `unknown` separately, and the
> invariants (single denominator, subset monotonicity vs the confidence-only queue, rates ≤ 1) are pinned
> by `test_queue_invariants.py`. Corrected numbers below; the old 90.8% / 33.2% figures are withdrawn.

dev2, 3 seeds (g25, 2800 rows, 3-class decode): total error rate **.1726±.0070** (461/497/492 errors);
queue = **13.95%±0.88%** of rows, error rate inside the queue **.2775±.0092**, and **true error recall
22.42%±0.95%**.

| queue definition | human volume | error rate in queue | true error recall |
|---|---:|---:|---:|
| confidence < .90 | 51.73% | .2994 | 89.66%±1.90% |
| **rule hit and confidence < .90** | **13.95%** | **.2775** | **22.42%±0.95%** |

Read it as a **volume/recall trade-off, not a free win**: the rules cut the human pile by 3.7× but keep
only ~22% of the errors (vs ~90% for confidence-only). If the goal is "catch most errors", use the
confidence-only queue; if the goal is "spend few minutes and look at the most suspicious rows", use this.

**Cross-set check (official test 1266, binary g17, 3 seeds, binary decode)**: model error rate
.1119±.0048 (148/141/136 errors, acc .8881±.0048); queue covers **1.68%±0.25%** of rows with error rate
.2444 and **true recall 3.56%±1.47%** (confidence < .90 alone: 11.22% volume, 36.17%±2.69% recall). So the
queue is a *pre-screen for a few suspicious rows*, never "catches most errors" — and it is strictly worse
in recall than a plain confidence cut on both sets.

## Caveats
- Single-seed prediction files unless stated; small n per domain; semi-natural/synthetic sets are constructed, not human gold.
- No claim of beyond-native ability or Cantonese qualification.

## 19. Evidence stress kit: type-balanced probes with a fixed denominator (`tools/stress_kit.py`)
`stress_kit` complements the older auto remove/distractor pairs with a **curated, type-balanced** set:
quantity/unit, entity, time, negation, necessary-evidence removal, redundant-evidence removal, synonym paraphrase.
Each row carries `claim / evidence_gold / evidence_probe / expected_probe / note`; `validate` enforces per-category
≥5 pairs and the category→expected-label rule; `score` reports accuracy **per category with that category's full
count as denominator**, counts rows without a prediction as `unknown` (never dropped), and lists the confusions.
`--hold` scores the gold evidence as a fixture self-check.

Shipped set: 42 pairs (7 categories × 6; zh 37 / yue 5), `examples/stress_w03/stress_w03_pairs.jsonl`.
First real measurement (g25 tristate, 3-class argmax, single seed):

| category | n | acc |
|---|---:|---:|
| quantity_unit | 6 | .833 |
| entity | 6 | 1.000 |
| time | 6 | 1.000 |
| negation | 6 | 1.000 |
| **necessary_evidence** | 6 | **.667** |
| redundant_evidence | 6 | 1.000 |
| synonym_unchange | 6 | 1.000 |
| **overall probe** | 42 | **.929** |
| gold evidence (hold/self-check) | 42 | 1.000 |

Reading: paraphrase/redundancy/entity/time/negation perturbations are handled (good for a service that must not
flip on wording), while **dropping a necessary limiting clause is still read as supports in 2 of 6 cases** — the
same insufficiency weakness seen on the relation line, now reproduced on controlled probes. Caveats: engineered
fixtures (not a natural reference), one model/one seed, 6 pairs per class (one pair = 16.7pp), and no human labels
so it does not substitute for the G5 κ work.

## 20. Real span localization: optional native backend + codepoint-safe scoring (`span_backend.py`, `tools/span_probe.py`)
`span_backend.HFCharSpanBackend` wraps any HF **token-classification** model (verified on `lettucedect-v2-mmbert-base`,
i.e. `ModernBertForTokenClassification`) and turns token predictions into **character spans on the original answer**
in Unicode **code point half-open** coordinates. torch/transformers stay an optional dependency (lazy `_load()`), so a
CPU-only offline install still imports and runs everything else. Spans are always validated (`answer[start:end] == text`,
in range, sorted, non-overlapping); a sample the model cannot process is `status="failed"` with a reason — never a
guessed span. Adjacent positive tokens merge when their ranges touch.

Scoring (`tools/span_probe.py score`) is character-level micro P/R/F1 with a **fixed denominator** (every gold row),
`unknown` (no prediction) and `failed` reported separately, plus `clean_rows` / `clean_false_alarm_rows` so a
"no-error" answer cannot be scored as free precision. Also reports per-`source` breakdown.

Verification on this machine (30 engineered Chinese samples, 19 with an injected error, 11 clean; zh 27 / yue 3):
real H0 inference on GPU, 30/30 completed, 0 failed, 17 spans:

| source | n | gold chars | pred chars | P | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| number | 6 | 21 | 10 | 1.000 | .476 | .645 |
| entity | 5 | 16 | 16 | .813 | .813 | .813 |
| time | 4 | 16 | 16 | 1.000 | 1.000 | 1.000 |
| negation | 4 | 20 | 21 | .952 | 1.000 | .976 |
| clean | 11 | 0 | 0 | — | — | — (false-alarm rows 0/11) |
| **micro** | 30 | 73 | 63 | **.937** | **.808** | **.868** |

Reading: date/time and polarity errors are localized well, entity swaps partly, and **short numeric errors are the weak
spot (recall .48)** — consistent with the relation line's number-blindness. No span was emitted on any of the 11 clean
answers (false-alarm rate 0/11). This also proves the codepoint path end to end: every returned span satisfies
`answer[start:end] == span.text`, including a Cantonese sample.

Caveats: samples are **engineered** (injected error strings), not a natural/gold annotation set; one model, one run,
30 rows, 5 source buckets; the localizer's own English benchmark numbers are a different task. The adapter is a
*capability* proof for the workbench, not a claim that natural Chinese character localization is solved.

## 21. Studio local workbench: one offline HTML, five panes, desensitized export (`tools/studio_workbench.py`, W04)
`python tools/studio_workbench.py build [out.html]` emits a **single self-contained HTML file** — no network, no server,
no upload. Panes:

1. **概览** — KPI cards (relation accuracy, 3-class macro F1, char-span F1, unknown+failed, clean false alarms, stress
   accuracy), per-class precision/recall/F1 table, char-span TP/FP/FN table.
2. **样本 · 证据高亮** — one card per sample: predicted spans highlighted with `<mark>` directly in the answer text,
   reference vs prediction chips, status/failure reason, "只看错误" filter.
3. **压力** — per-category stress accuracy plus every pair with its probe prediction (wrong pairs highlighted).
4. **对照** — prediction file A vs B, per-sample, "只看差异" filter.
5. **脱敏导出** — JSON with ids/labels/offsets/metrics only (no question / answer / evidence text) + input SHA-256;
   print/PDF export via the browser.

Local import: pick JSONL files; rows are classified in-browser (`FileReader`) into span sample / span prediction /
stress pair / relation sample / prediction, then "对导入数据重算指标" recomputes relation and span metrics in JS.
There is **no fetch/XHR anywhere** — the only file reads are the ones the user picks.

Built-in dataset is real: W02 30-sample H0 span run (micro **F1 .868**, clean false alarm **0/11**) + W03 42 stress
pairs with real g25 s17 per-pair predictions (**39/42 = .929**), plus a 4-row relation fixture explicitly labelled
"演示夹具，不代表模型性能".

Verification on this machine: Python-side `build` writes 60,638 bytes; structural tests assert no `http://`/`https://`/
`<script src`/`<link `, that the embedded payload parses back, and that the embedded metrics equal the Python ones;
a headless-Edge DOM dump of the rendered page contains the computed KPIs (`86.8%`, `92.9%`, `0/11`), **18 `<mark>`**
highlights and **31** sample cards, i.e. the JS actually ran.

Caveats: relation numbers come from a 4-row fixture (interface check only); the browser import path and the print/PDF
button are exercised manually, not in CI; no server-side sanitization guarantee for arbitrary imports beyond the tested
`sanitize` CLI; the file is a workbench for local review, not a multi-user service.

## 22. First real cross-platform verification, and the packaging bug it exposed (`span_backend.find_examples_root`, 0.3.7 / W01)
Installing the wheel on Linux (Python 3.10.12, glibc 2.35, no network) did what Windows never did: it **failed**.
`studio_workbench build` and `smoke_ci` resolved example data as `<module dir>/../examples`, which does not exist in
site-packages, so both raised `FileNotFoundError`. That is exactly the class of defect a "works on my machine" check
cannot see, and it is now fixed and covered.

Fix: `span_backend.find_examples_root()` resolves in this order — explicit argument → `$YUEJIAN_EXAMPLES` → `<pkg>/data`
→ `<pkg>/yuejian_tools/data` (wheel layout) → `<pkg parent>/examples` (source checkout) → `./examples` → `.` — and a
candidate only counts if it actually contains `span_w02/` or `v7_pairwise/`, so a stray `data/` directory cannot shadow
the real one (that happened during development and is now a test case). The wheel ships the small Studio demo subset
(`yuejian_tools/data/{span_w02,stress_w03}`, ~24 KB, byte-identical copies guarded by a test); the 2.4 MB full example
set stays out of the wheel, and `smoke_ci` prints actionable instructions instead of a traceback when run from a wheel.

Linux results (same wheel, same data):

| 检查 | 结果 |
|---|---|
| `pip install --no-index --no-deps --target` | Successfully installed 0.3.7 |
| 三模块版本 | 0.3.7 / 0.3.7 / 0.3.7 |
| `find_examples_root()` | `…/w037target/yuejian_tools/data` |
| `studio_workbench build` | 60,364 B，span F1 .8676 |
| `span_probe score` | P .9365 / R .8082 / F1 .8676 / clean-FA 0/11（与 Windows 完全一致） |
| 单元测试 | **294 passed**（与 Windows 同数） |
| `smoke_ci`（`YUEJIAN_EXAMPLES` 指向源码 examples） | 26 门全绿 |

Reproducibility note: rebuilding from a fresh clone gives the same size and byte-identical code modules, but the wheel
SHA differs from the shipped one because setuptools stamps file mtimes and we do not set `SOURCE_DATE_EPOCH`; only
`LICENSE` line endings and `RECORD` differ. So "same SHA" is not yet a claim we make — "same content" is, and it is verified.

Remaining W01 gaps: manylinux/actual `pip install` into a venv on Linux (we used `--target` because the box has no
`python3-venv`), macOS untested, and PyPI-style metadata/licence audit.

## 23. One reliability check, three task shapes — and the label-order trap that fired again (`backends.py` + `tools/task_stress.py`, 0.3.8)
A workbench that can only drive one bundled checkpoint is not a workbench. `backends.py` now takes a small config
object and returns an adapter for four families: `mock` (deterministic), `openai` (any OpenAI-compatible endpoint —
the key is read from an env-var **name**, and an inline `api_key` in the config file is rejected), `command` (ANY local
program), and `local` (the bundled HF pairwise adapter).

The `command` backend is the interesting one: one JSON sample in on stdin, one JSON verdict out on stdout. No shell
(argv list only), a wall-clock timeout, output and input caps, and an explicit environment allow-list so the child never
inherits the parent's secrets. It receives **inference fields only** — `gold`, `reference`, sample ids and split never
leave the harness (there is a test that would fail if they did). Every non-clean outcome — timeout, non-zero exit,
non-JSON stdout, a label outside the three allowed ones, a span that is not an exact substring of the answer, an
evidence id that does not exist — comes back as `status="failed"` **with a reason**. A failed backend can never be
mistaken for a confident one.

`tools/task_stress.py` then applies the same reliability question across three task shapes — QA, summary, structured
text (key-value / table records) — with 24 hand-built pairs (`3 supports / 3 refutes / 2 insufficient` each). Scoring
uses a **fixed denominator**: every pair counts, and missing or failed predictions are reported separately and counted
wrong rather than quietly dropped.

Real run (g25 seed 17, 24/24 completed): **overall .9583 (23/24) — qa 8/8, table 8/8, summary 7/8**; the single miss
is one summary `refutes` labelled `supports`.

The honest part: the **first** scoring gave .375, and it was a decoding bug, not a model result. g25's
`config.id2label` reads `entailment/neutral/contradiction`, but this derived model decodes **positionally as
[supports, refutes, insufficient]**. Reading by name swaps refutes↔insufficient — which is exactly what the first
confusion matrix showed (`refutes→insufficient 8/9`, `insufficient→refutes 6/6`) — and produces a fake collapse.
Decoding positionally gives .9583. Both numbers stay in the notes: the .375 is what a plausible-looking mapping
produces, and it is the reason every eval must state its label order before it states a score.

Caveats: 24 constructed pairs, one model, one seed — this proves the harness and the interface work across task shapes,
not that the model generalises to real QA/summary/table traffic. Real corpora for those shapes are the next step.

## 24. Engineering 24 curated pairs is easy; real text tells a different story (120-pair real set, 0.3.9)
The previous round's .9583 came from 24 pairs I wrote by hand. Curated pairs measure the harness; they do not measure
the model. So this round built the same three-shape stress from **real CFEVER train text** — real claims, real evidence
sentences, real human labels — and only changed the *presentation*:

- `qa_short`: the claim's evidence as 1-2 sentences (short answer style)
- `summary_para`: the same page rendered as a paragraph
- `table_kv`: the same sentences rendered as `字段 | 值` rows, with the source sentence kept verbatim as `原文`

120 pairs (40 per shape, 16 supports / 14 refutes / 10 insufficient), 113 distinct pages, all **train** split, each row
carrying `perturbation` + `source_uid` so the label's provenance can be audited. `insufficient` uses the previously
validated construction (same page, different real sentence, char-3gram Jaccard ≤ .10).

Result (g25 seed 17, positional decoding, 120/120 completed): **overall .775 (93/120)** —
`qa_short` **.850**, `summary_para` **.700**, `table_kv` **.775**. By label: supports 40/48 (.833), refutes 28/42
(.667), insufficient 25/30 (.833). Weakest cell: `summary_para` refutes **8/14 (.571)**.

Two things this note is deliberately honest about:

1. **The numbers moved twice, because my corpus was wrong twice.** My first build gave .5917 and a dramatic
   "table supports collapses to .125". Both were artifacts: (a) for some pages I presented a sentence that was *not*
   the claim's evidence, which makes the gold label simply wrong; (b) I truncated **multi-sentence** gold evidence to
   its first sentence, so a claim supported across two sentences looked unsupported. Fixing (a) → .7167; fixing (b) →
   .775, with `table_kv` supports going 4/16 → 12/16. A less careful round would have shipped the .5917 headline.
2. **.9583 → .775 is the real drop**, and it is a presentation effect, not a length effect: premise-length bins all
   sit around .56–.63 in the bad build and the surviving gap tracks shape, not size. The model handles single-sentence
   evidence (.850) better than a paragraph (.700), and structured rendering is still its weakest (.775 with the weakest
   per-label cell), which is exactly the kind of supervision gap the "multi-type / structured evidence" data plan exists
   to close.

Caveats: traditional-Chinese CFEVER text, constructed `insufficient`, one model, one seed, no human spot-check of the
120 labels beyond provenance. This is a real-text harness + an honest baseline, not a generalisation claim.

## 25. The shape gap shrinks when you actually count (600 pairs, 0.3.11)
Sections 23-24 reported .85 / .70 / .775 across qa_short / summary_para / table_kv and I framed it as "presentation
format dominates". Building a 600-pair set (200 per shape, CFEVER **dev+test** pages, 363 pages, page-disjoint from
everything a training arm has seen) changes that conclusion:

| n | qa_short | summary_para | table_kv | overall |
|---|---|---|---|---|
| 120 (train pages) | .850 | .700 | .775 | .775 |
| 120 (dev pages) | .825 | .700 | .750 | .7583 |
| **600 (dev+test)** | **.805** | **.790** | **.820** | **.805** |

At n=120 each shape cell holds 40 pairs, so one pair moves a cell by 2.5pp and the SE is ~3.8pp; the "14pp gap" was
inside the noise band. At n=600 the three shapes are within 3pp of each other and the SE is 1.6pp. So the honest
statement is: **the model is roughly equally mediocre on all three renderings (~.80)**; format is not the dominant axis I
claimed it was, and any mechanism credited with fixing it must be measured on >=600 pairs.

Per-label at n=600: supports 202/240 (.842), refutes 164/210 (.781), insufficient 117/150 (.780) - refutes and
insufficient are the two weak classes, consistently, which is the same insuff<->refutes confusion seen since Q15.

Method note: this set changes nothing about how labels are built (all gold evidence sentences rendered, insufficient =
same-page different-sentence swap), so the revision is about **evaluation power**, not about label quality. 320 tests,
30 smoke gates; the power gate asserts n=600, held-out splits, >=300 pages and SE < 2pp.

## §26 可信度不只是准确率：600 对功效集上的校准与弃权（v0.4.1）

600 对留出集（CFEVER dev+test 句，qa/summary/table 各 200）上，g25 的 accuracy .805、mean confidence .797、**ECE .026**。

| 阈值 | 覆盖率 | 自动准确率 | 送审 | 错误拦截 | ref↔ins 拦截 |
|---|---|---|---|---|---|
| 0.50 | .950 | .821 | 30 | .128 | .094 |
| 0.60 | .853 | .854 | 88 | .359 | .219 |
| 0.70 | .742 | .867 | 155 | .496 | .375 |
| 0.80 | .617 | .892 | 230 | .658 | .531 |
| 0.90 | .350 | .933 | 390 | .880 | .812 |

- 运营结论：conf≥0.80 自动归档 61.7%、其中 89.2% 正确，同时把 65.8% 的错误推进人工队列。
- 分形态 ECE 差 1.6 倍（qa .056 / summary .079 / table .050），准确率却只差 3pp ⇒ **形态影响的是"模型对自己对错的判断"**，
  阈值应按形态分别设。
- 反例：W11 的难负例 margin 模型 accuracy .783、ECE **.120**、mean conf .904 —— 高置信却更常错，
  服务侧最危险的形态（错误会被自动归档出去）。
- 复现：`python tools/calib_report.py examples/stress_tasks/task_pairs_600.jsonl examples/stress_tasks/task_preds_600_g25s17.jsonl --markdown`

## §27 臂×seed 判定工具第一次上岗，就抓出一个真实的方法学缺陷（`tools/ab_seeds.py`, 0.5.13 / r311）

工具本身很小：每臂给多份 dump（每 seed 一份）→ 按 id 把**所有臂的所有 run** 对齐成同一批 items，再算每臂 acc 均值/样本 sd/MDE(3×SE)、每对按 run 配对精确 McNemar、给出 `significant / directional_only / inconclusive / inconsistent` 判定。

把它拿真实实验数据（三臂 × 三 seed 的关系判断 harness）一跑，暴露了两件事：

1. **症状**：`A vs B` 合并 b/c 都很大（b=207/c=86）却判 `inconclusive`，因为每 run 的 acc 忽高忽低、sd 8.6pp。
2. **根因（真缺陷）**：那三个 seed 的 dump 里 **dev 子集根本不同**——每个 seed 训练前都重新 shuffle 了 dev 池再取 1500 条，三个子集只重叠 412 条。于是"seed 方差"里混进了 **dev 抽样方差**，逐 seed 的准确率不可比，跨 seed 配对也只在 412 条交集上有意义。

修正后（dev 切片固定一次、只变训练 seed，各 3 run）：A .7733/.7620/.7580（均值 .7644，sd **0.79pp**）、B −10.80pp（sd 1.05，3/3 run p≈0）、C −8.47pp（sd .85，3/3 run p≈0）。**真实的 seed 离散度是 1.5pp 跨度，不是原先以为的 6pp**——后者大半是 dev 重抽样。

教训（写进工具默认行为与文档）：
- 比较臂之前，**先把所有 run 对齐到同一批 items**；不对齐就报数的工具是危险的。
- 报 seed 方差前，**dev/test 切片必须固定**；否则你量的是抽样噪声。
- 判定要同时看 **每 run 配对 McNemar** 与 **MDE**，只看合并 p 会把"一半 run 反向"的情况说成显著。

复现：`python tools/ab_seeds.py --arm A=a17.jsonl,a23.jsonl,a31.jsonl --arm B=b17.jsonl,b23.jsonl,b31.jsonl --json-out ab.json --md-out ab.md`

## §28 版本回归必须对齐同一批 items（r314 软件）

`tools/version_regression.py` 早期只取两次运行的**交集**再比准确率与翻转，`n` 不一致时也照样输出"提升/回归"。
r311 的教训是：换 seed 会重新抽 dev 子集（3 seed 只重叠 412/1500），跨题集差值没有意义。现在：

- 报告里新增 `coverage`：`base_rows/new_rows/common_ids/base_only/new_only/ids_identical`；
- **id 集不一致时默认 exit 3**，除非显式 `--allow-partial`（此时仍只按交集算，并保留告警）；
- `per_policy` 每行带 `delta`，便于看"整体不显著但单规则显著"的情况。

回归：`test_version_regression.py` 6 测（含 id 集一致/部分重叠/per-policy delta），第 68 道 smoke 门
`version_regression id_slice_guard rc=3/allow_partial rc=0`；`verify_install` 12/12、`portable` 11/11 全通过。
真实数据示例（`examples/regionsel`，n=4000，`ids_identical: true`）：rule 0.9613 vs first 0.4374，regressed=0。
## §29 比检测器：必须给 AP + 等误报点 + 覆盖率（r315 科研反向写回软件）

r315 在**同一个 M1 检查点**上演示了一个会让结论彻底翻转的坑：在 in-domain val 上 best-F1 −0.94pp（判"中性"），
换官方跨域 dev 后免阈值 AP **+10.58pp / best-F1 +12.06pp / 等误报 F1 +11.47pp**，且 **3/3 seed 全胜**。
同时发现两个口径错误，已写进本工作台的对照规范（适用于任何 `paired_test` / `version_regression` / 手写对照脚本）：

1. **阈值选法写反**：等误报点应是"**最小**阈值使 fit 半行级 FPR ≤ 预算"（预算内最大召回），
   不是"最大阈值"。写反会让两边都落到 0.99，得到 F1≈.0003 的**假"持平"**。
2. **覆盖率必须同报**：maxlen 1024 在 dev 上丢掉 6.95% 的行，其中 **26.7% 的正样本行**被整行丢弃
   （丢弃桶正样本占比 46.4% vs 保留桶 9.5%，**4.9× 富集**）；只报 F1 不报覆盖率＝拿"少了四分之一正样本"的成绩单比。
3. **判跨域检测器不得用 in-domain val**：域内天花板（M0 已 .68）会把真实增益压成"中性"。

对照报告的最小三件套：`AP`（免阈值）＋`best-F1`（各自阈值）＋`equal_fpr@预算`（同一误报预算下的召回/F1），
外加 `coverage`（评测行/丢弃行/丢弃桶正样本占比）。同一份读数口径已成为 span 线的默认协议，
对应研究交付 `L04_20261224`（`1cbc685`）、`L05B_20261224`（`4a490d6`）。

## §30 阈值不能跨域搬，温度缩放救不了排序（r317 科研反向写回软件）

服务/工作台里"任何字符分数 ≥ t 就报警"这种单阈值规则，**只在同分布数据上可搬**。r317 实测
（`L10_20261224`，dev_en 上选行级 FPR≤5% 的阈值，原样搬到别的集）：

| 模型 | 集 | 行 FPR | 相对预算 | 行召回 | char F1 |
|---|---|---:|---:|---:|---:|
| M0 | test_official | .0325 | 0.65× | .4121 | .1831 |
| M0 | 合成粤语集 | **.0877** | **1.75×（超报）** | .0547 | .0278 |
| M1 | test_official | .0356 | 0.71× | .6196 | .3970 |
| M1 | 合成粤语集 | **.0058** | **0.12×（几乎不报）** | .0182 | .0125 |

三条可直接照做的规则：

1. **同源切分可以复用阈值**（FPR 落在 0.63×–0.71× 预算内）；**换语种/换域必须用目标域少量带标样本重定**。
   同一阈值在两个模型上错的方向甚至相反（一个超报、一个漏报），不存在"统一阈值"。
2. **温度缩放只修过度自信**：M1 在 dev 上最优 T=0.75，字符级 NLL .15879→.14089（−11.3%），**AP 一点不动**；
   阈值重选后 92.3% 的行预测逐位相同（差的是离散阶梯换档）。**单调校准永远改不了 AP/等误报点/跨域排序**。
   所以：用温度缩放让 `p` 可解释、可做成本收益；**不要**用它当迁移或提分手段。
3. **估计阈值要够样本**（Wilson）：目标域把 5% FPR 估到 ±1pp 约需 **1800** 行正常样本，±2pp 约 **500** 行。
   少于这个量就宣称"阈值已校准"是不成立的。

对应研究交付 `L10_20261224`（`e62ebe1`）。同一条推理也解释了为什么 r315 的后处理实验
（中值/最小连长/补缝）只能值 +0.13pp：**排序不变，指标就不会变**。

## §31 行级门控：用 `max` 就够，别再折腾聚合（r319 科研反向写回软件）

字符级定位器给"每个字符一个分数"，服务/工作台要做的是**行级**决定"这行要不要送人工"。r319 在 dev_en 上把
6 种聚合（`max`、`mean(top3/top5/top10)`、`mean(全部字符)`、`frac(≥0.5)`）放在同一批分数上比（阈值=fit 半满足
行级 FPR 预算的**最低**阈值，指标报 eval 半）：

| 聚合（M1@2048） | 行级 AP | 5% 预算行召回 | 行 FPR | 送审行占比 | 门控后 char F1 |
|---|---:|---:|---:|---:|---:|
| `max` | .6683 | .6436 | .0589 | 14.87% | .6387 |
| `mean(top5)` | .6775 | .6330 | .0531 | 14.22% | .6463 |
| `mean(全部)` | .0953 | .0106 | .0251 | 2.29% | .8933 |

结论与可复用配置：

1. **`max` 与 `top-k` 均值等价**（差 <1pp，属于 r318 定义的运行噪声量级）——不必为选哪个聚合做实验。
2. **"行内平均/命中占比"是错的**：长行里一小段错会被稀释，行级 AP 掉到 .10–.19。
3. **可以直接引用的工作点**：5% 正常行误报 ⇒ **送审 ~15% 的行、覆盖 ~64% 的疑点行、送审行字符 F1 ~.64**
   （全局 .5555）。这比"全量送审"或"魔法 conf 阈值"都有依据，可作为 `service_pipeline` 的默认排队口径。
4. 想再往上走只能换分数（模型/监督），**不是**换聚合——这与 §29/§30 的"排序不变指标不变"是同一条道理。

对应研究交付 `L11_20261224`（`7425765`）与 `L12_20261224`（`f27948e`）。

## §32 温度校准的政策化：固定 T=0.70（仅英文域），跨域必须重拟合（r319-r325 科研反向写回）

L10/L17/L18 三组实验把"温度缩放能干什么"测清楚了，本节把它变成**可执行的政策**，而不是一句建议：

| 集合（M1@2048） | AP(T=1 → T=0.70) | NLL | ECE |
|---|---|---|---|
| dev_official | .5120 → **.5120** | .15096 → .13676（−9.4%） | .0737 → .0485（−34.1%） |
| calib_official（拟合集） | .3474 → **.3474** | .15327 → .13962（−8.9%） | .0739 → .0475（−35.7%） |
| **test_official（纯外推）** | .4233 → **.4233** | .17304 → .16594（−4.1%） | .0741 → .0486（−34.4%） |

三条政策条款（都已落进代码）：

0. ⚠️ **更正（L19，2026-12-24）**：本文原写"英文域固定 T=0.70"**是错的**。同一配方只换训练 seed，calib 拟合的
   T\* 就是 **1.10 / 0.80 / 0.70**（3 seed），把 0.70 硬套到 seed 17 上让 test NLL **恶化 24.4%**。
   正确表述：**T 必须对"具体模型产物 + 具体校准集"拟合一次（`fitted_on` 必须能唯一指认二者），同一产物内部可搬，
   换一次重训就要重拟合。** 下表已按此重写；`calib_policy` 的 T 偏差检查（>0.15 即 HOLD）正是这条的自动卡口。

1. **`service_config` 的场景可声明 `calib` 块**：`{"policy": "fixed"|"refit_required", "domain": "en", "fitted_on": "...", "temp": 0.7}`。
   - `policy: fixed` **只允许** `domain` 在 `FIXED_DOMAIN_OK = ("en",)` 里，且必须给 `fitted_on`（温度来源，可追溯）；
   - 其他语言/域只能 `refit_required`，否则加载时直接报错（"fixed T 只在已验证迁移的域可用"）。
2. **`tools/calib_policy.py` 给出 SHIP/HOLD 判决**：拿真实 prob dump 算 ECE/NLL 在声明 T 前后，
   ECE 至少降 10% 或降到 0.05 以下才 SHIP；声明 T 与本 dump 的 CV T* 差超过 0.15 要报警；跨域直接 HOLD。
3. **报告里必须同时写"不改排序"**：温度只改概率刻度与告警预算，**AP/排序逐位不变**，
   所以任何"提升准确率"的表述都属违规——这条与 §30 的"温度只修 NLL"是同一条铁律的两次独立复现。

诚实边界：以上数字来自**单 seed 单次训练**（§29/r318 已证同 seed 重训不可逐位复现），T=.70 宜由 3 seed 复核后再当常数发布；
三集均为英文 RAGTruth 派生，粤语拟合 T*=1.35 且阈值不可搬（§30）。

### §32.1 软件↔科研口径对齐核验（L20，2026-12-24）

用本工具（`tools/calib_policy.py`）复算科研 L18 落盘的真实逐字符分，验证两条实现路径不分裂：

| 数据 | 本工具 CV T* | 声明 T=0.70 的 NLL | 本工具 ECE（top-label） | 判定 |
|---|---|---:|---|---|
| calib_official（子样 56,332 命中字符） | **0.70** | .15372 → .14023（**−8.78%**） | .0350 → .0037 | **SHIP** |
| test_official（子样 61,435，纯外推） | 0.75 | .17262 → .16528（**−4.25%**） | .0310 → .0045 | **SHIP** |
| test_official 但声明 `domain=yue` | — | — | — | **HOLD**（须重拟合） |

与科研 L18 对照：T* 完全相同（0.70）、calib NLL −8.78% vs −8.9%、**test 外推 NLL −4.25% vs −4.1%**、判定一致。

⚠️ **ECE 绝对值不可横向相减**：本工具的 `lang_calib.ece` 是 **top-label ECE**（最高分标签置信度 vs 该箱正确率），
科研 L18 报的是**正类（span）校准误差**（只对 `p(span)` 分箱）。两者方向一致、绝对值不同，报数必须注明是哪种。

## 24. 真实用户操作回执：自带文件 → 高亮/证据 → 比较 → 导出（scripts/w04_user_receipt.py，W04 收口）
一次完整用户闭环，**从装好的 wheel 0.5.36**（非源码树、中性 cwd、PYTHONPATH=target）跑通并对产物断言：用户自带
3 条样本（refutes span / supports 引用 / insufficient relation-only）+ 两版预测（v1 错关系与错 span，v2 修好但把
insufficient 误判 supports → 1 修复 + 1 回归）。命令四步：yuejian_eval --baseline --html --report md、studio_workbench
sanitize（脱敏 JSON 无正文+输入 sha）、studio_workbench build（离线单文件 62,928 B）。断言全 	rue（scripts/w04_receipt.json）：
html_has_mark / html_has_baseline / html_no_remote / eport_has_metric / stdout_has_regression / sanitize_has_sha
/ sanitize_no_text 等；观测到 s1 span_ok False→True、s2 efutes→supports、s3 elation_ok True→False（回归被正确标出）。
详见 docs/USER_FLOW.md。**边界**：夹具样本仅验流程/接口，**不代表模型性能**；浏览器导入交互与打印属手工验证。

## §33 自然粤语可靠性审计：一条研究轴，五次「科研→软件」闭环（r448–r459，2026-12-26）

问题：自然粤语**没有人工金标**，如何评估"关系模型会不会把明显不相关的同页句对错判成有关（insufficient 误判）"，并把"模型误差"与"候选标签噪声"分开？答案是一条研究轴连着五次科研→软件闭环，全部离线、可复现、单测锁定：

| 闭环 | 科研 | 软件工具 | 随包真实数据复现数值 |
|---|---|---|---|
| 1 | r448 构造"同页异句"候选 + 误判率/噪声分桶 | `robust_screen construct/screen` | 110 条→整体误判 **0.2091**、干净桶 **0.0182**(n55) |
| 2 | r451 服务闸门（conf≥.90 & margin≥.00） | `robust_screen screen --gate-conf/--gate-margin` | 干净桶覆盖 **92.7%(51/55)**、接受集错误 **0%** |
| 3 | r453 跨模型一致性（区分候选集属性 vs 模型） | `cross_model_agree screen`（多 `--probs`） | 214 条→干净桶 FP **3/0/0**；高重叠桶 **≥2 一致 30/89、三模型全一致 17/89** |
| 4 | r455 三 seed 稳健性 | 同上（多 seed 概率） | 干净桶 FP **0.024±0.000**；闸门覆盖 **0.9467±0.0075**、0 错误 |
| 5 | r458 误差定量分解 | `cross_model_agree screen --target g25` | 27 FP = **17 标签噪声 + 10 真误差**（噪声 63%、真 4.67%） |

一条命令即可看到全部（随包真数据）：
```
python -m yuejian_tools.cross_model_agree screen --cands examples/data/cm_cands.jsonl \
  --probs g25=examples/data/cm_probs_g25.jsonl --probs g22=examples/data/cm_probs_g22.jsonl \
  --probs g18b=examples/data/cm_probs_g18b.jsonl --target g25
```

**结论**：该模型在"明显不相关"自然粤语上的表观误判约 **2/3 是候选标签噪声**（多模型一致认为该对其实相关），真模型误差被显著高估；服务闸门在干净桶 ~95% 覆盖、0 错误，seed 稳健。
**边界**：项目为**构造候选、assumed 标签、非金标（`_NOT_gold=true`）**；"相关"为双模型弱代理（g22 有已知 shortcut 风险）。数字仅作可靠性初筛，**不宣称**自然粤语三态能力（自然粤语金标=0、粤语三态合格=0）。一键复现清单见 `docs/REPRODUCIBLE_RESULTS.md`。


## §34 校准主线闭环：从 dev2 短板到 `calib_auto` 场景开关（r468–r473，2026-12-26）

**问题**：某三类模型在部分语料上对 `supports` **过度保守**（证据稀疏/信息框 → 宁可判 insufficient/refutes），拉低 macroF1。能否用无标签手段校正、又不伤已均衡的语料？

| 闭环 | 科研 | 软件工具 | 关键数值（3 seed / 5 集） |
|---|---|---|---|
| 6 (r467) | 定位 dev2 真短板：supports 召回最弱、高重叠实体对调非主源 | `error_attrib` | dev2 supports 召回 **.638**（800→错 265）；refutes 高重叠误判仅 14/600 |
| 7 (r468) | supports 先验 w=2.5 半集验证 | `calib_auto` | dev2 held-out macroF1 **.7872→.8102（+2.3pp）**，supports F1 +5.1pp，refutes 不动 |
| 8 (r469) | 跨集外部留出 | `calib_auto` | 仅欠支持集有效（dev2/n03v2b +2~2.7pp）；高召回集 **有害**（n03v2 −2.5pp）⇒ **否决全局默认** |
| (r470) | 无标签触发代理 | `calib_auto` | `mean_p_supports<0.28` 判"欠支持"，5 集 **5/5** 与真实增益一致 |
| 9 (r472–473) | 多类别对称性 | `calib_auto --down-insufficient` | 抬 insufficient 处处有害；**压 insufficient 最稳健 4/5**；组合部分集协同 |

一条命令（随包真数据）：
```
python -m yuejian_tools.calib_auto --probs examples/data/n05_ref_probs_s17.jsonl --down-insufficient 0.5
```
（n05 `mean_p_supports≈.345 > .28` ⇒ 不抬 supports，仅按需压 insufficient —— 对已均衡集"不乱喂"。）

**结论**：模型"对 supports 过度保守"是**可用无标签先验/阈值校正改善**的现象，但**类别间不对称、且场景相关**——抬某类只在它欠预测时有效、抬 insufficient 永远有害；唯一稳健通用操作是**压过预测类**（`prior_adjust` 式）。`calib_auto` 用 `mean_p_supports` 做**无标签场景开关**，把这条经验固化为可复现工具。

**边界**：5 个集均为**同域子集**（CFEVER/n05 派生，非真正外部语料）、**半自然/机翻弱标**；阈值属经验拟合（有过拟合风险，须按语料复核）。**不宣称**自然粤语三态能力（自然粤语金标=0、粤三态合格=0）。一键复现见 `docs/REPRODUCIBLE_RESULTS.md` 第 6 行。

## §35 校准 + 数据审计一体化工作台 `calib_audit_report`（r468–r481）

把前几轮的**有效插件**串成一份可复现的**离线 HTML 工作台报告**：一次给 `--data` 和若干个 `--probs` 视图，输出

1. **各视图指标**（`error_attrib.diagnose`）：macro-F1 / accuracy / per-class P·R·F1；
2. **label-free 自动校准**（`calib_auto.adjust_probs`）：按 `mean_p_supports<trigger`（默认 .28）决定"是否护栏抬 supports"，报 macro 前后与 Δpp——**场景开关，非全局增益**；
3. **多视图标签噪声分桶**（`error_attrib.triage`，≥2 视图）：correct/recoverable/unstable/hard_representation/suspected_label_noise + `recall_if_exclude_suspected`（一致性=噪声代理，非金标）。

一条命令（随包真数据，英文 n05 refutes 单视图）：
```
python -m yuejian_tools.calib_audit_report --data examples/data/n05_ref_eval.jsonl \
    --probs examples/data/n05_ref_probs_s17.jsonl --label refutes --html r.html
```
三条视图（粤语构造候选池，`--label insufficient`，展示多视图分桶）：
```
python -m yuejian_tools.calib_audit_report --data examples/data/cm_cands.jsonl \
    --probs examples/data/cm_probs_g25.jsonl --probs examples/data/cm_probs_g22.jsonl \
    --probs examples/data/cm_probs_g18b.jsonl --label insufficient --html cm.html
```

**为什么这样做**：r468–r481 的实验反复得到同一个结论——"抬某类"只在**它被欠预测**时有效、**场景相关**（r469 先验 / r472 多类 / r477 训练皆同构），且 dev2 supports 高置信错里约 **28% 疑标签噪声**（低重叠 + 跨 seed 一致判非）。所以交付形态不是"再刷一个分数"，而是**把"何时可信、何时该送审"做成可操作的审计报告**：模型指标、校准决策、可疑标签三件事一页看清。

**边界**：报告只做**与 gold 的重算和一致性分桶**，一致性是标签噪声**代理**、不是金标裁定；示例 `cm_cands` 为**构造的粤语候选池**（gold 全 insufficient，仅演示多视图分桶机制），非自然金标。**不宣称**自然粤语三态能力（自然粤语金标=0、粤三态合格=0）。一键复现见 `docs/REPRODUCIBLE_RESULTS.md`。

## §36 中粤迁移：零样本粤语三态 + 后处理旋钮跨语言验证（r483）

中文三态基座 g25 零样本迁移到**受控/机翻粤语三态 145 条**（n05，N03 转写），3 seed：

| 类 | P | R | F1 |
|---|---|---|---|
| supports | .827 | .915 | .869 |
| refutes | .912 | **.646** | .756 |
| insufficient | .847 | **1.000** | .917 |
| **macro** | | | **.8426 ± .0034** |

- **refutes 召回是迁移短板**；**insufficient 过度预测**（R=1.0，吞边界样本）。
- 后处理旋钮（3 seed）：
  - **仅压 insufficient ×.5 → .8523 (+0.97pp，3/3 同向、sd 不变)=唯一稳健旋钮**；
  - 护栏抬 refutes → +0.15（s29 掉）；抬 refutes+压 insuff → +0.86（sd 升）。
- **与中文 r472"压过预测类最稳健"跨语言一致**；抬欠预测类只在它真欠预测时有边际。

一条命令（`calib_auto` 泛化目标类 + 压 insufficient）：
```
python -m yuejian_tools.calib_auto --probs n05_g25_probs_s17.jsonl --target-class refutes --down-insufficient 0.5
```

**为什么这样做**：迁移价值不应以"再训一个粤语模型"包装，而应把**已验证的后处理校准**用 `--target-class` 表达成通用能力，并在受控粤语上诚实验证其增益（+0.97pp 稳健）。**这是后处理校准，不是模型能力提升**。

**边界**：145 条为**受控/机翻粤语弱标**，非自然金标；规范 3 seed 来自服务臂 g25s4500。**不宣称**粤语三态达标（粤语三态合格=0、自然粤语金标=0）。真正提升粤语需自然粤语数据（G1/Issue#4 缺口）。

## §37 将“压过预测类”接入场景配置（service_config autocalib）

将已验证的稳健旋钮从 CLI 参数提升为**场景配置声明**：配置里写
`json
{scenarios: {A_tristate_zh: {probs: p.jsonl, conf: 0.9, margin: 0.0,
  autocalib: {target: insufficient, down_insufficient: 0.5}}}}
`
service_pipeline --config c.json 在温度/platt 之后自动调 calib_auto.adjust_probs 并写 
ep.auto_calib。边界：后处理校准、**非模型能力**；阈值为启发式，需逐语料校验；依据 r472/r483。

\python -m yuejian_tools.service_config c.json --check-paths
python -m yuejian_tools.service_pipeline --config c.json --sweep
\

## §38 旋钮无伤害审计（knob_audit）

验证旋钮“涨 macro”是否靠拆某类：对推荐的“压过预测类 insufficient”在 dev2×3 与 n05×3 逐类前后对比——均债 +1.29pp、**0 类下跌 >1pp**；dev2 上 supports F1 反升（被 insuff 吞的救回）、refutes 几乎不动。

\python -m yuejian_tools.knob_audit --set n05|examples/data/n05_ref_eval.jsonl|examples/data/n05_ref_probs_s17.jsonl --down-insufficient 0.5
\
边界：后处理旋钮、**非模型能力**；阈值启发式需逐语料校验。依据 r488。

## §39 审计可视化（results_dashboard）

把机器审计 JSON 渲染成**单张自包含 HTML**：每集每类 F1 前后横条、macro Δ、无伤害/有类下跌徽标。无 JS、无外部资源，可直接随参赛材料打开。

\python -m yuejian_tools.knob_audit --set n05|examples/data/n05_ref_eval.jsonl|examples/data/n05_ref_probs_s17.jsonl --down-insufficient 0.5 --out a.json
python -m yuejian_tools.results_dashboard --in a.json --out dash.html
\
实例：6 集(dev2×3+n05×3) 审计 → 12KB 自包含 HTML，均值 +1.29pp、无伤害。


## §40 span 监督密度审计（span_pool_audit）

训 token-classification 前先查“多少是真 span”：M2 净池 25963 行仅 **19.4%** 带 span（narrow_proof 100% / replay 24.5% / SQuAD normal **0%**）——整池训会被 80% 空标签稀释成 all-zero。工具对任意 span 池按桶报承载率并标 diluted（有稀释桶 exit 1）。

\python -m yuejian_tools.span_pool_audit --in m2_net_pool_span_full.jsonl
\
结论：span 监督只取正例桶(5031 行/7882 span)；SQuAD 正常桶不充 span。依据 r496。


## §41 多 seed 结论出货闸（seed_stability）

单 seed 训练 A/B 很容易报出假胜利（r497 +7.2pp）；3 seed 后变成 −1.0pp 不稳定（r498）。本工具把“≥3 seed 且同号且 bootstrap 95% CI 不含 0”做成可执行闸：任一指标不达标即 exit 1。

```
python -m yuejian_tools.seed_stability --in results.json
```

用 r498 真实 deltas [0.0064,-0.0288,-0.0078] → verdict **unstable**、CI[-0.0288,0.0064]跨 0、not shippable。依据 r499。

## §42 span 定位对 context 的依赖审计（span_context_audit）

span 定位（疑点=答案与源文不符的字符）常靠"答案 vs 源文"差异求解。`span_context_audit` 用同一模型在**有 / 无源文 context** 两条件下的预测，算 char-P/R/F1 与 delta，判定分数是否"context 承重"。依据 r502：粤语 span 模型带 context char-F1 .9916，但在无 context 的留出粤语池崩到 .1352（精确率 .073、召回 .979，几乎全标）——**context 是承重件**，.99 不可当纯输入能力。

```
python -m yuejian_tools.span_context_audit --in rows.jsonl [--load-bearing-gap 0.20]
```

行格式 `{"gold":[[s,e]],"with_context":[[s,e]],"without_context":[[s,e]]}`；`delta_F1 >= gap` 判 `context_load_bearing` 并 exit 1，提示"该分数依赖源文"。

## §43 校准服务配方：从概率 dump 一键到可部署闸门服务（`calib_service` 0.5.81/0.5.82，r576–r582）

`calib_service` 把一条"概率 dump"（单模型或多模型/多 seed 集成）一键变成**校准后、闸门化**的可部署服务配方：折外(5 折 CV) 温度 → **在温度缩放后的置信度上**拟合 `conf/margin` 闸门（顺序不可反）→ 输出 service_config + 诚实配方卡 + `recipe.json` + binary 投影。这是把前面 §30/§32/§34 的校准研究**固化成一个可复算、可部署的工件**。

**样本外诚实化（r577→0.5.82）**：闸门覆盖/精度若在拟合集内报会乐观。0.5.82 起默认 `--holdout-frac 0.5`——在 calib 半拟合 T+闸门、holdout 半报**样本外**。真实 CFEVER dev（3seed 集成 binary）：holdout `.950/.9111 @ .90 闸门`（vs calib 内 .958/.9074，Δcov −0.8pp/Δacc +0.4pp）；holdout ECE `.0674→.0340`。→ 非过拟合。

**按域 refit（r582 跨场景）**：同一命令对三场景得到**不同**的 (T, 闸门)：CFEVER 自然 binary `T=1.95`；dev2 半自然三态 `T=1.55、margin≥.40`；n03v2b `T=1.90` —— 实证 `refit_required`：**校准与闸门必须按域重拟合，不可借他域**。

```bash
# 最小可运行示例（合成过度自信数据，确定性可复现）：见 examples/calib_service_demo/README.md
python -m yuejian_tools.calib_service \
  --probs examples/calib_service_demo/probs_s11.jsonl \
  --probs examples/calib_service_demo/probs_s22.jsonl \
  --mode binary --target-acc 0.80 --min-coverage 0.2 --holdout-frac 0.5 \
  --out-config cfg.json --out-card CARD.md --out recipe.json
```

> 诚实：ECE 为折外 CV；闸门覆盖/精度默认 **holdout 样本外**；仍仅**同域**验证，跨异构域须各自域校准集重拟合 T+闸门。合成 demo 数字无科研含义；真实结果见上文与 V9 论文 §5.2。

## §44 本地 checkpoint 适配：把真实权重接进统一评测工作台（`local_checkpoint_backend` 0.5.94，r698）

`local_checkpoint_backend` 把**一个本地 HF checkpoint**（或内置启发式）接进工作台的统一评测口径：产出标准 workbench preds `{id,status,relation,evidence_ids,spans}`，从而 `report`/对比流程对"真实模型"和"离线基线"一视同仁。它让"模型适配"这一软件支柱**可离线、可复现、不依赖远端 API**。

**两种用法**：`--selftest`/`--demo` 用**内置启发式**（离线、零依赖，仅作自检/演示，**不是科研指标**）；`--ckpt <hf_dir>` 用真实 HF 权重（Python 侧如有 torch/transformers 则真跑，否则给出清晰报错）。

**输入契约（samples.jsonl）**：每行需非空 `question`、`answer`、`group_id`、`lang`；**仅关系参考**（无证据/字符定位）时 `evidence_ids:null, spans:null`；预测引用规则——`relation != insufficient` 时 `evidence_ids` 必须非空，`insufficient` 时为空。schema 不符会给出行号级报错。

**真权重端到端（r698）**：真实 HF checkpoint `g25s4500_s17` 在 dev2 的 20 行切片上经工作台统一评测 → `total=20 / coverage=1.0 / macro_f1 .8611`（supports .75 / refutes .833 / insufficient 1.0），直接 acc .9。这是**单 seed、20 行 demo**，用于证明"工作台能接真权重非 mock"，**不是**官方集成指标。

```bash
python -m yuejian_tools.local_checkpoint_backend --selftest
python -m yuejian_tools.local_checkpoint_backend --demo --samples examples/local_checkpoint/rows.jsonl --out preds.jsonl
python -m yuejian_tools.local_checkpoint_backend --ckpt /path/to/hf_dir --samples rows.jsonl --out preds.jsonl
```

> 诚实：`--selftest/--demo` 为启发式自检，**非模型能力**、无科研含义；真实指标见 `R_REAL_CKPT`（单 seed 20 行 demo）与论文 §5。工作台对"真权重/离线基线"统一口径，但不替代官方集成评测。

## §45 G1 三分类评测插件：概率 dump 一键出 macro-F1/CI/闸门/污染门（`g1_eval` 0.5.95）

`g1_eval` 把研究侧的 G1 自然三分类评测协议（R_G1_PROTOCOL）做成**可独立安装的工作台插件**：输入一份概率 dump（`id,gold,order,probs`），一键得到 **accuracy / macro-F1 / per-class P-R-F1 / 3×3 混淆 / bootstrap 95%CI（B=2000，seed 固定、确定性）**，并可选 **置信闸门**（coverage / precision-on-covered）与 **claim 污染重叠门**（exact-dup 与 char-3gram Jaccard≥0.9 的 near-dup 比例）。

```bash
python -m yuejian_tools.g1_eval --data probs.jsonl --samples samples.jsonl \
  --overlap-ref cfever_claims.jsonl --gate 0.6 --out report.json
python -m yuejian_tools.g1_eval --selftest     # 确定性自检，无需数据
```

> 诚实：`--selftest` 为合成自检，非科研指标；真实评测须用**自然标注**数据（G1，Issue#4）。示例见 `examples/g1_eval/`（合成，仅演示 I/O 与口径）。
