# -*- coding: utf-8 -*-
"""R2 ZIP security regression: secrets may never appear in ZIP bytes."""
import base64
import csv
import io
import json
import os
import shutil
import sys
import threading
import unittest
import urllib.request
import uuid
import zipfile
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tools import studio_server as ss  # noqa: E402

SECRETS = {
    "api_key": "sk-live-ABCDEFGH12345678",
    "token": "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
    "password": "hunter2-SuperSecret",
    "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.signature123",
    "secret": "plain-secret-value-999",
    "credential": "AKIAIOSFODNN7EXAMPLE",
}


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class ZipSecurityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yjsec_" + uuid.uuid4().hex[:8])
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

    def test_sensitive_keys_values_and_formats_absent_from_zip(self):
        rows = [
            {"id": "a", "text": "支持内容", "gold": "supports"},
            {"id": "b", "text": "反驳内容", "gold": "refutes"},
            {"id": "c", "text": "无法确定", "gold": "insufficient"},
        ]
        preds = [{"id": r["id"], "pred": r["gold"]} for r in rows]
        # Put secret-looking names/values into dataset name and persisted run params.
        dataset_name = "安全测试 sk-BADSHOULDNOTLEAK12345678"
        save = self.post("/api/dataset_save", {"name": dataset_name, "samples_text": jl(rows),
                                               "preds_text": jl(preds), "task": "classification"})
        run = self.post("/api/run", {"samples_text": jl(rows), "preds_text": jl(preds),
                                     "task": "classification", "record": True,
                                     "dataset_id": save["id"], "dataset_name": dataset_name})
        self.assertTrue(run["ok"], run)
        # Simulate a run whose persisted structured params contain all sensitive keys.
        idx = ss._load_index(self.home)
        target = next(r for r in idx["runs"] if r["id"] == run["run"]["id"])
        target["params"] = dict(SECRETS)
        ss._save_index(self.home, idx)
        z = self.post("/api/run_zip", {"id": run["run"]["id"], "include_preds": True})
        self.assertTrue(z["ok"], z)
        raw = base64.b64decode(z["content"])
        for value in SECRETS.values():
            self.assertNotIn(value.encode(), raw, "secret leaked: %s" % value)
        self.assertNotIn(b"sk-BADSHOULDNOTLEAK12345678", raw)
        # still a valid independently readable ZIP with sample count
        zf = zipfile.ZipFile(io.BytesIO(raw))
        per = list(csv.DictReader(io.StringIO(zf.read("per_sample.csv").decode())))
        self.assertEqual(len(per), 3)
        self.assertIn("SHA256SUMS.txt", zf.namelist())
        for line in zf.read("SHA256SUMS.txt").decode().splitlines():
            sha, name = line.split("  ", 1)
            import hashlib
            self.assertEqual(hashlib.sha256(zf.read(name)).hexdigest(), sha)

    def test_plain_string_and_key_value_in_free_text(self):
        rows = [
            {"id": "a", "text": "token=%s" % SECRETS["token"], "gold": "supports"},
            {"id": "b", "text": "password=%s" % SECRETS["password"], "gold": "refutes"},
            {"id": "c", "text": "authorization: %s" % SECRETS["authorization"], "gold": "insufficient"},
        ]
        preds = [{"id": r["id"], "pred": r["gold"]} for r in rows]
        save = self.post("/api/dataset_save", {"name": "free text", "samples_text": jl(rows),
                                               "preds_text": jl(preds), "task": "classification"})
        run = self.post("/api/run", {"samples_text": jl(rows), "preds_text": jl(preds),
                                     "task": "classification", "record": True,
                                     "dataset_id": save["id"], "dataset_name": "free text"})
        self.assertTrue(run["ok"], run)
        # make predictions include the raw answer text; include_preds exercises another artifact
        z = self.post("/api/run_zip", {"id": run["run"]["id"], "include_preds": True})
        raw = base64.b64decode(z["content"])
        for value in (SECRETS["token"], SECRETS["password"], SECRETS["authorization"]):
            self.assertNotIn(value.encode(), raw, "free-text secret leaked: %s" % value)

    def test_unit_sanitizer_patterns(self):
        text = "api_key=abc123secret&token: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456 password=hunter2"
        out = ss._sanitize_text(text)
        self.assertNotIn("abc123secret", out)
        self.assertNotIn("ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456", out)
        self.assertNotIn("hunter2", out)
        obj = ss._sanitize_obj({"API_KEY": "x1", "normal": "ok", "nested": {"password": "p2"}})
        self.assertEqual(obj["API_KEY"], "***REDACTED***")
        self.assertEqual(obj["nested"]["password"], "***REDACTED***")
        self.assertEqual(obj["normal"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
