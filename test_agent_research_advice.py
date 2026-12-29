# -*- coding: utf-8 -*-
import unittest

from agent.research_advice import suggestions_for_record, suggestions_for_records, to_markdown


class ResearchAdviceTest(unittest.TestCase):
    def test_low_metric_and_supports_errors_produce_real_evidence(self):
        rec = {"status": "completed", "metrics": {"macro_f1": 0.72},
               "diagnosis": {"n_errors": 12, "supports_errors": 8,
                             "dominant_error": {"gold": "supports", "predicted_as": "refutes", "count": 8}}}
        out = suggestions_for_record(rec)
        actions = [s["action"] for s in out]
        self.assertIn("error_slice_review", actions)
        self.assertIn("supports_error_slice", actions)
        self.assertTrue(all(s["evidence"] for s in out))

    def test_failed_record_does_not_advise_training(self):
        out = suggestions_for_record({"status": "failed", "failed_steps": [
            {"name": "eval", "failure": {"class": "dataset_invalid"}, "error": "bad schema"}]})
        self.assertEqual(out[0]["action"], "inspect_failure")
        self.assertNotIn("train", " ".join(s["reason"] for s in out).lower())

    def test_missing_metrics_blocks_conclusion(self):
        out = suggestions_for_record({"status": "completed", "metrics": {}, "diagnosis": {}})
        actions = [s["action"] for s in out]
        self.assertIn("rerun_with_acceptance", actions)
        self.assertIn("run_diagnosis", actions)

    def test_records_pick_latest_and_markdown(self):
        records = [
            {"recorded_at": "2026-01-01T00:00:00", "run_id": "old", "model_id": "m", "metrics": {"macro_f1": 0.6}},
            {"recorded_at": "2026-01-02T00:00:00", "run_id": "new", "model_id": "m",
             "metrics": {"macro_f1": 0.9}, "diagnosis": {"n_errors": 1}},
        ]
        report = suggestions_for_records(records, model_id="m")
        self.assertEqual(report["latest_run_id"], "new")
        self.assertEqual(report["n_records"], 2)
        self.assertIn("Research Improvement", to_markdown(report))


if __name__ == "__main__":
    unittest.main()
