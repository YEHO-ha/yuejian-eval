# -*- coding: utf-8 -*-
"""P13 API surface tests: the three core reports are reachable over HTTP."""
import json
import os
import tempfile
import threading
import unittest
import urllib.request

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False)


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class P13ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        data = os.path.join(root, "data.jsonl")
        _write_jsonl(data, [
            {"id": "1", "claim": "c1", "evidence": "e1", "gold": "supports"},
            {"id": "2", "claim": "c2", "evidence": "e2", "gold": "refutes"},
        ])
        run_a = os.path.join(root, "run_a"); os.makedirs(run_a)
        _write_json(os.path.join(run_a, "run.json"), {"run_id": "a", "model": {"name": "A"},
                                                       "dataset": data, "kind": "classification"})
        _write_jsonl(os.path.join(run_a, "predictions.jsonl"), [
            {"id": "1", "gold": "supports", "prediction": "supports", "confidence": 0.99},
            {"id": "2", "gold": "refutes", "prediction": "supports", "confidence": 0.95},
        ])
        run_b = os.path.join(root, "run_b"); os.makedirs(run_b)
        _write_json(os.path.join(run_b, "run.json"), {"run_id": "b", "model": {"name": "B"},
                                                       "dataset": data, "kind": "classification"})
        _write_jsonl(os.path.join(run_b, "predictions.jsonl"), [
            {"id": "1", "gold": "supports", "prediction": "refutes", "confidence": 0.80},
            {"id": "2", "gold": "refutes", "prediction": "refutes", "confidence": 0.90},
        ])
        span_run = os.path.join(root, "span_run"); os.makedirs(span_run)
        _write_json(os.path.join(span_run, "run.json"), {"run_id": "s", "kind": "character_span",
                                                          "model": {"name": "S"}, "n_rows": 2,
                                                          "metrics": {"char_f1": 0.5}})
        cfg = {"models": {}, "datasets": {"d": data}, "allowed_roots": [root],
               "data_roots": [root], "runs_root": os.path.join(root, "runs")}
        self.cfg = os.path.join(root, "config.json"); _write_json(self.cfg, cfg)
        os.environ["YJ_AGENT_CONFIG"] = self.cfg
        ss._HTML = STUDIO_HTML
        self.httpd = ss.ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()
        self.run_a, self.run_b, self.span_run = run_a, run_b, span_run

    def tearDown(self):
        self.httpd.shutdown(); self.httpd.server_close()
        os.environ.pop("YJ_AGENT_CONFIG", None)

    def _post(self, path, obj):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                     data=json.dumps(obj).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_model_diag_endpoint(self):
        r = self._post("/api/agent/model-diagnostics", {"run_dirs": [self.run_a, self.run_b]})
        self.assertTrue(r["ok"])
        self.assertEqual(r["report"]["paired"]["n"], 2)

    def test_data_diag_and_versions(self):
        r = self._post("/api/agent/data-diagnostics", {"dataset": "d"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["report"]["schema"], "yuejian.data_diagnostics.v1")
        self.assertTrue(r["report"]["review_queue"]["export_path"])
        req = urllib.request.Request("http://127.0.0.1:%d/api/agent/data-versions" % self.port)
        with urllib.request.urlopen(req, timeout=10) as resp:
            versions = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(versions["ok"])

    def test_reliability_endpoint(self):
        r = self._post("/api/agent/reliability", {"run_dir": self.span_run})
        self.assertTrue(r["ok"])
        self.assertEqual(r["report"]["character_level"]["status"], "COMPLETED")


if __name__ == "__main__":
    unittest.main()
