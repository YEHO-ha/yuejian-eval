"""Local project store regression: datasets save/list/load/delete + run history, isolated via YJ_STUDIO_HOME.
Real HTTP; same engine. No mocks.
"""
import json
import os
import shutil
import sys
import threading
import unittest
import urllib.request
import uuid
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval as yj  # noqa: E402
from tools import studio_server as ss  # noqa: E402

S = [{"id": "a", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "supports"}},
     {"id": "b", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "refutes"}},
     {"id": "c", "question": "Q", "answer": "A", "evidence": [{"id": "E", "text": "t"}], "reference": {"relation": "insufficient"}}]
P = [{"id": "a", "status": "completed", "relation": "supports", "evidence_ids": ["E"]},
     {"id": "b", "status": "completed", "relation": "refutes", "evidence_ids": ["E"]},
     {"id": "c", "status": "completed", "relation": "insufficient", "evidence_ids": []}]


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class StudioStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yjstore_" + uuid.uuid4().hex[:8])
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
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return json.loads(r.read().decode())

    def test_1_save_load_delete(self):
        r = self.post("/api/dataset_save", {"name": "toy", "samples_text": jl(S), "preds_text": jl(P), "task": "classification"})
        self.assertTrue(r["ok"], r)
        did = r["id"]
        st = self.get("/api/store")
        self.assertTrue(any(d["id"] == did and d["name"] == "toy" for d in st["datasets"]))
        ld = self.post("/api/dataset_load", {"id": did})
        self.assertTrue(ld["ok"], ld)
        self.assertEqual(ld["samples_text"].strip(), jl(S).strip())
        self.assertEqual(ld["task"], "classification")
        de = self.post("/api/dataset_delete", {"id": did})
        self.assertTrue(de["ok"])
        st2 = self.get("/api/store")
        self.assertFalse(any(d["id"] == did for d in st2["datasets"]))

    def test_2_empty_samples_rejected(self):
        r = self.post("/api/dataset_save", {"name": "x", "samples_text": ""})
        self.assertFalse(r["ok"]); self.assertIn("empty", r["error"].lower())

    def test_3_load_unknown(self):
        r = self.post("/api/dataset_load", {"id": "nope"})
        self.assertFalse(r["ok"])

    def test_4_run_records_history(self):
        before = len(self.get("/api/store")["runs"])
        rr = self.post("/api/run", {"samples_text": jl(S), "preds_text": jl(P), "task": "classification", "record": True})
        self.assertTrue(rr["ok"], rr)
        runs = self.get("/api/store")["runs"]
        self.assertGreater(len(runs), before)
        self.assertEqual(runs[0]["task"], "classification")
        self.assertAlmostEqual(runs[0]["metrics"]["macro_f1"], 1.0, places=6)

    def test_5_history_clear(self):
        self.post("/api/run", {"samples_text": jl(S), "preds_text": jl(P), "task": "classification", "record": True})
        self.post("/api/history_clear", {})
        self.assertEqual(self.get("/api/store")["runs"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
