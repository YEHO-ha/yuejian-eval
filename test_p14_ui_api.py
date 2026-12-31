# -*- coding: utf-8 -*-
"""P14 API/UI integration: import upload -> run -> diagnostics -> review -> claim."""
import json
import os
import tempfile
import threading
import unittest
import urllib.request

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False)


class P14ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._old_ws = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")
        self.root = self.tmp.name
        cfg = {"models": {}, "datasets": {}, "allowed_roots": [self.root],
               "data_roots": [self.root], "runs_root": os.path.join(self.root, "runs")}
        self.cfg = os.path.join(self.root, "config.json")
        write_json(self.cfg, cfg)
        os.environ["YJ_AGENT_CONFIG"] = self.cfg
        ss._HTML = STUDIO_HTML
        self.httpd = ss.ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.rows = [
            {"id": "1", "claim": "某公司2023年营收增长10%。", "evidence": "某公司2023年营收增长10%。", "gold": "supports"},
            {"id": "2", "claim": "某公司2023年营收增长10%。", "evidence": "某公司2023年营收增长9%。", "gold": "refutes"},
            {"id": "3", "claim": "某公司2024年营收增长10%。", "evidence": "某公司2024年营收增长10%。", "gold": "supports"},
        ]

    def tearDown(self):
        self.httpd.shutdown(); self.httpd.server_close()
        os.environ.pop("YJ_AGENT_CONFIG", None)
        if self._old_ws is None:
            os.environ.pop("YJ_WORKSPACE", None)
        else:
            os.environ["YJ_WORKSPACE"] = self._old_ws

    def _post_json(self, path, obj):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                     data=json.dumps(obj).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))

    def _post_bytes(self, path, data):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data,
                                     headers={"Content-Type": "application/octet-stream"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))

    def _get(self, path):
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (self.port, path), timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_full_p14_flow_over_http(self):
        raw = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in self.rows).encode("utf-8")
        up = self._post_bytes("/api/agent/imports/dataset?alias=mydata&filename=mydata.jsonl", raw)
        self.assertTrue(up["ok"])
        self.assertEqual(up["dataset"]["n_rows"], 3)

        preds = "".join(json.dumps({"id": r["id"], "prediction": r["gold"]}, ensure_ascii=False) + "\n"
                        for r in self.rows).encode("utf-8")
        p = self._post_bytes("/api/agent/imports/predictions?alias=mypred&dataset=mydata&filename=mypred.jsonl", preds)
        self.assertTrue(p["ok"])
        self.assertEqual(p["prediction"]["coverage"], 1.0)

        run = self._post_json("/api/agent/workbench/run", {"prediction_alias": "mypred", "dataset": "mydata",
                                                           "model_name": "mypred"})
        self.assertTrue(run["ok"])
        run_dir = run["result"]["run_dir"]
        self.assertTrue(os.path.isfile(os.path.join(run_dir, "run.json")))

        diag = self._post_json("/api/agent/model-diagnostics", {"run_ids": [run_dir]})
        self.assertTrue(diag["ok"])
        self.assertEqual(diag["report"]["models"][0]["n_rows"], 3)

        data_report = self._post_json("/api/agent/data-diagnostics", {"dataset": "mydata", "dataset_id": "mydata"})
        self.assertTrue(data_report["ok"])
        self.assertEqual(data_report["report"]["schema"], "yuejian.data_diagnostics.v1")
        self.assertTrue(data_report["report"]["review_queue"]["export_path"])

        reviews = self._get("/api/agent/review?dataset_id=mydata")
        self.assertTrue(reviews["ok"])
        self.assertTrue(reviews["items"])
        rid = reviews["items"][0]["review_id"]
        decided = self._post_json("/api/agent/review/decision", {"review_id": rid, "status": "confirmed", "note": "ok"})
        self.assertTrue(decided["ok"])
        self.assertEqual(decided["decision"]["status"], "confirmed")

        claim = self._post_json("/api/agent/claim-check", {
            "answer": "某公司2023年营收增长10%。", "evidence": "某公司2023年营收增长9%。"})
        self.assertTrue(claim["ok"])
        self.assertEqual(claim["report"]["claims"][0]["verdict"], "refutes")

        batch = self._post_json("/api/agent/claim-eval", {"batch": [
            {"id": "1", "answer": "某公司2023年营收增长10%。", "evidence": "某公司2023年营收增长10%。"}]})
        self.assertTrue(batch["ok"])
        self.assertEqual(batch["report"]["offset_integrity"], 1.0)

    def test_ui_contains_p14_workbench_and_claim_language(self):
        self.assertIn("p14HomeCard", STUDIO_HTML)
        self.assertIn("上传数据集", STUDIO_HTML)
        self.assertIn("声明级核验", STUDIO_HTML)
        self.assertIn("answer_level", STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()
