# -*- coding: utf-8 -*-
import math
import unittest

import numpy as np

from agent.pointcloud_registration import (
    evaluate_rows, rotation_error_deg, translation_error,
)


class P10PointCloudTest(unittest.TestCase):
    def test_rotation_and_translation(self):
        R = np.eye(3)
        self.assertAlmostEqual(rotation_error_deg(R, R), 0.0, places=5)
        self.assertAlmostEqual(translation_error([0, 0, 0], [0.3, 0.4, 0]), 0.5, places=5)

    def test_registration_recall_thresholds(self):
        rows = [
            {"id": "ok", "R_pred": np.eye(3), "R_gt": np.eye(3),
             "t_pred": [0, 0, 0], "t_gt": [0.1, 0, 0], "inlier_ratio": 0.2},
            {"id": "bad", "R_pred": np.eye(3), "R_gt": np.eye(3),
             "t_pred": [0, 0, 0], "t_gt": [1.0, 0, 0], "inlier_ratio": 0.01},
        ]
        out = evaluate_rows(rows)
        self.assertEqual(out["n"], 2)
        self.assertEqual(out["registration_recall"], 0.5)
        self.assertAlmostEqual(out["inlier_ratio"], 0.105)
        self.assertEqual(out["feature_matching_recall"], 0.5)


if __name__ == "__main__":
    unittest.main()
