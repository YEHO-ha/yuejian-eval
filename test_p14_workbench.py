# -*- coding: utf-8 -*-
"""P14 workbench: direct import -> real run, no legacy experiment path."""
import json
import os
import tempfile
import unittest

from agent import p14_workspace, workbench_service


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class WorkbenchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._old = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")
        self.rows = [
            {"id": "1", "claim": "a", "evidence": "a", "gold": "supports", "source": "s1"},
            {"id": "2", "claim": "b", "evidence": "b", "gold": "refutes", "source": "s1"},
            {"id": "3", "claim": "c", "evidence": "c", "gold": "supports", "source": "s2"},
            {"id": "4", "claim": "d", "evidence": "d", "gold": "insufficient", "source": "s2"},
        ]
        self.data = os.path.join(self.tmp.name, "data.jsonl")
        write_jsonl(self.data, self.rows)

    def tearDown(self):
        if self._old is None:
            os.environ.pop("YJ_WORKSPACE", None)
        else:
            os.environ["YJ_WORKSPACE"] = self._old

    def test_import_dataset_is_copied_and_profiled(self):
        item = p14_workspace.register_dataset("my-data", source_path=self.data)
        self.assertEqual(item["n_rows"], 4)
        self.assertEqual(item["roles"]["claim"], "claim")
        self.assertEqual(item["roles"]["label"], "gold")
        self.assertNotEqual(os.path.abspath(item["path"]), os.path.abspath(self.data))
        self.assertEqual(open(self.data, encoding="utf-8").read(), open(item["path"], encoding="utf-8").read())
        self.assertEqual(p14_workspace.get_dataset("my-data")["alias"], "my-data")

    def test_imported_predictions_become_real_run(self):
        p14_workspace.register_dataset("my-data", source_path=self.data)
        payload = (json.dumps({"id": "1", "prediction": "supports"}) + "\n" +
                   json.dumps({"id": "2", "prediction": "refutes"}) + "\n" +
                   json.dumps({"id": "3", "prediction": "refutes"}) + "\n" +
                   json.dumps({"id": "4", "prediction": "insufficient"}) + "\n").encode("utf-8")
        pred = p14_workspace.register_predictions("p1", "my-data", data=payload, filename="p1.jsonl",
                                                  model_name="M1")
        self.assertEqual(pred["n_overlap"], 4)
        result = workbench_service.create_prediction_run("p1", model_name="M1")
        self.assertTrue(os.path.isfile(os.path.join(result["run_dir"], "run.json")))
        self.assertEqual(result["record"]["n_rows"], 4)
        self.assertEqual(result["record"]["metrics"]["accuracy"], 0.75)
        self.assertEqual(workbench_service.find_run("p1" if False else result["record"]["run_id"]), result["run_dir"])

    def test_generic_run_uses_existing_engine(self):
        p14_workspace.register_dataset("my-data", source_path=self.data)
        payload = (json.dumps({"id": "1", "label": "supports"}) + "\n" +
                   json.dumps({"id": "2", "label": "refutes"}) + "\n" +
                   json.dumps({"id": "3", "label": "supports"}) + "\n" +
                   json.dumps({"id": "4", "label": "insufficient"}) + "\n").encode("utf-8")
        p14_workspace.register_predictions("p2", "my-data", data=payload, filename="p2.jsonl")
        result = workbench_service.run_generic("my-data", prediction_alias="p2", task="text_classification")
        self.assertTrue(os.path.isfile(os.path.join(result["run_dir"], "run.json")))
        self.assertEqual(result["record"]["n_rows"], 4)


if __name__ == "__main__":
    unittest.main()
