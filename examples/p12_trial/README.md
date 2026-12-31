# YueJian Eval 1.0 Beta — independent trial package

This trial is self-contained: it does not call the YueJian internal server, does
not download model weights, and does not need a GPU.

## Three scenarios

1. **Text model evaluation** — a tiny synthetic claim/evidence classification
   fixture with `supports/refutes` labels.
2. **Image anomaly detection** — synthetic images, reference masks and external
   anomaly scores; the tool reports image AUROC/AP and writes a visual contact
   sheet from the supplied files.
3. **Point-cloud result evaluation** — four synthetic registration pairs with
   precomputed transforms; this exercises the real protocol/denominator core and
   does **not** use Open3D or a real 3D dataset.

All fixture rows carry `trial_fixture=true` and `not_benchmark=true`. They are
for trying the workflow, not for reporting model quality or scientific claims.

## Quick start (Windows PowerShell)

```powershell
.\install.ps1
python examples\p12_trial\run_trial.py --out-dir trial_out
```

## Quick start (Linux/macOS)

```bash
bash install.sh
python3 examples/p12_trial/run_trial.py --out-dir trial_out
```

Open `trial_out/trial_report.md` and `trial_out/trial_result.json`.

## What is blocked

Real human feedback requires a real participant. Until one returns the survey,
the trial status is `BLOCKED_NO_REAL_PARTICIPANT`; this does not block the three
scenario runs above. See `feedback_survey.md` and `LOG_COLLECTION.md`.
