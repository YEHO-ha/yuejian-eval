# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.diagnose import diagnose_relation_report, diagnose_span_predictions


class AgentDiagnoseTest(unittest.TestCase):
    def test_confusion_and_dominant_error(self):
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            samples = os.path.join(d, "samples.jsonl")
            data = {"items": {
                "a": {"reference": "supports", "prediction": "supports"},
                "b": {"reference": "supports", "prediction": "insufficient"},
                "c": {"reference": "supports", "prediction": "insufficient"},
                "d": {"reference": "refutes", "prediction": "refutes"},
            }}
            with open(report, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            with open(samples, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "b", "claim": "支持句", "evidence": ["证据"]}, ensure_ascii=False) + "\n")
            out = diagnose_relation_report(report, samples)
            self.assertEqual(out["n_items"], 4)
            self.assertEqual(out["n_errors"], 2)
            self.assertEqual(out["supports_errors"], 2)
            self.assertEqual(out["dominant_error"]["gold"], "supports")
            self.assertEqual(out["dominant_error"]["predicted_as"], "insufficient")
            self.assertEqual(out["errors"][0]["claim"], "支持句")

    def test_span_boundary_diagnosis(self):
        with tempfile.TemporaryDirectory() as d:
            gold = os.path.join(d, "gold.jsonl")
            pred = os.path.join(d, "pred.jsonl")
            with open(gold, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "s1", "answer": "abcdef", "gold_spans": [[1, 4]]}) + "\n")
            with open(pred, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "s1", "status": "completed", "spans": [{"start": 1, "end": 3}]}) + "\n")
            out = diagnose_span_predictions(gold, pred)
            self.assertEqual(out["n_rows"], 1)
            self.assertEqual(out["examples"][0]["char_tp"], 2)
            self.assertEqual(out["examples"][0]["char_fn"], 1)


if __name__ == "__main__":
    unittest.main()
