# -*- coding: utf-8 -*-
import unittest

from agent.report import build_markdown


class AgentReportTest(unittest.TestCase):
    def test_metrics_and_provenance(self):
        run = {
            "run_id": "r1", "task": "relation_eval", "status": "completed", "exit_code": 0,
            "model_id": "g330", "model_path": "/data/x", "dataset": "/tmp/d.jsonl",
            "metrics": {"total": 10, "coverage": 1.0, "scored": 10, "macro_f1": 0.8},
            "raw": {"report": "/tmp/report.json"},
            "engine_sha_before": {"yuejian_eval.py": "abc"},
            "engine_sha_after": {"yuejian_eval.py": "abc"},
        }
        md = build_markdown(run)
        self.assertIn("macro_f1", md)
        self.assertIn("/tmp/report.json", md)
        self.assertIn("没有产生指标时不补造数字", md)

    def test_failed_run_has_no_fake_metric(self):
        run = {"run_id": "r2", "task": "relation_eval", "status": "failed", "exit_code": 2,
               "model_id": "g330", "model_path": "/data/x", "dataset": "/tmp/d.jsonl",
               "metrics": None, "raw": {}, "error": "relation_eval exited 2",
               "engine_sha_before": {}, "engine_sha_after": {}}
        md = build_markdown(run)
        self.assertIn("未产生", md)
        self.assertIn("relation_eval exited 2", md)
        self.assertNotIn("macro_f1: `", md)

    def test_span_metrics_are_rendered(self):
        run = {"run_id": "r3", "task": "span_eval", "status": "completed", "exit_code": 0,
               "model_id": "L24", "model_path": "/data/x", "dataset": "/tmp/d.jsonl",
               "metrics": {"n_rows": 30, "precision": 0.82, "recall": 0.73, "f1": 0.77},
               "raw": {"metrics": "/tmp/span_metrics.json"},
               "engine_sha_before": {}, "engine_sha_after": {}}
        md = build_markdown(run)
        self.assertIn("precision", md)
        self.assertIn("f1", md)

    def test_missing_gold_class_is_not_zero_score(self):
        run = {"run_id": "r4", "task": "relation_eval", "status": "completed", "exit_code": 0,
               "model_id": "g330", "model_path": "/data/x", "dataset": "/tmp/d.jsonl",
               "metrics": {"total": 1266, "macro_f1": None,
                           "per_class": {"supports": {"precision": 0.93, "recall": 0.9, "f1": 0.91},
                                         "refutes": {"precision": 0.86, "recall": 0.82, "f1": 0.84}}},
               "raw": {}, "engine_sha_before": {}, "engine_sha_after": {}}
        md = build_markdown(run)
        self.assertIn("macro_f1", md)
        self.assertIn("不要把它当成 0 分", md)


if __name__ == "__main__":
    unittest.main()
