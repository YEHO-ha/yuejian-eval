# -*- coding: utf-8 -*-
"""Issue #3: dataset diff, experiment ZIP, batch history delete."""
import base64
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
import zipfile
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tools import studio_server as ss  # noqa: E402


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


def rows_v1():
    return [
        {"id": "a", "text": "hello", "gold": "supports", "gold_spans": [[0, 2]]},
        {"id": "b", "text": "world", "gold": "refutes", "gold_spans": []},
        {"id": "c", "text": "same", "gold": "insufficient", "gold_spans": [[1, 2]]},
        {"id": "d", "text": "deleted", "gold": "supports", "gold_spans": []},
    ]


def rows_v2():
    return [
        {"id": "a", "text": "hello2", "gold": "supports", "gold_spans": [[0, 3]]},   # text + span changed
        {"id": "b", "text": "world", "gold": "insufficient", "gold_spans": []},      # label changed
        {"id": "c", "text": "same", "gold": "insufficient", "gold_spans": [[1, 2]]}, # unchanged
        {"id": "e", "text": "added", "gold": "refutes", "gold_spans": []},           # added
    ]


class UIUXTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yju_" + uuid.uuid4().hex[:8])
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

    def _save(self, name, rows, preds=None):
        return self.post("/api/dataset_save", {"name": name, "samples_text": jl(rows),
                                               "preds_text": jl(preds) if preds else "", "task": "classification"})["id"]

    def test_dataset_diff(self):
        a = self._save("v1", rows_v1())
        b = self._save("v2", rows_v2())
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["summary"], {"added": 1, "deleted": 1, "modified": 2, "unchanged": 1})
        self.assertEqual(r["id_field"], "id")
        mod = {m["id"]: m["fields"] for m in r["modified"]}
        self.assertEqual({f["field"] for f in mod["a"]}, {"text", "gold_spans"})
        self.assertEqual(mod["b"][0]["field"], "gold")
        self.assertEqual(r["deleted"][0]["id"], "d")
        self.assertEqual(r["added"][0]["id"], "e")
        self.assertEqual(len(r["a"]["sha256"]), 64)
        self.assertEqual(len(r["b"]["sha256"]), 64)

    def test_dataset_diff_errors(self):
        a = self._save("dup", [{"id": "x", "text": "1"}, {"id": "x", "text": "2"}])
        b = self._save("ok", [{"id": "x", "text": "1"}])
        r = self.post("/api/dataset_diff", {"a": a, "b": b})
        self.assertFalse(r["ok"])
        self.assertIn("duplicate", r["error"])

    def test_ui_markers(self):
        h = ss.STUDIO_HTML
        for marker in ("themeBtn", "toggleTheme", "btnDiff", "dataset_diff", "batchDelRuns",
                       "histZip", "run_zip", "focus-visible", "sr-only", "view-settings",
                       "loadSettings", "dsSearch", "renderInfTable", "btnCopyDiag",
                       "快捷键", "127.0.0.1"):
            self.assertIn(marker, h)
        self.assertIn("light", h)

    def test_run_zip_and_batch_delete(self):
        rows = [{"id": "a", "text": "x", "gold": "supports"},
                {"id": "b", "text": "y", "gold": "refutes"}]
        preds = [{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"}]
        did = self._save("zipds", rows, preds)
        run = self.post("/api/run", {"samples_text": jl(rows), "preds_text": jl(preds),
                                     "task": "classification", "record": True, "dataset_id": did,
                                     "dataset_name": "zipds"})
        self.assertTrue(run["ok"], run)
        rid = run["run"]["id"]
        z = self.post("/api/run_zip", {"id": rid, "include_preds": True})
        self.assertTrue(z["ok"], z)
        data = base64.b64decode(z["content"])
        zf = zipfile.ZipFile(io.BytesIO(data))
        names = set(zf.namelist())
        for n in ("manifest.json", "metrics.json", "report.md", "per_sample.csv", "errors.csv",
                  "run.log", "SHA256SUMS.txt", "preds.jsonl"):
            self.assertIn(n, names)
        manifest = json.loads(zf.read("manifest.json").decode())
        self.assertEqual(manifest["run_id"], rid)
        sums = zf.read("SHA256SUMS.txt").decode().splitlines()
        self.assertEqual(len(sums), len(names) - 1)  # sums excludes itself
        import hashlib
        for line in sums:
            sha, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256(zf.read(name)).hexdigest(), sha)
        per = list(csv.DictReader(io.StringIO(zf.read("per_sample.csv").decode())))
        self.assertEqual(len(per), 2)
        # batch delete two runs, dataset must survive
        run2 = self.post("/api/run", {"samples_text": jl(rows), "preds_text": jl(preds),
                                      "task": "classification", "record": True, "dataset_id": did})
        self.assertTrue(run2["ok"])
        hd = self.post("/api/history_delete", {"ids": [rid, run2["run"]["id"]]})
        self.assertTrue(hd["ok"])
        self.assertEqual(hd["removed"], 2)
        store = self.post("/api/dataset_meta", {"id": did})
        self.assertTrue(store["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
