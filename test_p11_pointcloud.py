# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

import numpy as np

from agent.pointcloud_registration import (as_transform, evaluate_pair, evaluate_rows,
                                           inlier_ratio, rotation_error_deg, translation_error)
from scripts.build_3dmatch_manifest import parse_gt_log


class PointCloudMetricTest(unittest.TestCase):
    def test_rotation_vector_contract(self):
        self.assertAlmostEqual(rotation_error_deg(np.eye(3), np.eye(3)), 0.0)
        self.assertAlmostEqual(translation_error([1, 2, 3], [1, 2, 3]), 0.0)

    def test_geometric_inlier_ratio_is_not_index_overlap(self):
        pred = [[[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
                [[0.0, 0.0, 0.0], [0.1, 0.0, 0.0]]]
        self.assertAlmostEqual(inlier_ratio(pred, pred_transform=np.eye(4), threshold=0.05), 0.5)

    def test_index_correspondences_use_actual_points(self):
        source = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
        target = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 2.0]])
        # The second pair is 1 m apart, so only the first is an inlier.
        self.assertAlmostEqual(inlier_ratio([[0, 0], [1, 1]], source_points=source,
                                            target_points=target, pred_transform=np.eye(4),
                                            threshold=0.05), 0.5)

    def test_missing_correspondences_are_null_not_zero(self):
        row = {"id": "x", "pred_transform": np.eye(4).tolist(),
               "gt_transform": np.eye(4).tolist()}
        out = evaluate_pair(row)
        self.assertIsNone(out["inlier_ratio"])
        self.assertIsNone(out["feature_matching_recall"])
        self.assertIn("NO_PREDICTED_CORRESPONDENCES", out["errors"])

    def test_metrics_aggregate_and_registration_recall(self):
        rows = [
            {"id": "a", "pred_transform": np.eye(4).tolist(), "gt_transform": np.eye(4).tolist(),
             "pred_correspondences": [[[0, 0, 0], [0, 0, 0]]]},
            {"id": "b", "pred_transform": np.eye(4).tolist(), "gt_transform": np.eye(4).tolist(),
             "pred_correspondences": [[[0, 0, 0], [1, 0, 0]]]},
        ]
        result = evaluate_rows(rows)
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["n_rre_rte"], 2)
        self.assertAlmostEqual(result["inlier_ratio"], 0.5)
        self.assertAlmostEqual(result["feature_matching_recall"], 0.5)
        self.assertAlmostEqual(result["registration_recall"], 1.0)

    def test_transform_accepts_3x4_and_flat(self):
        m = as_transform([[1, 0, 0, 2], [0, 1, 0, 3], [0, 0, 1, 4]])
        self.assertEqual(m.shape, (4, 4))
        self.assertEqual(m[2, 3], 4.0)
        flat = " ".join(str(x) for x in np.eye(4).reshape(-1))
        np.testing.assert_allclose(as_transform(flat), np.eye(4))

    def test_gt_log_parser(self):
        text = "0 1 57\n" + "\n".join("1 0 0 0" if i < 3 else "0 0 0 1" for i in range(4)) + "\n"
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as fh:
            fh.write(text)
            path = fh.name
        try:
            pairs = parse_gt_log(path)
            self.assertEqual(len(pairs), 1)
            self.assertEqual(pairs[0]["source_id"], 0)
            self.assertEqual(pairs[0]["target_id"], 1)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
