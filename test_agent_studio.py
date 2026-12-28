# -*- coding: utf-8 -*-
import json
import os
import tempfile
import threading
import unittest
import urllib.request

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


def _config(root):
    model = os.path.join(root, "models", "m1")
    data = os.path.join(root, "data", "d.jsonl")
    os.makedirs(model); os.makedirs(os.path.dirname(data))
    with open(os.path.join(model, "model.safetensors"), "wb") as fh:
        fh.write(b"w")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('{"id":"1","claim":"c","evidence":"e","gold":"supports"}\n')
    cfg = {"models": {"m1": {"path": model, "task": "relation_eval", "family": "m1",
                              "weights": {"model.safetensors": "0" * 64},
                              "authorization": {"approved": True, "scope": "local_evaluation"}}},
           "datasets": {"dev": data}, "allowed_roots": [root], "data_roots": [root],
           "runs_root": os.path.join(root, "runs")}
    path = os.path.join(root, "config.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh)
    return path


class AgentStudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = _config(self.tmp.name)
        os.environ["YJ_AGENT_CONFIG"] = self.cfg
        ss._HTML = STUDIO_HTML
        self.httpd = ss.ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def tearDown(self):
        self.httpd.shutdown(); self.httpd.server_close()
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def _get(self, path):
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (self.port, path), timeout=5) as r:
            return r.read().decode("utf-8")

    def _post(self, path, obj):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                     data=json.dumps(obj).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_ui_is_real_interactive_surface(self):
        html = self._get("/")
        for needle in ("Agent Studio", "生成计划", "批准并运行", "运行历史", "report", "span"):
            self.assertIn(needle, html)
        self.assertIn("fetch(", html)
        self.assertNotIn("cdn.", html)

    def test_bootstrap_and_plan(self):
        b = json.loads(self._get("/api/agent/bootstrap"))
        self.assertTrue(b["ok"])
        self.assertEqual(b["models"][0]["alias"], "m1")
        p = self._post("/api/agent/plan", {"text": "用 m1 在 dev 上做三态评测", "planner": "rule",
                                           "model_id": "m1", "dataset": "dev"})
        self.assertTrue(p["ok"])
        self.assertEqual(p["plan"]["task"], "relation_eval")
        self.assertTrue(p["plan"]["steps"])
        self.assertEqual(p["plan"]["planner"]["kind"], "rule")

    def test_history_endpoint(self):
        h = json.loads(self._get("/api/agent/history"))
        self.assertTrue(h["ok"])
        self.assertEqual(h["runs"], [])


if __name__ == "__main__":
    unittest.main()
