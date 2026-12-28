# -*- coding: utf-8 -*-
"""Product audit: data integrity, ZIP safety, settings, SDK surface."""
import base64
import csv
import hashlib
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
import zipfile
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tools import studio_server as ss  # noqa: E402


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class ProductAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yjp_" + uuid.uuid4().hex[:8])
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
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return json.loads(r.read().decode())

    def save(self, name, rows, preds=None, task="classification"):
        return self.post("/api/dataset_save", {"name": name, "samples_text": jl(rows),
                                               "preds_text": jl(preds) if preds else "",
                                               "task": task})["id"]

    def test_id_variants_and_row_order(self):
        old = [{"qid": "a", "v": 1}, {"qid": "b", "v": 2}]
        new = [{"uid": "b", "v": 2}, {"uid": "a", "v": 1}]
        a, b = self.save("qid", old), self.save("uid", new)
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["summary"], {"added": 0, "deleted": 0, "modified": 0, "unchanged": 2})

    def test_missing_and_duplicate_id(self):
        a = self.save("noid", [{"text": "x"}])
        b = self.save("ok", [{"id": "x", "text": "x"}])
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        self.assertFalse(r["ok"])
        self.assertIn("id", r["error"])
        dup = self.save("dup", [{"id": "x", "v": 1}, {"id": "x", "v": 2}])
        r2 = self.post("/api/dataset_diff", {"a": dup, "b": b})
        self.assertFalse(r2["ok"])
        self.assertIn("duplicate", r2["error"])

    def test_null_empty_and_list_null(self):
        old = [{"id": "a", "note": None, "spans": []}]
        new = [{"id": "a", "note": "", "spans": None}]
        a, b = self.save("null", old), self.save("empty", new)
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        self.assertTrue(r["ok"], r)
        fields = {f["field"]: f for f in r["modified"][0]["fields"]}
        self.assertEqual(fields["note"]["old"], None)
        self.assertEqual(fields["note"]["new"], "")
        self.assertEqual(fields["spans"]["new"], None)
        self.assertEqual(fields["spans"]["old"], [])

    def test_span_coordinate_change_and_original_protection(self):
        old = [{"id": "s1", "gold_spans": [[0, 2], [5, 7]]}]
        new = [{"id": "s1", "gold_spans": [[0, 3], [5, 7]]}]
        a, b = self.save("spanA", old), self.save("spanB", new)
        p = os.path.join(self.home, "datasets", a, "samples.jsonl")
        before = hashlib.sha256(open(p, "rb").read()).hexdigest()
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        after = hashlib.sha256(open(p, "rb").read()).hexdigest()
        self.assertEqual(before, after, "diff must not mutate original dataset")
        self.assertTrue(r["ok"], r)
        f = r["modified"][0]["fields"][0]
        self.assertEqual(f["kind"], "span_changed")
        self.assertEqual(f["old"], [[0, 2], [5, 7]])
        self.assertEqual(f["new"], [[0, 3], [5, 7]])

    def test_zip_redaction_counts_and_independent_read(self):
        rows = [{"id": "a", "text": "x", "gold": "supports"},
                {"id": "b", "text": "y", "gold": "refutes"},
                {"id": "c", "text": "z", "gold": "insufficient"}]
        preds = [{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"},
                 {"id": "c", "pred": "insufficient"}]
        did = self.save("sk-SECRET12345678", rows, preds)
        run = self.post("/api/run", {"samples_text": jl(rows), "preds_text": jl(preds),
                                     "task": "classification", "record": True,
                                     "dataset_id": did, "dataset_name": "sk-SECRET12345678"})
        self.assertTrue(run["ok"], run)
        z = self.post("/api/run_zip", {"id": run["run"]["id"], "include_preds": True})
        self.assertTrue(z["ok"], z)
        raw = base64.b64decode(z["content"])
        self.assertNotIn(b"sk-SECRET12345678", raw, "secret-like dataset name must be redacted")
        zf = zipfile.ZipFile(io.BytesIO(raw))
        names = set(zf.namelist())
        self.assertIn("SHA256SUMS.txt", names)
        per = list(csv.DictReader(io.StringIO(zf.read("per_sample.csv").decode())))
        self.assertEqual(len(per), 3)
        for line in zf.read("SHA256SUMS.txt").decode().splitlines():
            sha, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256(zf.read(name)).hexdigest(), sha)
        # independent read: files parse without repo/db
        self.assertIn("run_id", json.loads(zf.read("manifest.json").decode()))
        self.assertTrue(zf.read("report.md").decode().startswith("# Experiment"))

    def test_settings_endpoint(self):
        s = self.get("/api/settings")
        self.assertTrue(s["ok"])
        self.assertEqual(s["version"], "0.6.0rc1")
        self.assertTrue(s["offline"])
        self.assertEqual(s["bind"], "127.0.0.1")
        self.assertGreaterEqual(len(s["shortcuts"]), 3)

    def test_sdk_surface(self):
        import yuejian_eval as yj
        for name in ("load", "evaluate", "compare", "calibration", "selective_policy",
                     "stress", "export_report", "render", "infer"):
            self.assertTrue(hasattr(yj, name), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
