# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.acceptance import FROZEN_ENGINE_SHA, build_acceptance
from agent.dashboard import build_dashboard


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _make_run(root, name, task="relation_eval", status="completed", gold_unknown=0, n_rows=10):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    data = os.path.join(d, "data.jsonl")
    pred = os.path.join(d, "predictions.jsonl" if task == "relation_eval" else "span_predictions.jsonl")
    if task == "relation_eval":
        with open(data, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(n_rows):
                fh.write(json.dumps({"id": str(i), "gold": "supports"}) + "\n")
        with open(pred, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(n_rows):
                fh.write(json.dumps({"id": str(i), "status": "completed", "relation": "supports"}) + "\n")
        report_path = os.path.join(d, "report.json")
        _write(report_path, {"total": n_rows, "coverage": 1.0, "scored": n_rows, "macro_f1": 1.0,
                             "class_counts": {"supports": n_rows},
                             "per_class": {"supports": {"precision": 1.0, "recall": 1.0, "f1": 1.0}},
                             "items": {str(i): {"reference": "supports", "prediction": "supports"} for i in range(n_rows)}})
        metrics = {"total": n_rows, "coverage": 1.0, "scored": n_rows, "macro_f1": 0.8}
        raw = {"report": report_path, "predictions": pred}
    else:
        with open(data, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(n_rows):
                fh.write(json.dumps({"id": str(i), "answer": "a", "gold_spans": []}) + "\n")
        with open(pred, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(n_rows):
                fh.write(json.dumps({"id": str(i), "status": "completed", "spans": []}) + "\n")
        metrics_path = os.path.join(d, "span_metrics.json")
        _write(metrics_path, {"metrics": {"n_rows": n_rows, "gold_unknown": gold_unknown, "unknown": 0,
                                           "failed": 0, "partial": 0, "precision": 0.4, "recall": 0.4,
                                           "f1": 0.4, "clean_rows": n_rows, "clean_false_alarm_rate": 0.0}})
        metrics = {"n_rows": n_rows, "f1": 0.4, "gold_unknown": gold_unknown}
        raw = {"metrics": metrics_path, "predictions": pred}
    run = {
        "run_id": name, "task": task, "model_id": "g330", "dataset": data,
        "status": status, "exit_code": 0 if status == "completed" else 2,
        "engine_sha_before": dict(FROZEN_ENGINE_SHA),
        "engine_sha_after": dict(FROZEN_ENGINE_SHA),
        "constraints": {"no_training": True, "no_data_deletion": True,
                        "no_external_network": True, "no_engine_modification": True,
                        "no_auto_publish": True},
        "spec": {"dataset": data},
        "metrics": metrics,
        "raw": raw,
    }
    _write(os.path.join(d, "run.json"), run)
    _write(os.path.join(d, "diagnosis.json"), {"n_errors": 2, "supports_errors": 1,
                                                "dominant_error": {"gold": "supports", "predicted_as": "insufficient", "count": 1}})
    with open(os.path.join(d, "agent_report.md"), "w", encoding="utf-8") as fh:
        fh.write("# report\n")
    return d


class AgentDashboardTest(unittest.TestCase):
    def test_dashboard_contains_real_runs_and_no_network_assets(self):
        with tempfile.TemporaryDirectory() as root:
            d = _make_run(root, "r1")
            html = build_dashboard([d], base_dir=root)
        self.assertIn("r1", html)
        self.assertIn("g330", html)
        self.assertIn("0.8", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)


class AgentAcceptanceTest(unittest.TestCase):
    def test_acceptance_passes_completed_run(self):
        with tempfile.TemporaryDirectory() as root:
            d = _make_run(root, "r1")
            result = build_acceptance([d])
        self.assertTrue(result["ok"])
        self.assertEqual(result["n_passed"], 1)

    def test_acceptance_reads_constraints_from_spec(self):
        with tempfile.TemporaryDirectory() as root:
            d = _make_run(root, "r3")
            p = os.path.join(d, "run.json")
            with open(p, encoding="utf-8") as fh:
                run = json.load(fh)
            run["constraints"] = None
            run["spec"] = {"dataset": run["dataset"],
                           "constraints": {"no_training": True, "no_data_deletion": True,
                                            "no_external_network": True, "no_engine_modification": True,
                                            "no_auto_publish": True}}
            _write(p, run)
            result = build_acceptance([d])
        self.assertTrue(result["ok"])

    def test_acceptance_rejects_all_unknown_gold_span(self):
        with tempfile.TemporaryDirectory() as root:
            d = _make_run(root, "r2", task="span_eval", n_rows=10, gold_unknown=10)
            result = build_acceptance([d])
        self.assertFalse(result["ok"])
        self.assertIn("gold_known", result["runs"][0]["reasons"])


if __name__ == "__main__":
    unittest.main()
