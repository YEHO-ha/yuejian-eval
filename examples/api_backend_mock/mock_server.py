# -*- coding: utf-8 -*-
"""Minimal OpenAI-compatible /v1/chat/completions mock server (localhost only).

Demonstrates that tools/api_backend.py can talk to ANY OpenAI-compatible endpoint over REAL HTTP
(not just --dry-run). Decision rule is intentionally trivial; this is a transport/integration test,
NOT a model.
  - body containing "[[500]]"      -> HTTP 500 (exercises retry-then-error path)
  - body containing "[[garbage]]"  -> content with no label (exercises unparsable_label path)
  - evidence contains "not "       -> "refutes"
  - evidence non-empty             -> "supports"
  - otherwise                      -> "insufficient"
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _decide(text):
    if "EVIDENCE:" in text:
        ev = text.split("EVIDENCE:", 1)[1]
    else:
        ev = text
    ev = ev.split("ANSWER:")[0]   # drop the prompt tail so empty evidence reads as truly empty
    ev = ev.strip()
    if "not " in ev.lower():
        return "refutes"
    if ev:
        return "supports"
    return "insufficient"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n).decode("utf-8", "replace")
        try:
            body = json.loads(raw)
            content = body["messages"][0]["content"]
        except Exception:
            content = raw
        if "[[500]]" in content:
            self.send_response(500); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(b'{"error":"mock 500"}'); return
        if "[[garbage]]" in content:
            answer = "I am unable to comply."   # no label word -> unparsable
        else:
            answer = _decide(content)
        resp = {"id": "mock-1", "object": "chat.completion",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}]}
        out = json.dumps(resp).encode("utf-8")
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)


def serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    return srv, srv.server_address[1]
