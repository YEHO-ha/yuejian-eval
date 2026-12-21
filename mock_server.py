"""Tiny loopback mock of an OpenAI-compatible chat endpoint for offline tests.

Never binds to a non-loopback address. Not a real model; returns canned JSON.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            record = json.loads(raw.decode("utf-8"))
        except Exception:
            record = {"_raw": raw.decode("utf-8", "replace")}
        record["_path"] = self.path
        record["_headers"] = {k: v for k, v in self.headers.items()}
        self.server.requests.append(record)
        mode = self.server.mode
        if mode == "invalid_400":
            self.send_response(400)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if mode == "bad_json":
            self._send({"choices": [{"message": {"content": "not json at all"}}]})
            return
        if mode == "no_localization":
            content = json.dumps({"relation": "supports", "evidence_ids": ["E1"],
                                  "spans": [], "reason": "ok"})
            self._send({"choices": [{"message": {"content": content}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5}})
            return
        if mode == "insufficient_all":
            content = json.dumps({"relation": "insufficient", "evidence_ids": [],
                                  "spans": [], "reason": "need more evidence"})
            self._send({"choices": [{"message": {"content": content}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 4}})
            return
        # default: valid refutes with a span
        content = json.dumps({"relation": "refutes", "evidence_ids": ["E1"],
                              "spans": [{"text": "三点"}], "reason": "conflict"})
        self._send({"choices": [{"message": {"content": content}}],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 8}})

    def _send(self, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class MockServer(HTTPServer):
    def __init__(self, mode="valid"):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.mode = mode
        self.requests = []


def start(mode="valid"):
    """Start a mock server on an ephemeral loopback port. Returns (server, thread, base_url)."""
    server = MockServer(mode)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    return server, thread, "http://%s:%d" % (host, port)
