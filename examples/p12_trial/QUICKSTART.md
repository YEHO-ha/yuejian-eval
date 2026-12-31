# Quickstart

1. Install the wheel from `dist_p12/` (or run `install.ps1` / `install.sh`).
2. Run:
   - Windows: `python examples\p12_trial\run_trial.py --out-dir trial_out`
   - Linux/macOS: `python3 examples/p12_trial/run_trial.py --out-dir trial_out`
3. Read `trial_out/trial_report.md`.
4. Fill `feedback_survey.md` and return it with `trial_out/trial_result.json`
   and any error logs described in `LOG_COLLECTION.md`.

No server, network, GPU, or model download is required. All fixtures are
synthetic and marked `trial_fixture=true` / `not_benchmark=true`.
