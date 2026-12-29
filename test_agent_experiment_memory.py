# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.experiment_memory import (append_record, build_record, load_records,
                                     memory_path, query_records, record_experiment,
                                     summarize_records, to_markdown, write_dashboard)


class ExperimentMemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.run_dir = os.path.join(self.root, "run1")
        os.makedirs(self.run_dir)
        self.eval_path = os.path.join(self.run_dir, "run.json")
        with open(self.eval_path, "w", encoding="utf-8") as fh:
            json.dump({"run_id": "r1", "metrics": {
                "macro_f1": 0.8, "n_rows": 20,
                "per_class": {"supports": {"precision": 0.9, "recall": 0.8, "f1": 0.85}}}}, fh)
        self.diag_path = os.path.join(self.run_dir, "diagnosis.json")
        with open(self.diag_path, "w", encoding="utf-8") as fh:
            json.dump({"n_errors": 4, "dominant_error": {"gold": "supports"}}, fh)
        self.state = {
            "pipeline_id": "p1", "run_dir": self.run_dir, "status": "completed",
            "started_at": "2026-01-01T00:00:00", "finished_at": "2026-01-01T00:00:05",
            "spec": {"task": "relation_eval", "model_id": "m1", "dataset": "d1",
                     "labels": ["supports", "refutes", "insufficient"]},
            "artifacts": {"eval_run_json": self.eval_path, "diagnosis": self.diag_path,
                          "acceptance_ok": True},
            "steps": [], "next": {"decision": "continue_diagnosis"},
            "preflight": {"engine_sha": {"yuejian_eval.py": "abc"}},
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_and_record(self):
        rec = build_record(self.state)
        self.assertEqual(rec["run_id"], "r1")
        self.assertEqual(rec["metrics"]["macro_f1"], 0.8)
        self.assertEqual(rec["diagnosis"]["n_errors"], 4)
        path = memory_path(self.root)
        record_experiment(self.state, config={"runs_root": self.root})
        self.assertEqual(len(load_records(path)), 1)

    def test_append_is_idempotent_for_same_pipeline_status(self):
        path = memory_path(self.root)
        rec = build_record(self.state)
        self.assertTrue(append_record(rec, path))
        self.assertFalse(append_record(rec, path))
        self.assertEqual(len(load_records(path)), 1)

    def test_query_filters(self):
        rec = build_record(self.state)
        self.assertEqual(len(query_records([rec], task="relation_eval", model="m1")), 1)
        self.assertEqual(len(query_records([rec], dataset="other")), 0)

    def test_summary_uses_only_actual_numbers(self):
        path = memory_path(self.root)
        append_record(build_record(self.state), path)
        s = summarize_records(load_records(path), group_by="model_id")
        self.assertEqual(s["m1"]["n"], 1)
        self.assertEqual(s["m1"]["metrics"]["macro_f1"]["n_with_metric"], 1)
        self.assertEqual(s["m1"]["metrics"]["macro_f1"]["mean"], 0.8)
        self.assertNotIn("clean_false_alarm_rate", s["m1"]["metrics"])

    def test_markdown_and_dashboard(self):
        rec = build_record(self.state)
        md = to_markdown([rec])
        self.assertIn("Experiment Memory", md)
        out = os.path.join(self.root, "memory.html")
        write_dashboard([rec], out)
        with open(out, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("r1", text)
        self.assertIn("no synthetic metrics", text)

    def test_run_pipeline_wrapper_records_once(self):
        cfg_path = os.path.join(self.root, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump({"runs_root": self.root, "models": {}, "datasets": {},
                       "allowed_roots": [], "data_roots": []}, fh)
        from agent import orchestrator
        with mock.patch.object(orchestrator, "_run_pipeline_impl", return_value=dict(self.state)):
            state = orchestrator.run_pipeline({"task": "relation_eval"}, self.run_dir,
                                              confirm=True, config_path=cfg_path)
        self.assertEqual(state["status"], "completed")
        recs = load_records(memory_path(self.root))
        self.assertEqual(len(recs), 1)


if __name__ == "__main__":
    unittest.main()
