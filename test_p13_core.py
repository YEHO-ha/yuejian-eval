# -*- coding: utf-8 -*-
"""P13-02: model/data/reliability core contracts."""
import json
import os
import tempfile
import unittest

from agent.model_diagnostics import diagnose_runs
from agent.data_diagnostics import diagnose_dataset
from agent.data_versions import create_version
from agent.reliability_eval import evaluate_claim, evaluate_span, build_report


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False)


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _run(root, name, rows, model):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    _write_json(os.path.join(d, "run.json"), {"run_id": name, "model": {"name": model},
                                               "dataset": "fixtures.jsonl", "kind": "classification"})
    _write_jsonl(os.path.join(d, "predictions.jsonl"), rows)
    return d


class ModelDiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _write_jsonl(os.path.join(self.tmp.name, "fixtures.jsonl"), [
            {"id": "1", "claim": "a", "evidence": "a", "gold": "supports", "language": "zh"},
            {"id": "2", "claim": "b", "evidence": "b", "gold": "refutes", "language": "zh"},
        ])
        rows_a = [
            {"id": "1", "gold": "supports", "prediction": "supports", "confidence": 0.99},
            {"id": "2", "gold": "refutes", "prediction": "supports", "confidence": 0.95},
        ]
        rows_b = [
            {"id": "1", "gold": "supports", "prediction": "refutes", "confidence": 0.99},
            {"id": "2", "gold": "refutes", "prediction": "refutes", "confidence": 0.90},
        ]
        self.a = _run(self.tmp.name, "a", rows_a, "A")
        self.b = _run(self.tmp.name, "b", rows_b, "B")

    def test_paired_and_high_confidence(self):
        report = diagnose_runs([self.a, self.b])
        self.assertEqual(report["schema"], "yuejian.model_diagnostics.v1")
        self.assertEqual(report["paired"]["n"], 2)
        self.assertEqual(report["paired"]["only_a_correct"], 1)
        self.assertEqual(report["paired"]["only_b_correct"], 1)
        self.assertEqual(report["confidence_source"], "available")
        self.assertTrue(report["high_confidence_errors"])

    def test_confidence_unavailable_is_explicit(self):
        rows = [{"id": "1", "gold": "supports", "prediction": "supports"}]
        d = _run(self.tmp.name, "c", rows, "C")
        report = diagnose_runs([d])
        self.assertEqual(report["confidence_source"], "confidence_unavailable")
        self.assertEqual(report["high_confidence_errors"], [])


class DataDiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.eval = os.path.join(self.tmp.name, "eval.jsonl")
        self.train = os.path.join(self.tmp.name, "train.jsonl")
        _write_jsonl(self.eval, [
            {"id": "1", "claim": "same", "evidence": "e", "gold": "supports"},
            {"id": "1", "claim": "same", "evidence": "e", "gold": "supports"},
            {"id": "2", "claim": "conflict", "evidence": "x", "gold": "supports"},
            {"id": "3", "claim": "conflict", "evidence": "x", "gold": "refutes"},
            {"id": "4", "claim": "missing", "evidence": "", "gold": "insufficient"},
        ])
        _write_jsonl(self.train, [{"id": "t1", "claim": "same", "evidence": "e"}])

    def test_diagnostics_and_review_queue(self):
        result = diagnose_dataset(self.eval, train_path=self.train,
                                  version_root=os.path.join(self.tmp.name, "versions"))
        self.assertEqual(result["schema"], "yuejian.data_diagnostics.v1")
        self.assertTrue(result["audit"]["duplicate_id_count"] >= 1)
        self.assertTrue(result["label_conflicts"])
        codes = {x["issue_code"] for x in result["review_queue"]["items"]}
        self.assertIn("DUPLICATE_ID", codes)
        self.assertIn("MISSING_FIELD", codes)
        self.assertIn("LABEL_CONFLICT", codes)
        self.assertIsNotNone(result["data_version"])

    def test_source_file_is_not_modified(self):
        with open(self.eval, "rb") as fh:
            before = fh.read()
        diagnose_dataset(self.eval, version_root=os.path.join(self.tmp.name, "versions"))
        with open(self.eval, "rb") as fh:
            after = fh.read()
        self.assertEqual(before, after)


class ReliabilityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        rows = [{"id": "1", "gold": "supports", "prediction": "supports", "confidence": 0.9}]
        self.run = _run(self.tmp.name, "r", rows, "R")
        self.gold = os.path.join(self.tmp.name, "gold.jsonl")
        self.pred = os.path.join(self.tmp.name, "pred.jsonl")
        _write_jsonl(self.gold, [{"id": "1", "answer": "abcdef", "gold_spans": [[0, 2]]}])
        _write_jsonl(self.pred, [{"id": "1", "status": "completed",
                                   "spans": [{"start": 0, "end": 1}]}])

    def test_claim_and_span(self):
        claim = evaluate_claim(self.run)
        self.assertEqual(claim["status"], "COMPLETED")
        self.assertEqual(claim["metrics"]["accuracy"], 1.0)
        span = evaluate_span(self.gold, self.pred)
        self.assertEqual(span["status"], "COMPLETED")
        self.assertIn("f1", span["metrics"])

    def test_missing_layer_is_not_fabricated(self):
        report = build_report()
        self.assertEqual(report["claim_level"]["status"], "NOT_PROVIDED")
        self.assertEqual(report["character_level"]["status"], "NOT_PROVIDED")


if __name__ == "__main__":
    unittest.main()
