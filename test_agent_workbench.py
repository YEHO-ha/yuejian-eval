# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.workbench import build_workbench, to_markdown


class AgentWorkbenchTest(unittest.TestCase):
    def test_summary_reads_real_run_json(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "run.json"), "w", encoding="utf-8") as fh:
                json.dump({"run_id": "r1", "task": "relation_eval", "status": "completed",
                           "model_id": "g330", "exit_code": 0,
                           "metrics": {"macro_f1": 0.8}}, fh)
            wb = build_workbench([d])
            self.assertEqual(wb["runs"][0]["run_id"], "r1")
            self.assertIn("0.8", to_markdown(wb))


if __name__ == "__main__":
    unittest.main()
