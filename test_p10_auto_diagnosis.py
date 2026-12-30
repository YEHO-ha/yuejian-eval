# -*- coding: utf-8 -*-
"""Regression checks for the P10-02 Auto diagnosis evidence."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOC = ROOT / "docs" / "P10_AGENT_0.7.0_20261230"


class P10AutoDiagnosisTest(unittest.TestCase):
    def test_p9_failures_are_classified(self):
        data = json.loads((DOC / "P10_02_AUTO_DIAGNOSIS.json").read_text(encoding="utf-8"))
        failures = {f["id"]: f for f in data["p9_evidence"]["failures"]}
        self.assertEqual(set(failures), {"P9D13", "P9D14"})
        for item in failures.values():
            self.assertEqual(item["expected_task"], "compare")
            self.assertEqual(item["actual_task"], "relation_eval")
            self.assertEqual(item["classification"], "routing_misclassification")

    def test_post_fix_has_no_simple_llm_calls(self):
        data = json.loads((DOC / "P10_02_AUTO_DIAGNOSIS.json").read_text(encoding="utf-8"))
        post = data["post_fix_p10"]
        self.assertEqual(post["plan_correct_full_rate"], 1.0)
        self.assertEqual(post["simple_llm_call_count"], 0)
        self.assertEqual(post["llm_calls"], 0)


if __name__ == "__main__":
    unittest.main()
