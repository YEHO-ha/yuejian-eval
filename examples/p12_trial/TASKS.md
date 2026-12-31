# Trial tasks

| # | Scenario | What to do | Expected artifact |
|---|---|---|---|
| 1 | Text model evaluation | Run `run_trial.py` and inspect `trial_out/text/metrics.json` | accuracy / macro-F1 and per-class counts |
| 2 | Image anomaly detection | Inspect `trial_out/trial_result.json` image section and the fixture images/masks | image AUROC / AP and clear fixture disclaimer |
| 3 | Point-cloud result evaluation | Inspect `trial_out/trial_result.json` point-cloud section | n, valid/full denominator, FMR full/valid, custom/official RR status |

Please note any confusing label, missing instruction, install error, or result
that looks fabricated. Do not treat synthetic fixture scores as model quality.
