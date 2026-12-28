# -*- coding: utf-8 -*-
"""RC7 feature tests: validation/quality, mapping confidence, Span CSV round-trip, job progress,
history & dataset management. Real HTTP against the real engine; isolated YJ_STUDIO_HOME."""
import csv
import io
import json
import os
import shutil
import sys
import threading
import time
import unittest
import urllib.request
import uuid
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval as yj  # noqa: E402
from tools import studio_server as ss  # noqa: E402


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


S = [{"id": "a", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "supports"}},
     {"id": "b", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "refutes"}},
     {"id": "c", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "insufficient"}}]
P = [{"id": "a", "status": "completed", "relation": "supports"},
     {"id": "b", "status": "completed", "relation": "refutes"},
     {"id": "c", "status": "completed", "relation": "insufficient"}]


class RC7Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yjrc7_" + uuid.uuid4().hex[:8])
        os.environ["YJ_STUDIO_HOME"] = cls.home
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.thread.join(2); cls.httpd.server_close()
        os.environ.pop("YJ_STUDIO_HOME", None)
        shutil.rmtree(cls.home, ignore_errors=True)

    def post(self, path, obj):
        req = urllib.request.Request(self.base + path, data=json.dumps(obj).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return json.loads(r.read().decode())

    # ---- validation: many error classes locatable ----
    def test_validate_error_classes(self):
        cases = []
        # missing gold column
        cases.append(({"samples_text": jl([{"id": "a", "text": "x"}]), "preds_text": jl([{"id": "a", "pred": "supports"}]), "task": "classification"}, "missing_column"))
        # duplicate id
        cases.append(({"samples_text": jl([{"id": "a", "gold": "supports"}, {"id": "a", "gold": "refutes"}, {"id": "b", "gold": "refutes"}]), "preds_text": jl([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "refutes"}]), "task": "classification"}, "duplicate_id"))
        # invalid label
        cases.append(({"samples_text": jl([{"id": "a", "gold": "banana"}]), "preds_text": jl([{"id": "a", "pred": "supports"}]), "task": "classification"}, "invalid_label"))
        # pred id not in samples
        cases.append(({"samples_text": jl([{"id": "a", "gold": "supports"}]), "preds_text": jl([{"id": "zzz", "pred": "supports"}]), "task": "classification"}, "id_not_in_samples"))
        # span range
        cases.append(({"samples_text": jl([{"id": "s1", "answer": "abc", "gold_spans": [[0, 9]]}]), "preds_text": jl([{"id": "s1", "status": "completed", "spans": []}]), "task": "span"}, "span_range"))
        # span text mismatch
        cases.append(({"samples_text": jl([{"id": "s1", "answer": "abc", "gold_spans": [{"start": 0, "end": 2, "text": "zz"}]}]), "preds_text": jl([{"id": "s1", "status": "completed", "spans": []}]), "task": "span"}, "span_text_mismatch"))
        for i, (body, code) in enumerate(cases):
            r = self.post("/api/validate", body)
            self.assertFalse(r["ok"], (i, r))
            codes = {e["code"] for e in r["errors"]}
            self.assertIn(code, codes, (i, code, codes))
            e = next(e for e in r["errors"] if e["code"] == code)
            self.assertTrue(e["row"] >= 0 and "message" in e and "fix" in e)
        # quality fields
        good = self.post("/api/validate", {"samples_text": jl(S), "preds_text": jl(P), "task": "classification"})
        self.assertTrue(good["ok"])
        self.assertEqual(good["quality"]["samples_rows"], 3)
        self.assertIn("null_rate", good["quality"])

    def test_mapping_confidence(self):
        r = self.post("/api/inspect", {"samples_text": "id,claim,evidence,gold\nc1,x,e,supports\n", "preds_text": "id,pred\nc1,supports\n"})
        self.assertTrue(r["ok"])
        self.assertTrue(r["samples"]["count"] == 1)

    # ---- Span CSV round-trip ----
    def test_span_csv_roundtrip(self):
        d = os.path.join(HERE, "tools", "data", "span_w02")
        g = open(os.path.join(d, "spans_w02_samples.jsonl"), encoding="utf-8").read()
        p = open(os.path.join(d, "w02_h0_preds.jsonl"), encoding="utf-8").read()
        run = self.post("/api/run", {"samples_text": g, "preds_text": p, "task": "span"})
        self.assertTrue(run["ok"], run)
        det = self.post("/api/export", {"payload": run, "task": "span", "fmt": "csv"})
        self.assertTrue(det["ok"], det)
        self.assertEqual(det["filename"], "span_details.csv")
        rows = list(csv.DictReader(io.StringIO(det["content"].lstrip("\ufeff"))))
        self.assertEqual(len(rows), run["n_samples"])
        self.assertIn("coordinate", rows[0])
        # gold spans cell must round-trip exactly for a row that has spans
        gold_by = {str(x["id"]): x.get("gold_spans") for x in run["gold"]}
        checked = 0
        for row in rows:
            exp = gold_by.get(row["sample_id"])
            if exp:
                self.assertEqual(json.loads(row["gold_spans"]), exp)
                checked += 1
        self.assertGreater(checked, 0)
        summ = self.post("/api/export", {"payload": run, "task": "span", "fmt": "csv_summary"})
        self.assertTrue(summ["ok"])
        srows = list(csv.DictReader(io.StringIO(summ["content"].lstrip("\ufeff"))))
        self.assertEqual(len(srows), 1)
        self.assertAlmostEqual(float(srows[0]["f1"]), 0.8676, places=3)
        self.assertEqual(srows[0]["coordinate"], "Unicode codepoint half-open [start,end)")

    # ---- job lifecycle ----
    def _wait_job(self, jid):
        for _ in range(600):
            s = self.post("/api/job_status", {"id": jid})
            if s["status"] in ("done", "error", "cancelled"):
                return s
            time.sleep(0.05)
        self.fail("job timeout")

    def test_job_progress_and_result(self):
        r = self.post("/api/job_start", {"samples_text": jl(S), "preds_text": jl(P), "task": "classification"})
        self.assertTrue(r["ok"], r)
        self.assertFalse(self.post("/api/job_cancel", {"id": "nope"})["ok"])
        s = self._wait_job(r["job_id"])
        self.assertEqual(s["status"], "done", s)
        self.assertAlmostEqual(s["result"]["metrics"]["macro_f1"], 1.0, places=6)
        self.assertGreaterEqual(s["progress"]["processed"], 1)
        self.assertIn("stage", s["progress"])

    # ---- history + dataset management ----
    def test_dataset_meta_copy_and_history(self):
        ds = self.post("/api/dataset_save", {"name": "rc7ds", "samples_text": jl(S), "preds_text": jl(P),
                                            "task": "classification", "source": "unit-test"})
        self.assertTrue(ds["ok"], ds)
        meta = ds["dataset"]
        self.assertEqual(meta["samples_count"], 3)
        self.assertEqual(len(meta["sha256"]), 64)
        self.assertEqual(meta["version"], 1)
        cp = self.post("/api/dataset_copy", {"id": meta["id"]})
        self.assertTrue(cp["ok"], cp)
        self.assertEqual(cp["dataset"]["version"], 2)
        self.assertEqual(cp["dataset"]["parent_id"], meta["id"])
        # run referencing dataset -> delete protected until force
        jr = self.post("/api/job_start", {"samples_text": jl(S), "preds_text": jl(P), "task": "classification",
                                          "record": True, "dataset_id": meta["id"], "dataset_name": "rc7ds"})
        s = self._wait_job(jr["job_id"]); self.assertEqual(s["status"], "done", s)
        self.assertIsNotNone(s["result"].get("run"))
        hsearch = self.post("/api/history_search", {"q": "rc7ds"})
        self.assertTrue(hsearch["ok"])
        self.assertGreaterEqual(hsearch["total"], 1)
        run_id = hsearch["runs"][0]["id"]
        cpconf = self.post("/api/history_copy", {"id": run_id})
        self.assertTrue(cpconf["ok"]); self.assertEqual(cpconf["dataset_id"], meta["id"])
        rr = self.post("/api/history_rerun", {"id": run_id})
        self.assertTrue(rr["ok"], rr)
        self.assertAlmostEqual(rr["metrics"]["macro_f1"], 1.0, places=6)
        de = self.post("/api/dataset_delete", {"id": meta["id"]})
        self.assertFalse(de["ok"]); self.assertTrue(de.get("need_force"))
        de2 = self.post("/api/dataset_delete", {"id": meta["id"], "force": True})
        self.assertTrue(de2["ok"]); self.assertTrue(de2["originals_kept"])
        hd = self.post("/api/history_delete", {"id": run_id})
        self.assertTrue(hd["ok"])

    def test_templates_endpoint(self):
        t = self.get("/api/templates")
        self.assertTrue(t["ok"])
        for task in ("classification", "span"):
            self.assertIn("samples", t[task]); self.assertIn("preds", t[task])


if __name__ == "__main__":
    unittest.main(verbosity=2)
