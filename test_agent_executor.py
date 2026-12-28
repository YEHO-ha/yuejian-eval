# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from agent.executor import engine_snapshot, plan_run


class AgentExecutorTest(unittest.TestCase):
    def test_plan_is_non_executing_and_records_commands(self):
        spec = {"task": "relation_eval", "model_id": "g330",
                "model_path": "/data/audio/yehaochuan/v84work/g330_45_s17",
                "dataset": "/tmp/yj_soft/evalgen/nat_tristate_dev2_strat240.jsonl",
                "labels": ["supports", "refutes", "insufficient"], "device": "cuda"}
        with tempfile.TemporaryDirectory() as d:
            rec = plan_run(spec, d)
            self.assertEqual(rec["status"], "planned")
            self.assertIn("yuejian_eval.py", " ".join(rec["command"]))
            self.assertTrue(os.path.isfile(os.path.join(d, "run.json")))
            self.assertEqual(engine_snapshot(), rec["engine_sha_before"])


if __name__ == "__main__":
    unittest.main()
