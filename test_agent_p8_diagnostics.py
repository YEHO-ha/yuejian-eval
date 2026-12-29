import unittest

from agent.research_diagnose import (contamination_audit, cross_language_delta,
                                     error_clusters, evidence_sufficiency_audit,
                                     paired_net_repair)


class P8DiagnosticsTest(unittest.TestCase):
    def test_cross_language_delta(self):
        rows = [
            {"id": "1", "lang": "zh", "gold": "supports", "prediction": "supports"},
            {"id": "2", "lang": "zh", "gold": "refutes", "prediction": "supports"},
            {"id": "1", "lang": "yue", "gold": "supports", "prediction": "supports"},
            {"id": "2", "lang": "yue", "gold": "refutes", "prediction": "refutes"},
        ]
        out = cross_language_delta(rows)
        self.assertEqual(out["status"], "OK")
        self.assertIn("zh", out["per_language"])
        self.assertEqual(out["pairwise"]["yue->zh"]["common_ids"], 2)

    def test_missing_data_is_blocked_not_invented(self):
        self.assertEqual(cross_language_delta([{"gold": "a", "prediction": "a"}])["status"], "BLOCKED")
        self.assertEqual(evidence_sufficiency_audit([{"id": "1", "gold": "a"}])["status"], "BLOCKED")
        self.assertEqual(error_clusters([{"id": "1", "gold": "a", "prediction": "a"}])["status"], "BLOCKED")
        self.assertEqual(paired_net_repair({"one": []})["status"], "BLOCKED")

    def test_evidence_buckets(self):
        rows = [
            {"id": "1", "evidence": ["a", "b"], "gold": "supports", "prediction": "supports"},
            {"id": "2", "evidence": "c", "gold": "refutes", "prediction": "supports"},
        ]
        out = evidence_sufficiency_audit(rows)
        self.assertEqual(out["status"], "OK")
        self.assertTrue(any(v["n"] for v in out["buckets"].values()))

    def test_error_clusters_are_hypotheses(self):
        rows = [
            {"id": "1", "claim": "同一句证据判断", "gold": "supports", "prediction": "refutes"},
            {"id": "2", "claim": "同一句证据判断", "gold": "supports", "prediction": "refutes"},
        ]
        out = error_clusters(rows)
        self.assertEqual(out["status"], "OK")
        self.assertEqual(out["clusters"][0]["status"], "hypothesis")

    def test_contamination_missing_input_is_blocked(self):
        self.assertEqual(contamination_audit("missing", [])["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
