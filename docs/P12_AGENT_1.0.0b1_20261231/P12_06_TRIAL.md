# P12-06 — independent trial package

Location: `examples/p12_trial/`

## Independence

- No YueJian internal server call.
- No network, GPU, model weights or Open3D requirement for the three scenarios.
- Install from the P12 wheel via `install.ps1` / `install.sh`; run
  `run_trial.py --out-dir trial_out`.

## Three real executable scenarios

1. Text classification on a synthetic claim/evidence fixture; produces real
   accuracy, macro-F1, per-class support and confusion counts.
2. Image anomaly detection from supplied synthetic scores and reference masks;
   computes real image AUROC/AP and records fixture provenance.
3. Point-cloud result evaluation on four synthetic pairs with precomputed
   transforms; exercises valid/full denominators, FMR and official RR status.

All fixtures are marked `trial_fixture=true` and `not_benchmark=true`. They are
not MVTec/7-Scenes/SUN3D/Open3D data and must not be reported as benchmark scores.

## Acceptance

- Windows clean venv: wheel installed; `agent 1.0.0b1`; `../trial` completed.
- Linux server target install: wheel installed; `agent 1.0.0b1`; `trial_out`
  completed.
- Human feedback: **BLOCKED_NO_REAL_PARTICIPANT** — no real participant has
  returned the survey. This is the only blocked part; it is not disguised as
  completed.

See [README.md](../../examples/p12_trial/README.md),
[QUICKSTART.md](../../examples/p12_trial/QUICKSTART.md),
[TASKS.md](../../examples/p12_trial/TASKS.md) and
[feedback_survey.md](../../examples/p12_trial/feedback_survey.md).
