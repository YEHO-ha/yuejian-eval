# P12-04 — real Agent scenarios and fair planner comparison

Run: `python -m agent.benchmarks.p12_real_scenarios --out-dir docs/P12_AGENT_1.0.0b1_20261231/scenarios`

All six artifacts are under `scenarios/`; the runner does not use expected-answer
templates to fabricate execution.

| # | scenario | result |
|---|---|---|
| 1 | compare two real probability dumps and inspect degraded samples | COMPLETED; per-model accuracy/F1 plus disagreement and degraded samples |
| 2 | continue from a historical generic run | COMPLETED; reran the same real fixture and reported metric delta |
| 3 | detect data-format incompatibility and fix it | RECOVERED; detected claim/evidence/gold vs text/context/label and reran with explicit field mapping |
| 4 | recover after model/prediction execution failure | RECOVERED; captured `precomputed predictions file not found`, then ran builtin adapter |
| 5 | replan after the user changes the evaluation goal | COMPLETED; relation_eval plan changed to compare plan with binary labels; classification, span and comparison artifacts produced |

## Planner comparison

- `rule`: offline deterministic planner; 5/5 parsed.
- `auto` without an authorized LLM endpoint: honest `rule_fallback_unverified`,
  `llm_calls=0`.
- `llm`: **BLOCKED_NO_AUTHORIZED_LLM_ENDPOINT** — no endpoint configured; no
  static fake LLM response was used.

## Limit

The scenario fixtures are local synthetic/public samples. They demonstrate real
execution and truthful failure handling, not scientific model superiority.
