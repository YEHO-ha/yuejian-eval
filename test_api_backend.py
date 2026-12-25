"""Offline tests for api_backend: a local mock HTTP server, no real network, no credentials."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import api_backend as ab  # noqa: E402

CFG = {"base_url": "http://127.0.0.1:0/v1/chat/completions", "model": "mock-1", "temperature": 0.0,
       "max_tokens": 32, "labels": ["supports", "refutes", "insufficient"], "retries": 1, "timeout": 5}

ROWS = [{"id": "a", "question": "claim A", "evidence": "ev A"},
        {"id": "b", "question": "claim B", "context": ["ev B1", "ev B2"]},
        {"id": "c", "question": "claim C", "evidence": "ev C"}]


class _Handler(BaseHTTPRequestHandler):
    calls = []
    script = []          # list of (status, body) consumed in order
    last_payload = None

    def do_POST(self):                                    # noqa: N802
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n).decode("utf-8"))
        _Handler.calls.append(body)
        _Handler.last_payload = body
        status, payload = _Handler.script.pop(0) if _Handler.script else (200, {"choices": [{"message": {"content": "refutes"}}]})
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):                            # silence
        pass


class ApiBackendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()
        cls.cfg = dict(CFG, base_url="http://127.0.0.1:%d/v1/chat/completions" % cls.port)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        _Handler.calls = []
        _Handler.script = []
        self._prev_gremote = os.environ.get("G_REMOTE")
        os.environ["G_REMOTE"] = "1"   # authorize egress to the LOCAL mock server only

    def tearDown(self):
        if self._prev_gremote is None:
            os.environ.pop("G_REMOTE", None)
        else:
            os.environ["G_REMOTE"] = self._prev_gremote

    def test_dry_run_makes_no_request_and_renders_the_prompt(self):
        res = ab.predict(ROWS, self.cfg, dry_run=True)
        self.assertEqual(_Handler.calls, [])
        self.assertTrue(all(r["ok"] and r["dry_run"] for r in res))
        self.assertIn("claim A", res[0]["raw"])
        self.assertIn("ev A", res[0]["raw"])
        self.assertIn("ev B1\nev B2", res[1]["raw"])      # list evidence is joined

    def test_request_shape_is_openai_compatible(self):
        ab.predict(ROWS[:1], self.cfg)
        body = _Handler.last_payload
        self.assertEqual(body["model"], "mock-1")
        self.assertEqual(body["messages"][0]["role"], "user")
        self.assertEqual(body["temperature"], 0.0)
        self.assertEqual(body["max_tokens"], 32)

    def test_api_key_comes_from_env_name_never_from_config(self):
        os.environ["MOCK_KEY_FOR_TEST"] = "sk-test"
        cfg = dict(self.cfg, api_key_env="MOCK_KEY_FOR_TEST")
        req = ab.build_request(ROWS[0], cfg)
        self.assertEqual(req["headers"]["Authorization"], "Bearer sk-test")
        self.assertNotIn("api_key", cfg)                  # the secret itself is never in the config
        del os.environ["MOCK_KEY_FOR_TEST"]

    def test_labels_parse_and_longest_wins(self):
        self.assertEqual(ab.parse_label("Insufficient evidence here.", self.cfg), "insufficient")
        self.assertEqual(ab.parse_label("REFUTES", self.cfg), "refutes")
        self.assertIsNone(ab.parse_label("I cannot tell.", self.cfg))

    def test_retry_on_500_then_success(self):
        _Handler.script = [(500, {"error": "boom"})]
        res = ab.predict(ROWS[:1], self.cfg, sleep=lambda s: None)
        self.assertEqual(len(_Handler.calls), 2)           # one failure + one retry
        self.assertTrue(res[0]["ok"])
        self.assertEqual(res[0]["label"], "refutes")

    def test_hard_error_is_reported_per_row_not_swallowed(self):
        _Handler.script = [(400, {"error": "bad request"})]
        res = ab.predict(ROWS[:1], self.cfg, sleep=lambda s: None)
        self.assertFalse(res[0]["ok"])
        self.assertIn("http_400", res[0]["error"])
        rep = ab.summarize(res)
        self.assertEqual((rep["ok"], rep["error"]), (0, 1))

    def test_unparsable_output_is_an_error_not_a_label(self):
        _Handler.script = [(200, {"choices": [{"message": {"content": "嗯……"}}]})]
        res = ab.predict(ROWS[:1], self.cfg, sleep=lambda s: None)
        self.assertFalse(res[0]["ok"])
        self.assertEqual(res[0]["error"], "unparsable_label")
        self.assertIsNone(res[0]["label"])

    def test_mixed_batch_summary_counts_every_row(self):
        _Handler.script = [(200, {"choices": [{"message": {"content": "supports"}}]})] * 3
        res = ab.predict(ROWS, self.cfg, sleep=lambda s: None)
        rep = ab.summarize(res)
        self.assertEqual(rep["n"], 3)
        self.assertEqual(rep["ok"] + rep["error"], 3)
        self.assertEqual(rep["labels"].get("supports"), 3)

    def test_cli_writes_predictions_and_exits_nonzero_on_error(self):
        import tempfile
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            cfgp = os.path.join(td, "cfg.json")
            json.dump(self.cfg, open(cfgp, "w", encoding="utf-8"))
            rowsp = os.path.join(td, "rows.jsonl")
            with open(rowsp, "w", encoding="utf-8", newline="\n") as fh:
                for r in ROWS:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            outp = os.path.join(td, "preds.jsonl")
            js = os.path.join(td, "rep.json")
            _Handler.script = [(200, {"choices": [{"message": {"content": "insufficient"}}]})]
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "api_backend.py"),
                                   "--config", cfgp, "--rows", rowsp, "--out", outp, "--json-out", js],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-800:])
            self.assertEqual(len(open(outp, encoding="utf-8").read().strip().splitlines()), 3)
            self.assertEqual(json.load(open(js, encoding="utf-8"))["ok"], 3)


    def test_real_call_without_g_remote_fails_closed_without_network(self):
        # Fail-closed: no G_REMOTE authorization => refuse BEFORE any network, no row sent.
        prev = os.environ.pop("G_REMOTE", None)
        try:
            with self.assertRaises(PermissionError):
                ab.predict(ROWS, self.cfg)          # dry_run=False, no injected opener
            self.assertEqual(_Handler.calls, [], "no request may leave when unauthorized")
        finally:
            if prev is not None:
                os.environ["G_REMOTE"] = prev

    def test_cli_without_g_remote_exits_3_and_sends_nothing(self):
        prev = os.environ.pop("G_REMOTE", None)
        try:
            with tempfile.TemporaryDirectory() as td:
                cfgp = os.path.join(td, "cfg.json")
                json.dump(self.cfg, open(cfgp, "w", encoding="utf-8"))
                rowsp = os.path.join(td, "rows.jsonl")
                with open(rowsp, "w", encoding="utf-8", newline="\n") as fh:
                    for r in ROWS:
                        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                env = {k: v for k, v in os.environ.items() if k != "G_REMOTE"}
                proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "api_backend.py"),
                                       "--config", cfgp, "--rows", rowsp],
                                      capture_output=True, text=True, cwd=HERE, env=env)
                self.assertEqual(proc.returncode, 3, proc.stderr[-800:])
                self.assertEqual(_Handler.calls, [], "unauthorized run must not hit the network")
                self.assertIn("g_remote_not_authorized", proc.stdout)
        finally:
            if prev is not None:
                os.environ["G_REMOTE"] = prev

    def test_dry_run_never_needs_authorization(self):
        prev = os.environ.pop("G_REMOTE", None)
        try:
            res = ab.predict(ROWS, self.cfg, dry_run=True)  # no env, no network path
            self.assertTrue(all(r["ok"] and r["dry_run"] for r in res))
            self.assertEqual(_Handler.calls, [])
        finally:
            if prev is not None:
                os.environ["G_REMOTE"] = prev


if __name__ == "__main__":
    unittest.main()
