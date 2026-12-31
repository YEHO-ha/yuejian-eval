# Model Card — YueJian v7 pairwise evidence-relation model

> Internal research model used by the YUEJIAN Eval workbench. **Controlled synthetic evaluation only. Not for automated truth adjudication.**

## 1. Overview
- **Name / version**: YueJian v7 pairwise evidence-relation (workbench v1.0.0b4 / Agent 1.0.0b4).
- **Architecture**: two-stage binary decomposition over a multilingual encoder (base `mDeBERTa-v3-base-mnli-xnli`).
  - Stage-1: `insufficient` vs `has-evidence` (probs[1] = P(insufficient)).
  - Stage-2: `supports` vs `refutes` (given has-evidence).
  - Combine: `p_sup=(1-p_ins)·p2[sup]`, `p_ref=(1-p_ins)·p2[ref]`, `p_ins=p_ins`.
  - Routing: `p_ins ≥ threshold` → insufficient, else Stage-2 argmax. Optional auxiliary soft band (`partially_supported`/`partially_refutes`/`abstain`) from continuous scores — annotation only, does not change gold 3-class metrics.
- **Labels (positional, fixed)**: `[supports, refutes, insufficient]` — never map by `config.id2label` (stale in legacy checkpoints).

## 2. Input / Output
- Input: `answer` (claim / hypothesis) + `evidence` (premise text). One sample = one claim–evidence pair.
- Output: relation ∈ {supports, refutes, insufficient}; continuous 3-class score vector; optional band.
- No citation/span capability in this model (relation only). Spans localisation is a separate model line.

## 3. Training data
- Controlled **synthetic** Cantonese tristate derived from the CFEVER relation pool (17,558 claims) and `n05_canto_train` splits.
- support/refute rows from canto train splits; **legal insufficient** built from the *same page, different sentence* (char-3gram Jaccard vs claim ≤ 0.10, len ≥ 10) — NOT donor-swap.
- K1 ≈ 1,104 insuff rows; seed 17; ~6 epochs; per-batch max_length 256.
- Machine weak labels, **not human natural gold**; source Wikipedia (zh-yue) snapshot derivate, CC BY-SA 3.0.

## 4. Evaluation (controlled, non-natural)
| Set | macro-F1 | insuff recall | note |
|---|---|---|---|
| legal Cantonese dev n=123 (multi-seed 17/29/43) | **.8379 ± .0181** | .8929 ± .0292 | vs single 3-class v6 .7758±.0275 |
| Chinese n03_v2 (multi-seed) | **.8276 ± .0063** | .903 | cross-lingual |
| CLI end-to-end canto vs v4 baseline (.6378) | **+20pp** | — | ECE .065, cost ≈2.02× |
| held-out canto split3 dev n=1513 | .7886 | .832 | vs in-domain .7941 (gap −0.55pp) |

Evidence-strength ladder (both axes, incl. Chinese) is monotone: weaker evidence monotonically lowers p(main) and raises p(insufficient) → continuous scores encode graded evidence strength (supports a partially-supported tier; formal 4-class needs human κ≥0.6).

## 5. Intended use
- Offline research / evaluation in the YUEJIAN Eval workbench: evidence-relation verification, calibration, stress testing, version regression.
- Human-in-the-loop triage: flag potentially unsupported/contradicted claims for review.

## 6. Out-of-scope / limitations
- **Not** an automated truth adjudicator; do not use to decide real-world truth, authorship, or AI-generation.
- No natural Cantonese gold (粤语正式合格 = 0); natural R09 = BLOCKED.
- Controlled synthetic data, machine weak labels; `refutes↔insufficient` boundary remains (structural, not fixed by post-hoc).
- Soft bands are auxiliary annotations, not a validated 4-class model.
- Hard invariants unchanged: 六数 40000/40000/14154/5600/3750; EN1·粤0.

## 7. Licenses
See `LICENSE_INVENTORY.md`. Code MIT; base encoder mDeBERTa-v3 (MIT); data CC BY-SA 3.0. Model weights are internal and not publicly redistributed without rights confirmation.

## 8. Provenance
Research repo `yuejian-v7-archive` (private), artifacts under `deepseek_build_v81/EVID_SENS_20261220/service_integration/` (V6_PAIRWISE_MULTI, V7_CLI_MULTISEED, V7_GENERALIZE, V7_STRENGTH_*). Workbench software (private) branch `codex/public-eval-cli`.

## 9. Label-order registry (r59 bug guard)

Two classes of checkpoints exist; pick the right `--label-order`:

| checkpoint class | config.id2label | true order | flag |
|---|---|---|---|
| g05 v4 / v5 (deberta-v2 tristate) | **STALE** (entail/neutral/contradiction) | **POSITIONAL** `[supports, refutes, insufficient]` | `--label-order supports,refutes,insufficient` (default; do **not** use auto) |
| q15 (mDeBERTa-v3, CFEVER) | trustworthy entail/neutral/contradiction | `[supports, insufficient, refutes]` | `--label-order auto` (or explicit) |
| g09 mixed (mDeBERTa, D40K canto) | trustworthy entail/neutral/contradiction | `[supports, insufficient, refutes]` | `--label-order auto` |
| g10 zh-canto mixed (mDeBERTa) | trustworthy entail/neutral/contradiction | `[supports, insufficient, refutes]` | `--label-order auto` |

`--label-order auto` derives positional order from config **names** (verified: q15/mixed CLI acc matches offline). It is **wrong** for stale-config v4/v5 (auto gives acc .333 vs .97 with explicit positional). The CLI default is positional, which is the safe choice for v4/v5.

## 10. Additional checkpoints (r77–r86 registry)

| checkpoint | data | role | label-order |
|---|---|---|---|
| g09 mixed (D40K canto only) | D40K 2081 | canto insuff specialist (collapses on zh) | `auto` |
| g10 zh-canto mixed | D40K 2081 + CFEVER 900 = 2981 | **best 3-class near-miss** (mixed-hard macro .9861±.0038, n348) | `auto` |
| g11 zh-canto + aug (long-pos/partial-neg) | 4562 | partial/long-evidence robust; zh insuff ↓.49 | `auto` |
| g12 zh-canto + zh-insuff upsampled | 5162 | (negative) upsampling not the fix; zh insuff .41 | `auto` |
| g13 zh-canto + long-insuff negatives | 5875 | partial .998±.003/long 1.0; zh insuff .464±.018 | `auto` |

All mDeBERTa-v3 → `--label-order auto` (true order `[supports, insufficient, refutes]`).

## 11. Multi-model composition (per-language routing)

Single mixed model cannot be best on every language/metric at once (g10–g13). Recommended **service-level composition** (`tools/compose.py`, `examples/compose_demo`):
- Chinese → q15-family (zh insuff/relation strong); Cantonese → g10/g11-family (canto insuff/aggregation strong).
- Route by sample `lang`; `--lang-map zh=zh,yue=yue [--lang-key lang] [--default model]`.
- Real demo (q15 zh + g11 canto, n=488): acc **.9201**, macro .8301, insuff F1 **.9739**, missing 0.
- Do **not** add class-level/score stacking (V7 DROP: decision bias, overfits); keep one model per language.
- Controlled synthetic only; not a claim of beyond-native ability or Cantonese qualification.

## 12. Scenario-based routing (V8/V9, r94–r112)

No single checkpoint wins in every regime. Measured (real GPU, official CFEVER test 1266 unless noted) recommended deployment:

| Scenario | Model | How | Result |
|---|---|---|---|
| **Tristate** (must detect insufficient) | **g25** (refutes-oversampled, 28.2k, 39% insuff) | raw argmax; optional `prior_adjust --priors .333,.231,.435 --tau 1.5` | dev2 **.827±.006**; n03_v2 .867±.004; n03_v1 .878±.005; n03_v2b .783±.007 (3 seeds) |
| Tristate, supports recall priority | g22 (no refutes oversampling) | raw argmax | dev2 .828±.006; supports recall 4pp higher, refutes recall 6–11pp lower |
| Tristate, Cantonese legal-insuff priority | **g18** (insuff 50%) | raw argmax | canto hard legal **.848±.015** |
| **Tristate, refutes-heavy audit (high recall)** | **g25** (refutes oversampled) | raw argmax | refutes recall .798/.733/.790 (dev2/n03_v2/v2b) but supports recall −4~6pp; accuracy flat |
| **Binary** relation (best) | **g17** | `tools/prior_adjust.py --insuff-prior 0.1` | test acc **.8752±.0065** (+1.74pp over v4) |
| Binary, single model for both | g18b | `--insuff-prior 0.05` | test acc .859±.004 |
| **Truncated / noisy evidence** | **g17** | raw argmax | partial-evidence insuff **.975±.013** |
| Multi-language | per-language model | `tools/compose.py` | compose demo acc .9201 |

Caveats: semi-natural tristate dev (same-page real alternate sentences, Jaccard≤.10, 75.2% coverage) is **constructed pairing**, not human tristate gold; single domain (zh Wikipedia); no natural Cantonese gold. **Do not claim beyond-native or Cantonese qualification.** Binary/tristate numbers are official-test (real) and semi-natural respectively — keep the distinction.

Tristate scaling note (r154/r155): moving from g18b (10.9k rows) to g22 (25.6k rows: **all** 13451 rel + 10078 legal insuff, 39% insuff, 1370 steps) improved **all four** tristate devs (+1.7–2.4pp, 3 seeds) and binary (+0.5pp). Raising the insuff share to 45% (g23) **hurt** every tristate set (−1 to −2pp) — do not go past ~40%. Longer training (g24, 2000 steps) was mixed (+0.6pp dev2, +1.7pp n03_v2b, −0.5pp n03_v1) and still single-seed. Residual error is supports/refutes confusion, not insufficient detection (insuff recall 92–97%).

Prior correction & refutes bias (r156/r157): post-hoc `prior_adjust --priors .333,.231,.435 --tau 1.5` adds ~+1.1pp average tristate (but −0.3pp on n03_v2 → per-scenario τ; `service_pipeline --priors/--prior-tau` does the same inline). Boosting refutes (g25 oversample / g26 weighted CE) lifts refutes recall +7–12pp but costs supports recall 4–6pp with flat accuracy — use g25 only where refutes recall is the business requirement; the sup/ref tension is a hard boundary of the current recipe.

## 13. Decoding mode matters (r148/r149) — read before reporting any accuracy

A tristate checkpoint scored with 3-class argmax on a **binary** task is penalised whenever it emits `insufficient`.
This is not a small effect: on official CFEVER test (n=1266) the insufficient prediction rate ranges from 0.0% (base)
through 0.4% (v4) and 3.2% (g17) to 8.7% (g18b), 14.5% (g18) and **39.2%** (q15) / 38.6% (g13).

| checkpoint | 3-class argmax | **binary decode** | insuff emitted |
|---|---:|---:|---:|
| base mDeBERTa | .6983 | .6983 | 0.0% |
| v4 | .8578 | .8610 | 0.4% |
| q15_r1 | .5474 | **.6991** | 39.2% |
| g13_aug3 | .5521 | .6817 | 38.6% |
| g18b | .8065 | **.8602** | 8.7% |
| g18 | .7543 | .8499 | 14.5% |
| g17 (3 seeds) | .8639±.0069 | **.8881±.0040** | 3.2% |

Rules:
- Binary task → `labels.decode(order, probs, "binary")` (max over supports/refutes only).
- Tristate task → 3-class argmax.
- Never compare checkpoints across different decoding modes; always state the mode in a report.
- Tristate-trained models (q15/g13) are effectively unusable for binary tasks (39% abstain).



## 14. Span artefacts and their calibration status (V9 L24-L31) — read before quoting a span number

Two Cantonese span sub-tasks ship as **separate artefacts on purpose**: L28/L29 measured that one weight cannot do both
(with the row-level negative loss the numeric-misattribution subset misses 65% of gold spans).

| Artefact | Sub-task | Character level | Row level | Operating point | What NOT to claim |
|---|---|---|---|---|---|
| `A-L0.10` (3-seed, 12000 steps) | version check / general localisation | ECE **.0004** already calibrated; T*=1.45 only lowers NLL .00239 -> .00197 (F1 unchanged) | max-char-prob is **saturated** (69% > .99) -> **do not calibrate**; raw argmax gives acc 1.000 on yue_test | conf .8 -> auto-archive 98.6% at 0 archived errors | no claim of natural Cantonese ability; yue_test/yue_fix are same-generator rows |
| `L27` (3-seed, 12000 steps) | numeric misattribution | T*=0.30 cuts char NLL .00848 -> .00254 and char ECE .0068 -> .0007 (real). **It does NOT raise char F1 at a stable threshold**: at thr .5 char F1 is .7091 with and without the temperature (an earlier `+9pp` came from an unstable argmax threshold and is withdrawn). What it buys is usable HIGH thresholds: at thr .9, T=1 recall collapses (.078) while T=0.30 keeps .81 | row score NOT saturated -> **Platt(a=2.92, b=-1.237)** fitted on group-disjoint val: argmax acc .6713 -> **.8874**, row ECE .2346 -> .0829 | conf .9 -> auto-archive 52.6% at .9716 accuracy (policy choice, no target-domain val exists) | not "calibrated on the target sub-task"; archived rows stay auditable; never quote char-F1 gains as a calibration result |

Rules that came out of the measurements (L30/L31/L33):
- **Pick the threshold AFTER temperature**, and pick it by best F1 on val — a "smallest threshold with normal-row FPR <= 5%"
  rule degenerates to the grid floor because character FPR is already tiny.
- **When the validation F1 curve is a plateau the argmax is not reproducible** (ours spanned 86 of 97 thresholds; the argmax
  landed on .05 in one run and .75 in another). Take the plateau point closest to 0.5 — the temperature fixed point — and
  report the plateau width with any threshold you publish. This is why `span_calib.py` defaults to the plateau rule.
- **Temperature fixes calibration, not F1.** AP is temperature-invariant by construction; at a sane fixed threshold char F1
  barely moves. Do not sell a calibration change as a recognition gain — sell it as NLL/ECE plus usable high thresholds.
- **Check the saturation share first.** If > .99 share is large, a row-level temperature is not identifiable (val NLL just
  decreases as T -> 0) and Platt only "wins" by fitting a separable set; use the character level instead.
- **A multi-feature row head on frozen character models was falsified** (L31, 1 of 18 configs passed a pre-declared bar and
  only as a trade-off; on the misattr artefact best .7115 vs Platt .8862 because a separable in-domain val teaches an
  arbitrary threshold). A real row head needs target-sub-task labels — that is a data gap, not a model-class gap.
