# -*- coding: utf-8 -*-
"""P12-01 regression tests: protocols, denominators, MT09, and metric helpers."""
import json
import math
import os
import shutil
import tempfile
import unittest

import numpy as np

from agent.generic_eval import _classification_metrics, _span_metrics
from agent.multiturn import load_cases, run_cases
from agent.pointcloud_registration import (
    evaluate_pair, evaluate_rows, official_transform_error, validate_se3)


def _identity():
    return np.eye(4).tolist()


class PointCloudProtocolTest(unittest.TestCase):
    def test_se3_validation_accepts_rounded_rotation(self):
        R = np.array([[0.99692656, 0.06687358, -0.04066644],
                      [-0.06612899, 0.99761788, 0.01940087],
                      [0.04186755, -0.01665178, 0.99897777]])
        T = np.eye(4)
        T[:3, :3] = R
        self.assertTrue(validate_se3(T)["valid"])
        self.assertFalse(validate_se3(np.zeros((4, 4)))["valid"])

    def test_official_transform_error_identity_and_translation(self):
        identity = _identity()
        cov = np.eye(6).tolist()
        self.assertEqual(official_transform_error(identity, cov, identity)["rmse"], 0.0)
        shifted = _identity()
        shifted[0][3] = 0.1
        result = official_transform_error(identity, cov, shifted)
        self.assertAlmostEqual(result["rmse"], 0.1, places=10)
        self.assertAlmostEqual(result["error"], 0.01, places=10)

    def test_direction_and_custom_registration(self):
        gt = _identity()
        gt[0][3] = 1.0
        pred_inv = _identity()
        pred_inv[0][3] = -1.0
        out = evaluate_pair({"id": "d", "gt_transform": gt,
                             "pred_transform": pred_inv,
                             "pred_transform_direction": "target_to_source",
                             "pred_correspondences": [[[0, 0, 0], [0, 0, 0]]]})
        self.assertEqual(out["status"], "ok")
        self.assertTrue(out["registered"])
        self.assertAlmostEqual(out["translation_error"], 0.0)

    def test_fmr_full_and_valid_denominators(self):
        rows = [
            {"id": "ok", "gt_transform": _identity(), "pred_transform": _identity(),
             "pred_correspondences": [[[0, 0, 0], [0, 0, 0]], [[1, 0, 0], [1, 0, 0]]]},
            {"id": "missing", "gt_transform": _identity(), "pred_transform": _identity()},
            {"id": "supplied", "gt_transform": _identity(), "pred_transform": _identity(),
             "inlier_ratio": 0.9},
        ]
        metrics = evaluate_rows(rows)
        self.assertEqual(metrics["n"], 3)
        self.assertEqual(metrics["denominator"]["n_with_pred_correspondences"], 1)
        self.assertEqual(metrics["denominator"]["n_missing_correspondences"], 1)
        self.assertEqual(metrics["denominator"]["n_inlier_ratio"], 2)
        self.assertEqual(metrics["fmr"]["n_hits"], 2)
        self.assertAlmostEqual(metrics["fmr"]["full"], 2 / 3.0)
        self.assertAlmostEqual(metrics["fmr"]["valid_only"], 1.0)
        self.assertEqual(metrics["failure_counts"]["NO_PREDICTED_CORRESPONDENCES"], 1)

    def test_official_registration_requires_covariance(self):
        result = evaluate_rows([{"id": "x", "gt_transform": _identity(),
                                 "pred_transform": _identity(), "gt_covariance": np.eye(6).tolist()}])
        self.assertEqual(result["official_registration_recall"]["status"], "COMPUTED")
        result2 = evaluate_rows([{"id": "x", "gt_transform": _identity(),
                                  "pred_transform": _identity()}])
        self.assertEqual(result2["official_registration_recall"]["status"],
                         "NOT_COMPUTED_MISSING_GT_COVARIANCE")

    def test_archived_p11_audit_if_present(self):
        path = os.path.join("docs", "P11_AGENT_0.8.0_20261231", "pointcloud",
                            "redkitchen_506_bounded", "predictions.jsonl")
        if not os.path.isfile(path):
            self.skipTest("P11 archive not present")
        rows = [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]
        metrics = evaluate_rows(rows)
        self.assertEqual(metrics["n"], 506)
        self.assertEqual(metrics["fmr"]["n_hits"], 156)
        self.assertEqual(metrics["fmr"]["full"], 0.3083004)
        self.assertEqual(metrics["fmr"]["valid_only"], 0.42048518)
        self.assertEqual(metrics["denominator"]["n_missing_correspondences"], 135)


class GenericMetricProtocolTest(unittest.TestCase):
    def test_classification_missing_prediction_counted(self):
        out = _classification_metrics([("cat", "cat"), ("dog", None), ("dog", "cat")])
        self.assertEqual(out["total"], 3)
        self.assertEqual(out["scored"], 2)
        self.assertEqual(out["missing_predictions"], 1)
        self.assertEqual(out["accuracy_scored"], 0.5)
        self.assertAlmostEqual(out["accuracy_full_as_wrong"], 1 / 3.0, places=6)
        self.assertEqual(set(out["per_class"]), {"cat", "dog"})

    def test_span_invalid_span_not_hidden(self):
        out = _span_metrics([([{"start": 0, "end": 2}], [{"start": 0, "end": 2}]),
                             ([{"start": 2, "end": 1}], [])])
        self.assertEqual(out["invalid_span_count"], 1)
        self.assertEqual(out["rows_with_invalid_spans"], 1)
        self.assertEqual(out["exact_match"], 1)


class MultiTurnFixtureTest(unittest.TestCase):
    def setUp(self):
        from test_agent_planner import _config
        self.tmp = tempfile.TemporaryDirectory()
        cfgpath = _config(self.tmp.name)
        cfg = json.load(open(cfgpath, encoding="utf-8"))
        smoke = os.path.join(self.tmp.name, "data", "smoke12.jsonl")
        shutil.copy(cfg["datasets"]["dev"], smoke)
        cfg["datasets"]["smoke12"] = smoke
        cfg["models"]["m_span"] = dict(cfg["models"]["m1"], task="span_eval")
        cfg["models"]["m_span"]["path"] = cfg["models"]["m2"]["path"]
        self.cfg = cfg

    def tearDown(self):
        self.tmp.cleanup()

    def test_p12_fixture_including_mt09_labels(self):
        path = os.path.join("examples", "p12_multiturn", "P12_MULTITURN_12.json")
        result = run_cases(load_cases(path), planner="rule", cfg=self.cfg)
        self.assertEqual(result["n"], 12)
        self.assertEqual(result["passed"], 12)
        mt09 = [r for r in result["results"] if r["id"] == "MT09"][0]
        self.assertEqual(mt09["actual"]["labels"], ["supports", "refutes"])
        self.assertTrue(mt09["passed"])


if __name__ == "__main__":
    unittest.main()
