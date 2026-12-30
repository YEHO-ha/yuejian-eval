# YueJian Eval 0.7 User Guide (English)

YueJian Eval is an offline research evaluation tool. It does not train models and does not call paid APIs. It can evaluate other researchers' models, datasets, and metrics.

## 1. Install

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install yuejian_eval-0.7.0rc1-py3-none-any.whl
yuejian-eval --help
```

Run `verify_install` when available and check the wheel and frozen-engine hashes.

## 2. First run: text classification

1. Open **Datasets** and confirm the file is JSONL.
2. Open **Wizard**, choose `text_classification`, and map `text` / `label`.
3. Select `accuracy` and `macro_f1`.
4. For precomputed predictions, choose the `precomputed` adapter. For a local model, configure an explicitly authorized Python adapter.
5. Review the confusion matrix and error examples in **Results**, then export the Markdown report.

## 3. First run: NLI

Choose `nli`, map `premise`, `hypothesis`, and `label`; use `accuracy` / `macro_f1`. Normalize labels to `entailment`, `neutral`, `contradiction`.

## 4. Image anomaly detection

Use real images, an anomaly-score JSONL, reference masks, and heatmaps. Choose `image_anomaly` and metrics `image_auroc`, `image_ap`, `pixel_auroc`, `pixel_ap`, `fpr_at_threshold`, `miss_rate_at_threshold`. The report displays real heatmaps and masks; no placeholder heatmaps are generated.

## 5. Point-cloud registration

Choose `pointcloud_registration`, map predicted/ground-truth transforms or correspondences, and use `inlier_ratio`, `feature_matching_recall`, `registration_recall`, `rotation_error_deg`, `translation_error`. Without real 3DMatch data the status is explicitly `BLOCKED`; synthetic data is never presented as real generalization.

## 6. Common errors

| Code | Meaning | Action |
|---|---|---|
| `MISSING_LABEL` | no label field | re-map `gold` / `label` in the wizard |
| `NO_MASK` | no reference mask | add `mask_path` or use image-level metrics only |
| `MODEL_TASK_MISMATCH` | model/task mismatch | change model or task |
| `PATH_OUTSIDE_ALLOWED_ROOTS` | path outside allowed roots | move the file or obtain admin authorization |
| `BLOCKED_REAL_DATA` | real data unavailable | keep plugin test status; do not substitute synthetic data |

## 7. Reports

Reports include data SHA256, model/prediction provenance, metrics, confusion matrix, error examples, and the commands used. Keep the raw outputs for reproduction.
