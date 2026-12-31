# P12-01 — metric protocol and denominator audit

Status: **PASS** (regression audit; P11 evidence unchanged)

## Source and method

- P11 run: `docs/P11_AGENT_0.8.0_20261231/pointcloud/redkitchen_506_bounded/`
- `predictions.jsonl` SHA256 and `metrics.json` SHA256 are recorded in
  `P12_01_POINTCLOUD_AUDIT.json`.
- `gt.info` provides the 6x6 covariance blocks for all 506 pairs.
- Recompute uses `agent.pointcloud_registration.evaluate_rows` only; it does not
  rerun FPFH/RANSAC and does not overwrite any P11 file.

## Denominator findings

| item | value |
|---|---:|
| total pairs | 506 |
| pairs with GT transform | 506 |
| pairs with usable inlier-ratio evidence | 371 |
| missing-correspondence rows | 135 |
| full FMR denominator | 506 |
| valid-only FMR denominator | 371 |
| FMR full (156/506) | 0.3083004 |
| FMR valid (156/371) | 0.42048518 |

The historical P11 `feature_matching_recall=0.42048518` is exactly the
**valid-only** rate. The previously unreported full rate is **0.3083004**. The
135 rows are `NO_PREDICTED_CORRESPONDENCES`; they are counted as failures in the
full denominator and are **not** assigned a fabricated inlier ratio.

## Official 3DMatch protocol

- Official RR uses `sqrt(compute_transform_error(gt, covariance, pred)) < 0.2 m`
  with `gt.info` covariance.
- Official RR for this archive: **1/506 = 0.00197628** (denominator 506).
- The MCINet config value `rre_threshold=15` exists but is **not** used for RR
  in its `experiments/TDMatch/eval.py`; it is not labeled official RR here.
- Official FMR is `NOT_COMPUTED_MISSING_CORRESPONDENCES`: P11 saved per-pair
  inlier ratios but not the raw correspondence point arrays. Recomputing it would
  require a separate authorized rerun; no rerun was performed in P12.

## Custom vs official

| protocol | registration recall | threshold |
|---|---:|---|
| custom P10/P11 | 0.00000000 | RRE < 5 deg and RTE < 0.3 m |
| official 3DMatch | 0.00197628 | sqrt(covariance transform error) < 0.2 m |

These are distinct protocols and must not be substituted for one another.

## Other protocol fixes in this pass

- SE(3) validation accepts realistic rounded 3DMatch rotations while rejecting
  non-rigid/non-finite transforms.
- Transform direction (`source_to_target` / `target_to_source`) and units
  (`m`; non-meter inputs fail closed as `UNIT_NOT_METERS`) are explicit.
- Correspondences declare their frame (`raw`, `downsampled`, `manifest_points`)
  so index pairs are never confused with downsampled arrays.
- Generic classification reports total/scored/missing and full-as-wrong
  denominators.
- Span metrics count invalid spans instead of silently skipping them.
- MT09 fixture now includes `labels=["supports","refutes"]`; compare parsing
  propagates labels rather than hardcoding tri-label output.

## Artifacts

- `P12_01_POINTCLOUD_AUDIT.json` — machine-readable audit.
- `test_p12_metrics_audit.py` — regression tests.
- `scripts/p12_audit_pointcloud.py` — reproducible audit script.
