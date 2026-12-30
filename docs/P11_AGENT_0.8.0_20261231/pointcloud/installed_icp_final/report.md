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
          0.5749771073944208,
          -0.4673272715239653,
          0.6715744138883964,
          1.4458033472853566
        ],
        [
          0.4499207055150663,
          0.8661741304775717,
          0.21753586375740783,
          -1.0271460728922737
        ],
        [
          -0.6833573402422842,
          0.17707699769419108,
          0.7082857891661921,
          1.5863107366130043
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
          0.9554980889390571,
          -0.08308512708259051,
          0.283064377220649,
          -0.15022070273128327
        ],
        [
          0.08736291395923067,
          0.9961783656171648,
          -0.002501199866521477,
          -0.014189679648955554
        ],
        [
          -0.2817745549877657,
          0.027119515643697904,
          0.9590981307178919,
          0.41460404360425684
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
