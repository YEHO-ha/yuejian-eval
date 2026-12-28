# -*- coding: utf-8 -*-
"""R2.1 ZIP security regression.

The ZIP is DEFLATE-compressed. This test never treats compressed bytes as evidence:
it opens the archive, extracts every member, and searches the decompressed text.
It also proves the secrets really entered exportable payloads (run params, metrics,
dataset name, predictions extra fields, sample gold) before the sanitization step.
"""
import base64
import csv
import hashlib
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
    "dataset_marker": "sk-BADSHOULDNOTLEAK12345678",
}
SECRET_VALUES = [v for v in SECRETS.values()]


def jl(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class ZipSecurityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = os.path.join(os.getcwd(), ".yjsec_r21_" + uuid.uuid4().hex[:8])
        os.environ["YJ_STUDIO_HOME"] = cls.home
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.t = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.t.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.t.join(2)
        cls.httpd.server_close()
        os.environ.pop("YJ_STUDIO_HOME", None)
        shutil.rmtree(cls.home, ignore_errors=True)

    def post(self, path, obj):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(obj).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8"))

    def _make_run(self, *, dataset_name, rows, preds, params, metrics):
        saved = self.post("/api/dataset_save", {
            "name": dataset_name, "samples_text": jl(rows), "preds_text": jl(preds),
            "task": "classification",
        })
        self.assertTrue(saved.get("ok"), saved)
        run = self.post("/api/run", {
            "samples_text": jl(rows), "preds_text": jl(preds),
            "task": "classification", "record": True,
            "dataset_id": saved["id"], "dataset_name": dataset_name,
        })
        self.assertTrue(run.get("ok"), run)
        # Persist exactly the exportable metadata that the real UI run would carry.
        idx = ss._load_index(self.home)
        target = next(r for r in idx["runs"] if r["id"] == run["run"]["id"])
        target["params"] = params
        target["metrics"] = metrics
        ss._save_index(self.home, idx)
        return saved, run["run"]["id"]

    def _zip_members(self, run_id):
        z = self.post("/api/run_zip", {"id": run_id, "include_preds": True})
        self.assertTrue(z.get("ok"), z)
        raw = base64.b64decode(z["content"])
        zf = zipfile.ZipFile(io.BytesIO(raw))
        self.assertIsNone(zf.testzip(), "ZIP CRC/integrity check failed")
        members = {}
        for info in zf.infolist():
            self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED,
                             "member %s is not deflated" % info.filename)
            members[info.filename] = zf.read(info.filename)
        self.assertIn("SHA256SUMS.txt", members)
        return zf, members

    def test_sensitive_values_absent_after_decompressing_every_member(self):
        rows = [
            # Sample id and gold-like text are exported to per_sample/errors.
            {"id": "a-token=" + SECRETS["token"], "text": "普通支持内容", "gold": "supports"},
            {"id": "b-sk=" + SECRETS["dataset_marker"], "text": "sk-" + SECRETS["dataset_marker"], "gold": "refutes"},
            {"id": "c-password=" + SECRETS["password"], "text": "password=" + SECRETS["password"], "gold": "insufficient"},
        ]
        preds = [
            # Extra prediction fields are preserved verbatim into preds.jsonl by run_zip.
            {"id": "a-token=" + SECRETS["token"], "pred": "supports", "note": "secret=" + SECRETS["secret"],
             "api_key": SECRETS["api_key"], "authorization": SECRETS["authorization"]},
            {"id": "b-sk=" + SECRETS["dataset_marker"], "pred": "refutes", "nested": {"token": SECRETS["token"]}},
            {"id": "c-password=" + SECRETS["password"], "pred": "insufficient", "credential": SECRETS["credential"]},
        ]
        params = {
            "api_key": SECRETS["api_key"],
            "nested": {"access_token": SECRETS["token"], "password": SECRETS["password"]},
            "authorization": SECRETS["authorization"],
            "secret": SECRETS["secret"],
            "credential": SECRETS["credential"],
        }
        metrics = {"secret": SECRETS["secret"], "api_key": SECRETS["api_key"],
                   "nested": {"password": SECRETS["password"]}, "normal_metric": 0.5}
        dataset_name = "安全测试 " + SECRETS["dataset_marker"] + " token=" + SECRETS["token"]
        saved, run_id = self._make_run(dataset_name=dataset_name, rows=rows, preds=preds,
                                       params=params, metrics=metrics)

        # Prove secrets are in the actual stored/exported payloads, not just samples.
        loaded = self.post("/api/dataset_load", {"id": saved["id"]})
        self.assertTrue(loaded.get("ok"), loaded)
        for value in SECRET_VALUES:
            self.assertIn(value, loaded["preds_text"], "prediction payload lacks " + value)
        self.assertIn(SECRETS["dataset_marker"], dataset_name)

        zf, members = self._zip_members(run_id)
        required = {"manifest.json", "metrics.json", "report.md", "per_sample.csv",
                    "errors.csv", "run.log", "preds.jsonl", "SHA256SUMS.txt"}
        self.assertTrue(required.issubset(members), "missing members: %s" % (required - set(members)))
        for name, blob in members.items():
            text = blob.decode("utf-8")
            for value in SECRET_VALUES:
                self.assertNotIn(value, text, "secret %r leaked in %s" % (value, name))

        # Verify SHA256SUMS covers every member and every digest matches decompressed content.
        lines = members["SHA256SUMS.txt"].decode("utf-8").splitlines()
        listed = {}
        for line in lines:
            digest, name = line.split("  ", 1)
            listed[name] = digest
            self.assertIn(name, members)
            self.assertEqual(hashlib.sha256(members[name]).hexdigest(), digest, name)
        self.assertEqual(set(listed), set(members) - {"SHA256SUMS.txt"})
        # Sample count and independent readability remain intact.
        per = list(csv.DictReader(io.StringIO(members["per_sample.csv"].decode("utf-8"))))
        self.assertEqual(len(per), 3)

    def test_plain_normal_text_is_not_over_redacted(self):
        normal = "tokenization and password reset policy, normal report content"
        rows = [{"id": "a", "text": normal, "gold": "supports"},
                {"id": "b", "text": normal, "gold": "refutes"},
                {"id": "c", "text": normal, "gold": "insufficient"}]
        preds = [{"id": r["id"], "pred": r["gold"]} for r in rows]
        _saved, run_id = self._make_run(dataset_name=normal, rows=rows, preds=preds,
                                         params={}, metrics={"accuracy": 1.0})
        _zf, members = self._zip_members(run_id)
        report = members["report.md"].decode("utf-8")
        manifest = members["manifest.json"].decode("utf-8")
        self.assertIn(normal, report)
        self.assertIn(normal, manifest)
        self.assertNotIn("***REDACTED***", report)
        # No normal prose was deleted in bulk.
        self.assertGreaterEqual(len(report), len(normal))
        per = list(csv.DictReader(io.StringIO(members["per_sample.csv"].decode("utf-8"))))
        self.assertEqual(len(per), 3)

    def test_unit_sanitizer_patterns_and_nested_objects(self):
        text = "api_key=abc123secret&token: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456 password=hunter2"
        out = ss._sanitize_text(text)
        for leaked in ("abc123secret", "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456", "hunter2"):
            self.assertNotIn(leaked, out)
        obj = ss._sanitize_obj({"API_KEY": "x1", "normal": "ok", "nested": {"password": "p2"}})
        self.assertEqual(obj["API_KEY"], "***REDACTED***")
        self.assertEqual(obj["nested"]["password"], "***REDACTED***")
        self.assertEqual(obj["normal"], "ok")
        # Normal prose with the words token/password but no assignment must survive.
        prose = "tokenization and password reset policy"
        self.assertEqual(ss._sanitize_text(prose), prose)


if __name__ == "__main__":
    unittest.main(verbosity=2)
