# CALIBRATION & SELECTIVE PREDICTION

How to judge whether a model's confidence is trustworthy and whether it is worth shipping an
auto-archive (abstention) rule. All functions are stdlib-only in `tools/lang_calib.py`; the one-command
front end is `tools/calib_check.py`.

## Metrics

- **ECE (10-bin)** — expected calibration error: average |confidence − accuracy| over confidence bins.
  Lower is better calibrated. Answers "do the probabilities mean what they say?".
- **AURC / risk-coverage (`lang_calib.risk_coverage`)** — accept items from highest top-1 confidence down;
  `risk_k = 1 − accuracy(prefix)`; AURC = mean selective risk over all prefixes. Lower = confidence better
  isolates its own mistakes. Compare AURC to base error (1 − accuracy): if AURC < base error, ranking helps.
- **band(τ) (`lang_calib.band`)** — coverage and auto-accuracy of the band `conf ≥ τ` (the service operating point).
- **temperature_cv (`lang_calib.temperature_cv`)** — 5-fold cross-validated temperature scaling; reports honest
  out-of-fold ECE and AURC before/after.

## Two findings that matter (measured on real g25 seeds × v6_canto, n=123)

1. **Confidence is usable for selective risk reduction.** AURC (.10–.12) was well below base error (.20–.24):
   accepting by confidence genuinely lowers the error rate of the auto-accepted slice. So abstention is worth it.
2. **Temperature scaling fixes ECE but does NOT fix ranking.** Temperature keeps each item's argmax (correctness
   unchanged) but the per-item softmax renormalisation can reorder items by confidence, so AURC can even get
   *worse* after temperature (three seeds: ECE .10→.08 but AURC .12→.13). Do not assume "better ECE ⇒ better
   abstention"; if the goal is "look at fewer wrong rows", optimise the ranking/model, not just the temperature.

## Operating point is model-specific

On the three seeds, the τ needed to reach ≥.90 accuracy at ≥.20 coverage differed widely
(τ .80–.92, coverage .37–.70). **Fit the threshold per model on held-out dev** (`lang_calib.run` does the
dev→holdout protocol); do not hardcode one global τ.

## One-command usage

```
python -m yuejian_tools.calib_check --probs probs.jsonl --min-acc 0.90 --min-coverage 0.2 --out cc.json
```

Output (stdout summary + `--out` JSON): `n / acc / ece10 / aurc / base_error / ship / chosen / verdict /
temperature_cv`, plus the full `sweep` and per-fold temps in the JSON.

The verdict is **declared-rule based**: it says `SHIP auto-archive at τ=…` only when some τ actually reaches the
requested accuracy at the requested coverage on the given dump; otherwise it says `DO NOT ship` and shows the best
available band — a real answer, not a silent best-effort choice.

## Threshold transfer & the ship gate

Two follow-up tools turn "a threshold must be fitted and checked" into something you can enforce.

**`threshold_transfer`** — is the threshold stable enough to reuse?
- `within()` splits one dump into dev/holdout many times and reports how often a dev-fitted τ (declared rule) still
  holds on the holdout (`holdout_pass_rate`, `fit_rate`, `median_tau`).
- `cross()` fits τ on one dump and scores it on every other (`--probs name=path` repeated) → a transfer matrix.
- Measured on the three real g25 seeds (n=123): within-seed holdout pass was only **.06 / .50 / .56** (a small dev
  gives false confidence at n=123); across seeds a **conservative τ=.92 transferred to all three**, while a lenient
  τ=.80 fell below .90 on two. → Fit per model on an adequately sized dev; if you must share one τ, take the
  conservative (highest) one and accept lower coverage.

**`service_preflight`** — a config-driven, fail-closed gate.
- For each scenario in a `service_config` (or inline `--probs`), runs the same declared-rule check on that
  scenario's own dump, reports the band its `(conf, margin)` would actually accept, and **exits non-zero if any
  scenario fails** (`--allow-fail` to defer). Wire it into CI so a scenario whose confidence band does not reach the
  required accuracy/coverage on its own data is refused before shipping.
- `verify_install.py` runs it from the **installed wheel** on a packaged demo (`data/preflight_demo.json`, three real
  Cantonese-legal dumps): at `--min-acc 0.85` all three reach a band (`all_pass=true`); at `.90` they fail — the
  difference is locked by tests.

## Boundaries

- Diagnostics are cross-domain demonstrations unless stated; they are **not** capability claims and do not promote
  any model. Small-n results (n=123) need MDE/CI before any "no difference" claim (see `tools/power.py`).
