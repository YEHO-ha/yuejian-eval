import hashlib
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
P7 = os.path.join(HERE, "docs", "P7_AGENT_0.4.0_20261229")
P8 = os.path.join(HERE, "docs", "P8_AGENT_0.5.0_20261229")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class P8RepairTest(unittest.TestCase):
    def test_original_p7_artifacts_are_immutable_against_manifest(self):
        path = os.path.join(P7, "ORIGINAL", "SHA256SUMS.json")
        self.assertTrue(os.path.isfile(path), "snapshot manifest missing")
        with open(path, encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertGreaterEqual(manifest["n_files"], 10)
        for entry in manifest["files"]:
            current = os.path.join(P7, entry["name"])
            self.assertTrue(os.path.isfile(current), entry["name"])
            self.assertEqual(_sha(current), entry["sha256"], entry["name"])

    def test_repair_report_counts_json_validity_and_behavior(self):
        path = os.path.join(P8, "P8_01_P7_REPAIR.json")
        self.assertTrue(os.path.isfile(path), "run repair_p7_metrics.py first")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertTrue(data["original_artifacts_immutable"])
        for planner, p in data["planners"].items():
            self.assertEqual(p["n_tasks"], 120, planner)
            self.assertEqual(p["plan_tasks"] + p["clarify_tasks"] + p["reject_tasks"], 120, planner)
            self.assertEqual(p["clarify_correct"] + p["clarify_false_plan"], p["clarify_tasks"], planner)
            self.assertEqual(p["reject_correct"] + p["reject_false_plan"], p["reject_tasks"], planner)
            self.assertLessEqual(p["plan_correct_full"], p["plan_correct_legacy"], planner)
            self.assertIsInstance(p["plan_correct_full_rate"], float)

    def test_canonical_metrics_reads_same_source(self):
        path = os.path.join(P8, "P8_CANONICAL_METRICS.json")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["generated_from"], "P8_01_P7_REPAIR.json")
        self.assertEqual(data["p7_execution_sample"]["completed"], 17)
        self.assertEqual(data["p7_execution_sample"]["tasks"], 20)


if __name__ == "__main__":
    unittest.main()
