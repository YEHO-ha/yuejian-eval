"""Error-handling regression for the Studio server (P0-D): malformed / edge inputs must return a clean
{ok:false,error:...} with HTTP 200, never crash the server. Reuses the real engine; no mocks.
"""
import json
import os
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval as yj  # noqa: E402
from tools import studio_server as ss  # noqa: E402


def _jsonl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


GOOD_S = [{"id": "a", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}],
           "reference": {"relation": "supports"}},
          {"id": "b", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}],
           "reference": {"relation": "refutes"}}]
GOOD_P = [{"id": "a", "status": "completed", "relation": "supports", "evidence_ids": ["E"]},
          {"id": "b", "status": "completed", "relation": "refutes", "evidence_ids": ["E"]}]


class StudioErrorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.thread.join(2); cls.httpd.server_close()

    def post(self, path, obj):
        req = urllib.request.Request(self.base + path, data=json.dumps(obj).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            self.assertEqual(r.status, 200)  # errors are 200 + ok:false, never 500
            return json.loads(r.read().decode())

    def assertErr(self, r, needle=None):
        self.assertFalse(r.get("ok"), r)
        self.assertTrue(isinstance(r.get("error"), str) and r["error"], r)
        if needle:
            self.assertIn(needle.lower(), r["error"].lower())

    def test_01_empty_samples_inspect(self):
        self.assertErr(self.post("/api/inspect", {"samples_text": ""}), "empty")

    def test_02_bad_json(self):
        self.assertErr(self.post("/api/run", {"samples_text": "{not json", "preds_text": _jsonl(GOOD_P),
                                              "task": "classification"}), "json")

    def test_03_classification_without_preds(self):
        self.assertErr(self.post("/api/run", {"samples_text": _jsonl(GOOD_S), "task": "classification"}),
                       "predictions")

    def test_04_duplicate_sample_id(self):
        bad = GOOD_S + [dict(GOOD_S[0])]
        self.assertErr(self.post("/api/run", {"samples_text": _jsonl(bad), "preds_text": _jsonl(GOOD_P),
                                              "task": "classification"}))

    def test_05_invalid_gold_label(self):
        bad = [{"id": "a", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}],
                "reference": {"relation": "banana"}}]
        self.assertErr(self.post("/api/run", {"samples_text": _jsonl(bad), "preds_text": _jsonl([GOOD_P[0]]),
                                              "task": "classification"}))

    def test_06_span_out_of_range(self):
        s = [{"id": "s1", "answer": "abc", "gold_spans": [[0, 1]]}]
        p = [{"id": "s1", "status": "completed", "spans": [{"start": 0, "end": 9999}]}]
        self.assertErr(self.post("/api/run", {"samples_text": _jsonl(s), "preds_text": _jsonl(p),
                                              "task": "span"}))

    def test_07_valid_still_ok(self):
        r = self.post("/api/run", {"samples_text": _jsonl(GOOD_S), "preds_text": _jsonl(GOOD_P),
                                   "task": "classification"})
        self.assertTrue(r["ok"], r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
