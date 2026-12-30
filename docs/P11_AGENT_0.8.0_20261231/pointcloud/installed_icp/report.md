# Point-cloud registration

- status: `PASS`
- method: `icp`
- expected pairs: `2`
- processed: `2`

```json
{
  "rows": [
    {
      "id": "open3d-demo-0-1",
      "pred_transform": [
        [
          0.574977107394422,
          -0.46732727152396464,
          0.6715744138883969,
          1.445803347285354
        ],
        [
          0.4499207055150662,
          0.8661741304775723,
          0.21753586375740697,
          -1.0271460728922692
        ],
        [
          -0.683357340242284,
          0.17707699769419136,
          0.7082857891661917,
          1.5863107366130031
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "rotation_error_deg": null,
      "translation_error": null,
      "registered": null,
      "inlier_ratio": 0.76286765,
      "rmse": 0.03136443,
      "feature_matching_recall": true,
      "status": "partial",
      "errors": [
        "NO_REFERENCE_TRANSFORM"
      ]
    },
    {
      "id": "open3d-demo-1-2",
      "pred_transform": [
        [
          0.9554980889390565,
          -0.08308512708259021,
          0.28306437722064953,
          -0.15022070273128424
        ],
        [
          0.08736291395923032,
          0.9961783656171651,
          -0.002501199866521523,
          -0.014189679648955443
        ],
        [
          -0.28177455498776643,
          0.02711951564369789,
          0.9590981307178915,
          0.41460404360425784
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "rotation_error_deg": null,
      "translation_error": null,
      "registered": null,
      "inlier_ratio": 0.97610294,
      "rmse": 0.02137204,
      "feature_matching_recall": true,
      "status": "partial",
      "errors": [
        "NO_REFERENCE_TRANSFORM"
      ]
    }
  ],
  "n": 2,
  "n_rre_rte": 0,
  "n_inlier_ratio": 2,
  "n_feature_matching": 2,
  "inlier_ratio": 0.8694853,
  "feature_matching_recall": 1.0,
  "rotation_error_deg": null,
  "translation_error": null,
  "registration_recall": null,
  "rmse": 0.02636823,
  "definitions": {
    "inlier_ratio": "predicted correspondences with transformed source within threshold / n predicted correspondences; not index overlap",
    "feature_matching_recall": "fraction of evaluated pairs with inlier_ratio > fmr_threshold",
    "registration_recall": "fraction of evaluated pairs with RRE < 5.0 deg and RTE < 0.3 m",
    "rotation_error_deg": "geodesic angle between R_gt and R_pred",
    "translation_error": "Euclidean distance between t_gt and t_pred"
  },
  "thresholds": {
    "inlier_threshold_m": 0.05,
    "fmr_threshold": 0.05,
    "rr_rot_deg": 5.0,
    "rr_trans_m": 0.3
  }
}
```
