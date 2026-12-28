"""CLI --local-model tests (stub adapter; no torch). Run: python -m unittest test_cli_local."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

import yuejian_eval as y
import local_backend
from test_local_backend import StubAdapter


def write_samples():
    rows = [
        {"id": "s1", "group_id": "g", "lang": "zh", "question": "q1", "answer": "苹果是水果",
         "evidence": [{"id": "E1", "text": "苹果属于水果。"}],
         "reference": {"relation": "supports", "evidence_ids": ["E1"], "spans": []}},
        {"id": "s2", "group_id": "g", "lang": "yue", "question": "q2", "answer": "会议改到四点",
         "evidence": [{"id": "E1", "text": "会议三点举行。"}],
         "reference": {"relation": "refutes", "evidence_ids": ["E1"],
                       "spans": [{"start": 0, "end": 2, "text": "会议"}]}},
        {"id": "s3", "group_id": "g", "lang": "en", "question": "q3", "answer": "计划明年上线",
         "evidence": [{"id": "E1", "text": "资料未提及。"}],
         "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}},
    ]
    path = os.path.join(tempfile.mkdtemp(), "samples.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


class CliLocalModelTests(unittest.TestCase):
    def setUp(self):
        self._orig = local_backend.LocalRelationAdapter
        self._argv = sys.argv

    def tearDown(self):
        local_backend.LocalRelationAdapter = self._orig
        sys.argv = self._argv

    def test_local_model_end_to_end(self):
        local_backend.LocalRelationAdapter = lambda *a, **k: StubAdapter([0, 0, 5])
        path = write_samples()
        sys.argv = ["yuejian", path, "--local-model", "dummy-dir"]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            y.main()
        result = json.loads(buf.getvalue())
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["status"].get("completed"), 3)

    def test_baseline_regression(self):
        def factory(model_dir, *a, **k):
            return StubAdapter([5, 0, 0]) if "base" in str(model_dir) else StubAdapter([0, 0, 5])
        local_backend.LocalRelationAdapter = factory
        path = write_samples()
        sys.argv = ["yuejian", path, "--local-model", "cur", "--baseline-local-model", "base"]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            y.main()
        result = json.loads(buf.getvalue())
        self.assertIn("baseline", result)
        self.assertTrue(any("outcome" in it for it in result["items"].values()))

    def test_save_predictions(self):
        local_backend.LocalRelationAdapter = lambda *a, **k: StubAdapter([0, 0, 5])
        path = write_samples()
        outp = os.path.join(tempfile.mkdtemp(), "preds.jsonl")
        sys.argv = ["yuejian", path, "--local-model", "d", "--save-predictions", outp]
        with contextlib.redirect_stdout(io.StringIO()):
            y.main()
        lines = [l for l in open(outp, encoding="utf-8") if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(json.loads(lines[0])["status"], "completed")

    def test_version_attr(self):
        self.assertRegex(y.__version__, r"^\d+\.\d+\.\d+([.-]?(rc|a|b)\d+)?$")

    def test_mutually_exclusive(self):
        path = write_samples()
        sys.argv = ["yuejian", path, "--local-model", "dummy", "--predictions", "whatever.jsonl"]
        with self.assertRaises(SystemExit):
            y.main()

    def test_bad_label_order(self):
        path = write_samples()
        sys.argv = ["yuejian", path, "--local-model", "dummy", "--label-order", "a,b"]
        with self.assertRaises(SystemExit):
            y.main()

    def _write_pairs(self):
        pairs = [{"pair_id": "p1", "kind": "remove", "lang": "zh", "question": "q", "answer": "a",
                  "evidence": [{"id": "E1", "text": "x"}],
                  "original_evidence": [{"id": "E1", "text": "x"}],
                  "parent_relation": "supports", "expected_relation": "insufficient"}]
        path = os.path.join(tempfile.mkdtemp(), "pairs.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for p in pairs:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
        return path

    def test_stress_eval(self):
        local_backend.LocalRelationAdapter = lambda *a, **k: StubAdapter([0, 0, 5])
        pairs = self._write_pairs()
        sys.argv = ["yuejian", "--stress-eval", pairs, "--local-model", "d"]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            y.main()
        rep = json.loads(buf.getvalue())
        self.assertEqual(rep["pairs"], 1)
        self.assertEqual(rep["stress_acc"], 1.0)
        self.assertEqual(rep["hold_acc"], 0.0)

    def test_stress_eval_requires_model(self):
        pairs = self._write_pairs()
        sys.argv = ["yuejian", "--stress-eval", pairs]
        with self.assertRaises(SystemExit):
            y.main()

    def test_no_samples_errors(self):
        sys.argv = ["yuejian"]
        with self.assertRaises(SystemExit):
            y.main()


if __name__ == "__main__":
    unittest.main()
