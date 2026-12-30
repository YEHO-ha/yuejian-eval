# P10-05 Point-Cloud Real-Data Intake Contract

Status: **BLOCKED** — no real 3DMatch/3DLoMatch or other legal registration
dataset is present in the searched environment.

## Why this is not a synthetic test

The plugin contract and metric code are tested with deterministic fixtures, but
a synthetic point cloud cannot prove real registration generalization.  Until a
legal real dataset is supplied, P10-05 must remain BLOCKED and must not report
real registration metrics.

## Minimal accepted input

A JSONL file with one registration pair per line:

```json
{
  "id": "pair-0001",
  "pred_transform": [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],
  "gt_transform": [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],
  "pred_correspondences": [[0, 10], [1, 11]],
  "gt_correspondences": [[0, 10], [1, 11]]
}
```

Required for metrics:

- `pred_transform` and `gt_transform`: 4x4 row-major transforms;
- optional `pred_correspondences` and `gt_correspondences`: zero-based index pairs.

## Required source evidence

Before running, record:

- dataset name and official split;
- license and download/authorization evidence;
- SHA256 of the input file;
- provenance of the predicted transforms/correspondences;
- whether the metric is computed against the official evaluator.

## Metrics implemented by the plugin

- Inlier Ratio;
- Feature Matching Recall;
- Registration Recall (rotation < 5 degrees, translation < 0.3 m, matching
  the MCINet thresholds recorded in P10-05);
- rotation error in degrees;
- translation error.

## Current evidence

- `P10_05_POINTCLOUD.json`: status BLOCKED, plugin contract PASS.
- `P10_05_DATA_AUDIT.md`: searched roots and empty result.

No synthetic point cloud is used as a substitute.
