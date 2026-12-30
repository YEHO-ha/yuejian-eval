# -*- coding: utf-8 -*-
"""P9-04 tests for format and model access adapters."""
import json
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.dataset_adapters import (CsvDatasetAdapter, HFDatasetAdapter,
                                    JsonDatasetAdapter, JsonlDatasetAdapter,
                                    ParquetDatasetAdapter, capability_matrix, read_rows)
from agent.model_adapters import (CustomPythonAdapter, HFClassificationAdapter,
                                  PredictionFileAdapter, adapter_matrix)


class DatasetAdapterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, text):
        path = os.path.join(self.root, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path

    def test_jsonl_adapter(self):
        path = self._write("a.jsonl", '{"id":"1","text":"x"}\n{"id":"2","text":"y"}\n')
        out = JsonlDatasetAdapter().read(path)
        self.assertEqual(out.format, "jsonl")
        self.assertEqual(len(out.rows), 2)
        self.assertEqual(out.field_names, ["id", "text"])

    def test_json_adapter_accepts_array_and_wrapper(self):
        path = self._write("a.json", json.dumps({"rows": [{"id": "1"}]}))
        self.assertEqual(len(JsonDatasetAdapter().read(path).rows), 1)
        path2 = self._write("b.json", json.dumps([{"id": "2"}]))
        self.assertEqual(JsonDatasetAdapter().read(path2).rows[0]["id"], "2")

    def test_csv_adapter(self):
        path = self._write("a.csv", "id,text\n1,hello\n2,world\n")
        out = CsvDatasetAdapter().read(path)
        self.assertEqual(out.rows[1]["text"], "world")

    def test_parquet_and_hf_blocked_without_dependency(self):
        p = ParquetDatasetAdapter()
        if p.dependency_status()["ok"]:
            self.skipTest("pyarrow is available")
        self.assertEqual(p.read("x.parquet")["status"], "blocked_dependency")
        h = HFDatasetAdapter()
        if not h.dependency_status()["ok"]:
            self.assertEqual(h.read("ag_news")["status"], "blocked_dependency")

    def test_format_capabilities(self):
        formats = {row["format"]: row["status"] for row in capability_matrix()}
        self.assertEqual(formats["jsonl"], "supported")
        self.assertEqual(formats["csv"], "supported")
        self.assertEqual(formats["parquet"], "optional")

    def test_unknown_extension_is_explicit(self):
        with self.assertRaises(AgentError):
            read_rows(os.path.join(self.root, "x.xlsx"))


class ModelAdapterTest(unittest.TestCase):
    def test_precomputed_no_gpu(self):
        tmp = tempfile.TemporaryDirectory()
        path = os.path.join(tmp.name, "p.jsonl")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"id": "1", "status": "completed"}) + "\n")
        out = PredictionFileAdapter().load(path)
        self.assertEqual(out["status"], "ok")
        self.assertFalse(out["needs_gpu"])
        self.assertEqual(out["n"], 1)
        tmp.cleanup()

    def test_all_six_adapters_are_reported(self):
        matrix = adapter_matrix()
        self.assertEqual(len(matrix), 6)
        names = {m["adapter"] for m in matrix}
        self.assertTrue({"external_predictions", "hf_classification", "local_torch",
                         "local_generative", "openai_compatible", "custom_python"} <= names)
        self.assertFalse(next(m for m in matrix if m["adapter"] == "external_predictions")["needs_gpu"])

    def test_custom_code_is_blocked_by_default(self):
        status = CustomPythonAdapter().status()
        self.assertEqual(status.status, "blocked_policy")
        self.assertTrue(status.arbitrary_code)

    def test_hf_inspection_never_trusts_remote_code(self):
        tmp = tempfile.TemporaryDirectory()
        with open(os.path.join(tmp.name, "config.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"id2label": {"0": "neg", "1": "pos"}}, fh)
        out = HFClassificationAdapter().inspect(tmp.name)
        self.assertEqual(out["labels"], ["neg", "pos"])
        self.assertFalse(out["trust_remote_code"])
        self.assertTrue(out["label_mapping_checked"])
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
