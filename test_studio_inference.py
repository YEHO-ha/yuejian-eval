# -*- coding: utf-8 -*-
"""Issue #2 D/E: Studio inference job, prediction artifacts, and hand-off into evaluation."""
import json
import os
import shutil
import threading
import time
import unittest
import urllib.request
import uuid
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, HERE)
from tools import studio_server as ss  # noqa: E402

S = [
    {"id": "s1", "question": "Q1", "answer": "A1", "evidence": [{"id": "E1", "text": "支持内容"}], "reference": {"relation": "supports"}},
    {"id": "s2", "question": "Q2", "answer": "A2", "evidence": [{"id": "E2", "text": "明显反驳"}], "reference": {"relation": "refutes"}},
    {"id": "s3", "question": "Q3", "answer": "A3", "evidence": [{"id": "E3", "text": "无法确定"}], "reference": {"relation": "insufficient"}},
]


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class InferenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yji_" + uuid.uuid4().hex[:8])
        os.environ["YJ_STUDIO_HOME"] = cls.home
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.t = threading.Thread(target=cls.httpd.serve_forever, daemon=True); cls.t.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.t.join(2); cls.httpd.server_close()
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

    def _wait(self, jid, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            s = self.post("/api/job_status", {"id": jid})
            if s["status"] in ("done", "error", "cancelled"):
                return s
            time.sleep(0.1)
        self.fail("job timeout")

    def test_catalog_and_preflight(self):
        r = self.get("/api/adapters")
        self.assertTrue(r["ok"])
        ids = {a["adapter_id"] for a in r["adapters"]}
        self.assertEqual(ids, {"baseline-heuristic", "local-hf", "openai-compatible", "local-hf-span"})
        t = self.post("/api/adapter_test", {"adapter_id": "baseline-heuristic", "config": {}})
        self.assertTrue(t["ok"])
        hf = self.post("/api/adapter_test", {"adapter_id": "local-hf", "config": {"model_dir": ""}})
        self.assertFalse(hf["ok"])

    def test_full_inference_then_eval(self):
        ds = self.post("/api/dataset_save", {"name": "infds", "samples_text": jl(S), "task": "classification", "source": "test"})
        self.assertTrue(ds["ok"])
        did = ds["id"]
        r = self.post("/api/infer_start", {"dataset_id": did, "adapter_id": "baseline-heuristic", "task": "classification", "config": {}})
        self.assertTrue(r["ok"], r)
        s = self._wait(r["job_id"])
        self.assertEqual(s["status"], "done", s)
        inf = s["result"]["inference"]
        self.assertEqual(inf["coverage"], 1.0)
        self.assertEqual(inf["completed"], 3)
        self.assertEqual(len(inf["preds_sha256"]), 64)
        self.assertEqual(inf["dataset_id"], did)
        self.assertFalse(inf["adapter"]["is_model"])  # never claims a real model
        lst = self.get("/api/inference_list")
        self.assertGreaterEqual(len(lst["inferences"]), 1)
        dl = self.post("/api/inference_download", {"id": inf["inference_id"], "which": "preds"})
        self.assertTrue(dl["ok"])
        self.assertEqual(len([l for l in dl["content"].splitlines() if l.strip()]), 3)
        ld = self.post("/api/inference_load", {"id": inf["inference_id"]})
        self.assertTrue(ld["ok"])
        run = self.post("/api/run", {"samples_text": ld["samples_text"], "preds_text": ld["preds_text"], "task": "classification"})
        self.assertTrue(run["ok"], run)
        self.assertAlmostEqual(run["metrics"]["macro_f1"], 1.0, places=6)
        self.assertEqual(run["metrics"]["total"], 3)

    def test_missing_dependency_job_is_error(self):
        ds = self.post("/api/dataset_save", {"name": "infds2", "samples_text": jl(S), "task": "classification"})
        r = self.post("/api/infer_start", {"dataset_id": ds["id"], "adapter_id": "local-hf",
                                          "task": "classification", "config": {"model_dir": ""}})
        s = self._wait(r["job_id"])
        self.assertEqual(s["status"], "error")
        self.assertTrue(s["error"])

    def test_infer_without_samples_rejected(self):
        r = self.post("/api/infer_start", {"adapter_id": "baseline-heuristic", "task": "classification",
                                          "config": {}, "samples_text": ""})
        s = self._wait(r["job_id"])
        self.assertEqual(s["status"], "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
