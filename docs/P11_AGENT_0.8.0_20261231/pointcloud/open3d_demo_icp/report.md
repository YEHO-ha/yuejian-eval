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
          0.5389400405199378,
          -0.6228816795822562,
          0.5670699486558103,
          1.7910037804850623
        ],
        [
          0.5378392741079911,
          0.7725712624143497,
          0.3374465940535195,
          -1.1492028348748768
        ],
        [
          -0.6482878355277016,
          0.1231288912615079,
          0.7513749224176792,
          1.5417911372569155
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
      "inlier_ratio": 0.37632339,
      "rmse": 0.03184449,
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
          0.9564929626868388,
          -0.08556561528533396,
          0.2789353569153402,
          -0.14709653325919392
        ],
        [
          0.08979550677490009,
          0.9959622883425425,
          -0.002398997303732903,
          -0.017299299075619796
        ],
        [
          -0.2776035947781541,
          0.027342060549619827,
          0.9603073640627193,
          0.40520863508209093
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
      "inlier_ratio": 0.88601723,
      "rmse": 0.0212184,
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
  "inlier_ratio": 0.63117031,
  "feature_matching_recall": 1.0,
  "rotation_error_deg": null,
  "translation_error": null,
  "registration_recall": null,
  "rmse": 0.02653145,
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
