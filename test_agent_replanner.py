# -*- coding: utf-8 -*-
import unittest

from agent.replanner import propose_next


class AgentReplannerTest(unittest.TestCase):
    def test_failed_run_stops_and_inspects(self):
        out = propose_next({"status": "failed"})
        self.assertEqual(out["decision"], "stop_and_inspect")
        self.assertIn("inspect_model", out["actions"])

    def test_low_support_recall_adds_slice_and_audit(self):
        out = propose_next({"status": "completed", "metrics": {"macro_f1": 0.7}},
                           {"dominant_error": {"gold": "supports"}})
        self.assertIn("supports_error_slice", out["actions"])
        self.assertIn("data_label_audit", out["actions"])


if __name__ == "__main__":
    unittest.main()
