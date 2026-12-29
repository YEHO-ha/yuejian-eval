# -*- coding: utf-8 -*-
"""Transport contract tests only.

These start a local fake HTTP server to exercise the OpenAI-compatible transport.
They are explicitly NOT real-LLM acceptance and must not be reported as one.
"""
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agent.llm_backend import OpenAICompatibleBackend


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        body = json.dumps({"choices": [{"message": {"content": "{\"ok\": true}"}}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class LLMBackendContractTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = "http://127.0.0.1:%d/v1/chat/completions" % self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        os.environ.pop("YJ_AGENT_ALLOW_LLM", None)

    def test_loopback_http_transport_parses_content(self):
        os.environ["YJ_AGENT_ALLOW_LLM"] = "1"
        backend = OpenAICompatibleBackend({"endpoint": self.endpoint, "model": "fake",
                                           "authorized": True, "timeout_seconds": 10})
        status = backend.status()
        self.assertTrue(status["available"])
        self.assertFalse(status["verified"])
        self.assertEqual(backend.complete("plan"), '{"ok": true}')

    def test_remote_endpoint_requires_remote_authorization(self):
        os.environ["YJ_AGENT_ALLOW_LLM"] = "1"
        backend = OpenAICompatibleBackend({"endpoint": "https://example.com/v1/chat/completions",
                                           "model": "x", "authorized": True,
                                           "remote_authorized": False})
        status = backend.status()
        self.assertFalse(status["available"])
        self.assertIn("remote_authorized", status["reason"])

    def test_no_env_gate_is_blocked(self):
        os.environ.pop("YJ_AGENT_ALLOW_LLM", None)
        backend = OpenAICompatibleBackend({"endpoint": self.endpoint, "model": "fake",
                                           "authorized": True})
        self.assertFalse(backend.status()["available"])


if __name__ == "__main__":
    unittest.main()
