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


if __name__ == "__main__":
    unittest.main()
