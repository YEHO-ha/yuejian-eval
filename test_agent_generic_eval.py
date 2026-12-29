# -*- coding: utf-8 -*-
"""Functional tests for the config-driven generic evaluator.

The RAGTruth fixture under examples/ragtruth_generic is real licensed data used
for an evidence run, not a synthetic stand-in. These tests use tiny local fixtures
only to exercise the generic fields/template/adapter/metrics code paths.
"""
import json
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.generic_eval import run_task


class GenericEvalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        rows = [
            {"id": "1", "text": "the cat sat", "context": "the cat sat", "gold": 0,
             "gold_spans": []},
            {"id": "2", "text": "banana zebra", "context": "the cat sat", "gold": 1,
             "gold_spans": [{"start": 0, "end": 6}, {"start": 7, "end": 12}]},
            {"id": "3", "text": "the cat", "context": "the cat sat", "gold": 0,
             "gold_spans": []},
        ]
        self.data = os.path.join(self.root, "d.jsonl")
        with open(self.data, "w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        self.config = os.path.join(self.root, "tasks.json")

    def tearDown(self):
        self.tmp.cleanup()

    def _write_config(self, kind):
        task = {
            "kind": kind,
            "dataset": "d.jsonl",
            "fields": {"id": "id", "text": "text", "context": "context",
                       "label": "gold", "spans": "gold_spans"},
            "input_template": "CTX: {context}\nTXT: {text}",
            "adapter": {"type": "builtin",
                        "name": "lexical_overlap_classifier" if kind == "classification" else "unsupported_ngram_span",
                        "params": {"threshold": 0.6, "min_words": 1, "max_words": 2}},
            "labels": {"mapping": {"0": "faithful", "1": "hallucinated"}},
            "inference": {"batch_size": 2},
            "protocol": {"kind": kind},
            "output_dir": "out_" + kind,
        }
        with open(self.config, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"tasks": {"t": task}}, fh)

    def test_classification_config_and_metrics(self):
        self._write_config("classification")
        record = run_task(self.config, "t", confirm=True)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["metrics"]["total"], 3)
        self.assertIn("accuracy", record["metrics"])
        self.assertTrue(os.path.isfile(os.path.join(self.root, "out_classification", "predictions.jsonl")))

    def test_character_span_config_and_metrics(self):
        self._write_config("character_span")
        record = run_task(self.config, "t", confirm=True)
        self.assertEqual(record["metrics"]["kind"], "character_span")
        self.assertIn("char_f1", record["metrics"])

    def test_python_adapter_and_model_directory(self):
        model_dir = os.path.join(self.root, "model")
        os.makedirs(model_dir)
        adapter = os.path.join(self.root, "adapter.py")
        with open(adapter, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("def predict(rows, task):\n"
                     "    return [{'id': r['id'], 'prediction': 0} for r in rows]\n")
        cfg = {"tasks": {"t": {
            "kind": "classification", "dataset": "d.jsonl",
            "fields": {"id": "id", "text": "text", "context": "context", "label": "gold"},
            "adapter": {"type": "python", "entry": "adapter.py", "authorized": True},
            "model": {"path": "model", "adapter": "adapter.py"},
            "labels": {"mapping": {"0": "faithful", "1": "hallucinated"}},
            "output_dir": "out_python",
        }}}
        with open(self.config, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cfg, fh)
        record = run_task(self.config, "t", confirm=True)
        self.assertEqual(record["adapter"], "adapter.py")
        self.assertEqual(record["model"]["path"], model_dir)

    def test_nonempty_output_is_rejected(self):
        self._write_config("classification")
        out = os.path.join(self.root, "out_classification")
        os.makedirs(out)
        with open(os.path.join(out, "keep.txt"), "w", encoding="utf-8") as fh:
            fh.write("x")
        with self.assertRaises(AgentError):
            run_task(self.config, "t", confirm=True)


if __name__ == "__main__":
    unittest.main()
