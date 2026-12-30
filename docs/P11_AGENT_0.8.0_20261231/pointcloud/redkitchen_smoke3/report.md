# Point-cloud registration

- status: `PASS`
- method: `fpfh_ransac`
- expected pairs: `506`
- processed: `3`

```json
{
  "rows": [
    {
      "id": "7-scenes-redkitchen-0-1",
      "gt_transform": [
        [
          0.99692656,
          0.0668735757,
          -0.0406664421,
          -0.115576939
        ],
        [
          -0.0661289946,
          0.997617877,
          0.0194008687,
          -0.0387705398
        ],
        [
          0.041867551,
          -0.0166517807,
          0.998977765,
          0.11487489
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "pred_transform": [
        [
          0.9971404539230591,
          -0.06412482131075273,
          0.039986528256164604,
          0.11051583290478831
        ],
        [
          0.06471920892612466,
          0.9978087740763294,
          -0.013750431712124981,
          0.04918152311711732
        ],
        [
          -0.03901716476236622,
          0.01629900819550774,
          0.9991056016186426,
          -0.1281186809814222
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "rotation_error_deg": 9.02754494,
      "translation_error": 0.34336479,
      "registered": false,
      "inlier_ratio": 0.58061466,
      "rmse": 0.03565321,
      "feature_matching_recall": true,
      "status": "ok",
      "errors": []
    },
    {
      "id": "7-scenes-redkitchen-0-2",
      "gt_transform": [
        [
          0.954999224,
          0.108859481,
          -0.275869135,
          -0.34106056
        ],
        [
          -0.0989491703,
          0.993843326,
          0.0496360476,
          -0.178254668
        ],
        [
          0.279581388,
          -0.02010607,
          0.959896612,
          0.354627338
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "pred_transform": [
        [
          0.9611341319631082,
          -0.09724986775534443,
          0.25838661652084954,
          0.25054114433587904
        ],
        [
          0.11173088007429145,
          0.9928536162987129,
          -0.04192740202292235,
          0.2659596574029467
        ],
        [
          -0.2524626523138597,
          0.06916762121206271,
          0.9651313119791087,
          -0.4354698126252053
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "rotation_error_deg": 33.69160759,
      "translation_error": 1.082392,
      "registered": false,
      "inlier_ratio": 0.01863753,
      "rmse": 0.03974366,
      "feature_matching_recall": false,
      "status": "ok",
      "errors": []
    },
    {
      "id": "7-scenes-redkitchen-0-3",
      "gt_transform": [
        [
          0.931401204,
          0.0994830665,
          -0.350082383,
          -0.276702865
        ],
        [
          -0.137798819,
          0.986681378,
          -0.0862302392,
          -0.481820858
        ],
        [
          0.336851796,
          0.128561345,
          0.932716185,
          0.602912319
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "pred_transform": [
        [
          0.372945376315985,
          -0.4605016939457663,
          0.8055122197444365,
          -1.3503738198207542
        ],
        [
          0.28091415651056506,
          0.8834411911316724,
          0.37499186455683414,
          -0.25183481535627567
        ],
        [
          -0.8843070637264446,
          0.08642830372588012,
          0.45883675240610455,
          0.5100175851884071
        ],
        [
          0.0,
          0.0,
          0.0,
          1.0
        ]
      ],
      "rotation_error_deg": 91.10647633,
      "translation_error": 1.10194933,
      "registered": false,
      "inlier_ratio": 0.0,
      "rmse": 0.0,
      "feature_matching_recall": false,
      "status": "ok",
      "errors": []
    }
  ],
  "n": 3,
  "n_rre_rte": 3,
  "n_inlier_ratio": 3,
  "n_feature_matching": 3,
  "inlier_ratio": 0.19975073,
  "feature_matching_recall": 0.33333333,
  "rotation_error_deg": 44.60854295,
  "translation_error": 0.84256871,
  "registration_recall": 0.0,
  "rmse": 0.02513229,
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
