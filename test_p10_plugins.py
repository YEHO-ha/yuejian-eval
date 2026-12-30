# -*- coding: utf-8 -*-
"""P10 contract tests: AP/pixel/FPR and point-cloud registration metrics."""
import unittest

from agent.plugins.builtin.plugins import (
    AnomalyDetectionMetricPlugin,
    PointCloudRegistrationMetricPlugin,
)


class P10PluginTest(unittest.TestCase):
    def test_anomaly_ap_pixel_and_threshold_metrics(self):
        # 2 images: one positive, one negative; pixel labels are reference masks.
        pairs = [
            {"id": "a", "score": 0.9, "label": 1,
             "pixel_scores": [0.9, 0.8, 0.1], "pixel_labels": [1, 1, 0]},
            {"id": "b", "score": 0.2, "label": 0,
             "pixel_scores": [0.1, 0.2, 0.05], "pixel_labels": [0, 0, 0]},
        ]
        out = AnomalyDetectionMetricPlugin().compute(pairs, {"threshold": 0.5})
        self.assertEqual(out["n_scored"], 2)
        self.assertEqual(out["n_pixels"], 6)
        self.assertAlmostEqual(out["image_auroc"], 1.0)
        self.assertAlmostEqual(out["image_ap"], 1.0)
        self.assertAlmostEqual(out["pixel_auroc"], 1.0)
        self.assertEqual(out["fpr_at_threshold"], 0.0)
        self.assertEqual(out["miss_rate_at_threshold"], 0.0)
        self.assertIsNotNone(out["pixel_ap"])

    def test_pointcloud_full_contract(self):
        rows = [
            {"id": "p1", "rmse": 0.01, "inlier_ratio": 0.8, "feature_matching_recall": 0.7,
             "rotation_error_deg": 1.0, "translation_error": 0.05},
            {"id": "p2", "rmse": 0.02, "inlier_ratio": 0.6, "feature_matching_recall": 0.5,
             "rotation_error_deg": 10.0, "translation_error": 0.5},
        ]
        out = PointCloudRegistrationMetricPlugin().compute(rows)
        self.assertAlmostEqual(out["inlier_ratio"], 0.7)
        self.assertAlmostEqual(out["feature_matching_recall"], 0.6)
        self.assertAlmostEqual(out["rotation_error_deg"], 5.5)
        self.assertAlmostEqual(out["translation_error"], 0.275)
        self.assertAlmostEqual(out["registration_recall"], 0.5)


if __name__ == "__main__":
    unittest.main()
