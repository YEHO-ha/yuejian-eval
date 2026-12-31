# -*- coding: utf-8 -*-
"""P15 evaluation correctness: duplicate ids, missing predictions and full denominators."""
import json
import os
import tempfile
import unittest

from agent import p14_workspace, workbench_service
from agent.eval_alignment import align_predictions, classification_metrics_v3


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class AlignmentTest(unittest.TestCase):
    def test_duplicate_ids_are_not_collapsed(self):
        ds = [
            {"id": "1", "claim": "a", "gold": "supports"},
            {"id": "1", "claim": "b", "gold": "refutes"},
            {"id": "2", "claim": "c", "gold": "supports"},
        ]
        pred = [
            {"id": "1", "prediction": "supports"},
            {"id": "1", "prediction": "refutes"},
            {"id": "2", "prediction": "supports"},
        ]
        a = align_predictions(ds, pred)
        self.assertEqual(a["dataset_total_rows"], 3)
        self.assertEqual(a["dataset_duplicate_ids"], {"1": 2})
        self.assertEqual(a["alignment_status"], "DUPLICATE_ID_AMBIGUOUS")
        self.assertFalse(a["trustworthy_pairing"])

    def test_missing_predictions_stay_in_denominator(self):
        ds = [{"id": "1", "gold": "supports"}, {"id": "2", "gold": "refutes"},
              {"id": "3", "gold": "supports"}, {"id": "4", "gold": "insufficient"}]
        pred = [{"id": "1", "prediction": "supports"}]
        a = align_predictions(ds, pred)
        m = classification_metrics_v3(a)
        self.assertEqual(m["dataset_total_rows"], 4)
        self.assertEqual(m["valid_scored_rows"], 1)
        self.assertEqual(m["coverage"], 0.25)
        self.assertEqual(m["accuracy_valid"], 1.0)
        self.assertEqual(m["accuracy_full_as_wrong"], 0.25)
        self.assertEqual(m["missing_predictions"], 3)

    def test_explicit_row_key_resolves_duplicate_ids(self):
        ds = [{"id": "1", "claim": "a", "gold": "supports"},
              {"id": "1", "claim": "b", "gold": "refutes"}]
        pred = [{"id": "1", "row_key": "1", "prediction": "supports"},
                {"id": "1", "row_key": "1#1", "prediction": "refutes"}]
        a = align_predictions(ds, pred)
        self.assertEqual(a["matched_rows"], 2)
        self.assertEqual(a["alignment_status"], "DUPLICATE_ID_EXPLICIT_KEY")

    def test_workbench_run_reports_full_v3_metrics(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(tmp.name, "ws")
        self.addCleanup(lambda: os.environ.__setitem__("YJ_WORKSPACE", old) if old is not None
                        else os.environ.pop("YJ_WORKSPACE", None))
        rows = [{"id": str(i), "claim": "c%d" % i, "evidence": "e", "gold": "supports"}
                for i in range(4)]
        data = os.path.join(tmp.name, "d.jsonl")
        write_jsonl(data, rows)
        p14_workspace.register_dataset("d", source_path=data)
        payload = "".join(json.dumps({"id": str(i), "prediction": "supports"}) + "\n" for i in range(2))
        p14_workspace.register_predictions("p", "d", data=payload.encode(), filename="p.jsonl")
        result = workbench_service.create_prediction_run("p")
        metrics = result["record"]["metrics"]
        self.assertEqual(metrics["dataset_total_rows"], 4)
        self.assertEqual(metrics["valid_scored_rows"], 2)
        self.assertEqual(metrics["coverage"], 0.5)
        self.assertEqual(metrics["missing_predictions"], 2)
        self.assertTrue(os.path.isfile(os.path.join(result["run_dir"], "alignment.json")))


if __name__ == "__main__":
    unittest.main()
