# -*- coding: utf-8 -*-
import hashlib
import json
import os
import tempfile
import unittest

from agent.acceptance import build_acceptance
from agent.frozen import FROZEN_ENGINE_SHA


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


class AgentAcceptanceTest(unittest.TestCase):
    def _write_json(self, path, obj):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, ensure_ascii=False)

    def test_acceptance_reads_predictions_and_recomputes_metrics(self):
        with tempfile.TemporaryDirectory() as d:
            data = os.path.join(d, "data.jsonl")
            pred = os.path.join(d, "predictions.jsonl")
            report = os.path.join(d, "report.json")
            with open(data, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"id": "1", "claim": "a", "evidence": "b", "gold": "supports"}, ensure_ascii=False) + "\n")
                fh.write(json.dumps({"id": "2", "claim": "c", "evidence": "d", "gold": "refutes"}, ensure_ascii=False) + "\n")
            with open(pred, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"id": "1", "status": "completed", "relation": "supports"}) + "\n")
                fh.write(json.dumps({"id": "2", "status": "completed", "relation": "supports"}) + "\n")
            items = {
                "1": {"reference": "supports", "prediction": "supports"},
                "2": {"reference": "refutes", "prediction": "supports"},
            }
            self._write_json(report, {
                "total": 2, "coverage": 1.0, "scored": 2, "macro_f1": 0.3333333333333333,
                "class_counts": {"supports": 1, "refutes": 1},
                "per_class": {
                    "supports": {"precision": 0.5, "recall": 1.0, "f1": 0.6666666666666666},
                    "refutes": {"precision": 0.0, "recall": 0.0, "f1": 0.0},
                    "insufficient": {"precision": 0.0, "recall": None, "f1": 0.0},
                },
                "items": items,
            })
            run = {
                "run_id": "r1", "status": "completed", "task": "relation_eval", "exit_code": 0,
                "engine_sha_before": dict(FROZEN_ENGINE_SHA), "engine_sha_after": dict(FROZEN_ENGINE_SHA),
                "constraints": {k: True for k in ("no_training", "no_data_deletion", "no_external_network",
                                                   "no_engine_modification", "no_auto_publish")},
                "spec": {"dataset": data, "labels": ["supports", "refutes", "insufficient"]},
                "raw": {"report": report, "predictions": pred,
                        "report_sha256": _sha(report), "predictions_sha256": _sha(pred)},
                "metrics": {"total": 2, "coverage": 1.0, "scored": 2},
            }
            self._write_json(os.path.join(d, "run.json"), run)
            out = build_acceptance([d])
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["runs"][0]["checks"]["metrics_recomputed"])

    def test_acceptance_rejects_missing_sample(self):
        with tempfile.TemporaryDirectory() as d:
            data = os.path.join(d, "data.jsonl")
            pred = os.path.join(d, "predictions.jsonl")
            report = os.path.join(d, "report.json")
            with open(data, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('{"id":"1"}\n{"id":"2"}\n')
            with open(pred, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('{"id":"1","status":"completed"}\n')
            self._write_json(report, {"total": 2, "coverage": 0.5, "scored": 1,
                                      "class_counts": {}, "per_class": {}, "items": {"1": {}}})
            self._write_json(os.path.join(d, "run.json"), {
                "run_id": "r2", "status": "completed", "task": "relation_eval", "exit_code": 0,
                "engine_sha_before": dict(FROZEN_ENGINE_SHA), "engine_sha_after": dict(FROZEN_ENGINE_SHA),
                "constraints": {k: True for k in ("no_training", "no_data_deletion", "no_external_network",
                                                   "no_engine_modification", "no_auto_publish")},
                "spec": {"dataset": data, "labels": ["supports"]},
                "raw": {"report": report, "predictions": pred},
                "metrics": {"total": 2, "coverage": 0.5, "scored": 1},
            })
            out = build_acceptance([d])
            self.assertFalse(out["ok"])
            self.assertIn("sample_ids_complete", out["runs"][0]["reasons"])


if __name__ == "__main__":
    unittest.main()
