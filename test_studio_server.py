"""Regression tests for the interactive localhost Studio (tools/studio_server.py).

Starts the real HTTP server on an ephemeral 127.0.0.1 port and drives it with real requests, asserting
that Studio returns EXACTLY what the same yuejian_eval engine returns (Studio == CLI core), for
classification (JSONL + CSV mapping), character-span, baseline comparison, and HTML export.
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

# canonical classification sample (6 rows, 3 classes) — genuine schema, no evidence ids on gold
SAMPLES = [
    {"id": "c1", "question": "A", "answer": "A", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "A holds"}], "reference": {"relation": "supports", "spans": None, "evidence_ids": None}},
    {"id": "c2", "question": "B", "answer": "B", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "B contradicts"}], "reference": {"relation": "refutes", "spans": None, "evidence_ids": None}},
    {"id": "c3", "question": "C", "answer": "C", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "unrelated"}], "reference": {"relation": "insufficient", "spans": None, "evidence_ids": None}},
    {"id": "c4", "question": "D", "answer": "D", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "D holds"}], "reference": {"relation": "supports", "spans": None, "evidence_ids": None}},
    {"id": "c5", "question": "E", "answer": "E", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "E contradicts"}], "reference": {"relation": "refutes", "spans": None, "evidence_ids": None}},
    {"id": "c6", "question": "F", "answer": "F", "group_id": "g", "lang": "en",
     "evidence": [{"id": "E1", "text": "F unrelated"}], "reference": {"relation": "insufficient", "spans": None, "evidence_ids": None}},
]
PREDS = [
    {"id": "c1", "status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
    {"id": "c2", "status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},   # wrong
    {"id": "c3", "status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
    {"id": "c4", "status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
    {"id": "c5", "status": "completed", "relation": "refutes", "evidence_ids": ["E1"], "spans": []},
    {"id": "c6", "status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
]
BASELINE = [{"id": r["id"], "status": "completed", "relation": "supports" if r["id"] not in ("c3", "c6") else "insufficient",
             "evidence_ids": ["E1"] if r["id"] not in ("c3", "c6") else [], "spans": []} for r in SAMPLES]


def _jsonl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class StudioServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(2)
        cls.httpd.server_close()

    def post(self, path, obj):
        req = urllib.request.Request(self.base + path, data=json.dumps(obj).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return r.read().decode("utf-8")

    def _engine_macro(self):
        tmp = ss._workdir()
        try:
            sp = ss._tmp_write(tmp, "s.jsonl", SAMPLES)
            pp = ss._tmp_write(tmp, "p.jsonl", PREDS)
            samples = yj.load(sp)
            preds = yj.load(pp, samples)
            return yj.evaluate(samples, preds)["macro_f1"]
        finally:
            for f in os.listdir(tmp):
                os.unlink(os.path.join(tmp, f))
            os.rmdir(tmp)

    def test_index_and_health(self):
        html = self.get("/")
        self.assertIn("YueJian Studio", html)
        for marker in ("view-home", "view-work", "view-data", "view-hist", 'class="tab active"', "运行历史"):
            self.assertIn(marker, html)  # multi-view workspace present
        h = json.loads(self.get("/api/health"))
        self.assertTrue(h["ok"])
        self.assertEqual(h["bind"], "127.0.0.1")

    def test_classification_matches_engine(self):
        r = self.post("/api/run", {"samples_text": _jsonl(SAMPLES), "preds_text": _jsonl(PREDS), "task": "classification"})
        self.assertTrue(r["ok"], r.get("error"))
        self.assertAlmostEqual(r["metrics"]["macro_f1"], self._engine_macro(), places=12)
        self.assertEqual(r["n_samples"], 6)

    def test_csv_mapping(self):
        scsv = "id,claim,evidence,gold\nc1,A,A holds,supports\nc2,B,B contradicts,refutes\n"
        pcsv = "id,pred\nc1,supports\nc2,refutes\n"
        ins = self.post("/api/inspect", {"samples_text": scsv, "preds_text": pcsv})
        self.assertEqual(ins["task"], "classification")
        r = self.post("/api/run", {"samples_text": scsv, "preds_text": pcsv, "task": "classification"})
        self.assertTrue(r["ok"], r.get("error"))
        self.assertIsNone(r["metrics"]["macro_f1"])  # only 2 classes present -> macro N/A (correct)
        self.assertAlmostEqual(r["metrics"]["accuracy"], 1.0)

    def test_compare_regression(self):
        r = self.post("/api/run", {"samples_text": _jsonl(SAMPLES), "preds_text": _jsonl(PREDS),
                                   "baseline_text": _jsonl(BASELINE), "task": "classification"})
        self.assertTrue(r["ok"], r.get("error"))
        self.assertIn("regression", r)
        self.assertEqual(sum(r["regression"].values()), 6)  # fixed denominator = all samples

    def test_span_matches_engine(self):
        d = os.path.join(HERE, "tools", "data", "span_w02")
        with open(os.path.join(d, "spans_w02_samples.jsonl"), encoding="utf-8") as f:
            g = f.read()
        with open(os.path.join(d, "w02_h0_preds.jsonl"), encoding="utf-8") as f:
            p = f.read()
        r = self.post("/api/run", {"samples_text": g, "preds_text": p, "task": "span"})
        self.assertTrue(r["ok"], r.get("error"))
        self.assertAlmostEqual(r["metrics"]["f1"], 0.8676, places=4)

    def test_export_html(self):
        e = self.post("/api/export", {"fmt": "html", "samples_text": _jsonl(SAMPLES),
                                      "preds_text": _jsonl(PREDS), "task": "classification", "title": "T"})
        self.assertTrue(e["ok"], e.get("error"))
        self.assertEqual(e["filename"], "report.html")
        self.assertIn("YueJian Studio", e["content"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
