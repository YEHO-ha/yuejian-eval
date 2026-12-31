# -*- coding: utf-8 -*-
"""P13-04: real browser click-through acceptance using Chrome DevTools Protocol.

Only the Python standard library is used.  It opens a headless Chrome page,
clicks the actual product entries, fills the real form fields, captures PNG
screenshots and writes a click trace.  If any step fails the tool exits non-zero
instead of reporting a visual pass.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class WS:
    def __init__(self, url):
        from urllib.parse import urlparse
        parsed = urlparse(url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=15)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: %s:%s\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
               % (parsed.path, parsed.hostname, parsed.port, key))
        self.sock.sendall(req.encode())
        data = b""
        while b"\r\n\r\n" not in data:
            data += self.sock.recv(4096)
        if b"101" not in data.split(b"\r\n")[0]:
            raise RuntimeError("websocket handshake failed: %r" % data[:200])
        self._id = 0

    def _send_text(self, text):
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126); header += n.to_bytes(2, "big")
        else:
            header.append(0x80 | 127); header += n.to_bytes(8, "big")
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise RuntimeError("websocket closed")
            buf += chunk
        return buf

    def _recv_text(self):
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = int.from_bytes(self._recv_exact(2), "big")
            elif length == 127:
                length = int.from_bytes(self._recv_exact(8), "big")
            payload = self._recv_exact(length)
            if opcode == 0x8:
                raise RuntimeError("websocket close frame")
            if opcode == 0x9:
                continue
            if opcode == 0x1:
                return payload.decode("utf-8", "replace")

    def call(self, method, params=None):
        self._id += 1
        msg = {"id": self._id, "method": method, "params": params or {}}
        self._send_text(json.dumps(msg))
        while True:
            text = self._recv_text()
            data = json.loads(text)
            if data.get("id") == self._id:
                return data
            # ignore events


def _http_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def _wait_chrome(port, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return _http_json("http://127.0.0.1:%d/json/list" % port)
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("Chrome DevTools endpoint did not become ready")


def _eval(ws, expr):
    result = ws.call("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                          "awaitPromise": True})
    if "exceptionDetails" in result.get("result", {}):
        raise RuntimeError("JS error: %s" % json.dumps(result["result"]["exceptionDetails"], ensure_ascii=False))
    return result.get("result", {}).get("result", {}).get("value")


def _shot(ws, path):
    data = ws.call("Page.captureScreenshot", {"format": "png"})["result"]["data"]
    with open(path, "wb") as fh:
        fh.write(base64.b64decode(data))
    return path


def run(base_url, out_dir, chrome, model_runs, dataset, reliability_run,
        reliability_span_run=None, timeout=90):
    os.makedirs(out_dir, exist_ok=True)
    port = _free_port()
    profile = tempfile.mkdtemp(prefix="yj_chrome_")
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run",
           "--no-default-browser-check", "--remote-debugging-port=%d" % port,
           "--user-data-dir=%s" % profile, "--window-size=1600,1000", "about:blank"]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trace = {"schema": "yuejian.ui_click_trace.v1", "base_url": base_url,
             "screenshots": [], "steps": []}
    try:
        pages = _wait_chrome(port)
        target = next((p for p in pages if p.get("type") == "page"), pages[0])
        ws = WS(target["webSocketDebuggerUrl"])
        ws.call("Page.enable"); ws.call("Runtime.enable")
        ws.call("Page.navigate", {"url": base_url})
        time.sleep(2.0)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "01_home.png")))
        trace["steps"].append({"step": "home", "page": _eval(ws, "document.querySelector('.page.active').id")})

        _eval(ws, "document.querySelector('[onclick*=\"model_diagnosis\"]').click()")
        time.sleep(0.5)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "02_model_entry.png")))
        _eval(ws, "document.querySelector('#diagRuns').value=%s" % json.dumps(model_runs))
        _eval(ws, "runModelDiagnostics()")
        time.sleep(3.0)
        trace["steps"].append({"step": "model_diagnostics",
                               "page": _eval(ws, "document.querySelector('.page.active').id"),
                               "result": _eval(ws, "document.querySelector('#modelDiagBox').innerText.slice(0,500)")})
        _eval(ws, "document.querySelector('#modelDiagBox').scrollIntoView({block:'center'})")
        time.sleep(0.2)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "03_model_diagnostics.png")))

        _eval(ws, "document.querySelector('[onclick*=\"data_diagnosis\"]').click()")
        time.sleep(0.5)
        _eval(ws, "document.querySelector('#dataDiagDataset').value=%s" % json.dumps(dataset))
        _eval(ws, "runDataDiagnostics()")
        time.sleep(3.0)
        trace["steps"].append({"step": "data_diagnostics",
                               "page": _eval(ws, "document.querySelector('.page.active').id"),
                               "result": _eval(ws, "document.querySelector('#dataDiagBox').innerText.slice(0,500)")})
        _eval(ws, "document.querySelector('#dataDiagBox').scrollIntoView({block:'center'})")
        time.sleep(0.2)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "04_data_diagnostics.png")))

        _eval(ws, "document.querySelector('[onclick*=\"reliability\"]').click()")
        time.sleep(0.5)
        _eval(ws, "document.querySelector('#relRun').value=%s" % json.dumps(reliability_run))
        _eval(ws, "document.querySelector('#relSpanRun').value=%s" % json.dumps(reliability_span_run or ""))
        _eval(ws, "runReliability()")
        time.sleep(2.0)
        trace["steps"].append({"step": "reliability",
                               "page": _eval(ws, "document.querySelector('.page.active').id"),
                               "result": _eval(ws, "document.querySelector('#relBox').innerText.slice(0,500)")})
        _eval(ws, "document.querySelector('#relBox').scrollIntoView({block:'center'})")
        time.sleep(0.2)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "05_reliability.png")))

        trace["status"] = "COMPLETED"
    except Exception as exc:
        trace["status"] = "FAILED"
        trace["error"] = "%s: %s" % (type(exc).__name__, exc)
    finally:
        try:
            proc.terminate(); proc.wait(timeout=5)
        except Exception:
            proc.kill()
    with open(os.path.join(out_dir, "click_trace.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(trace, fh, ensure_ascii=False, indent=2)
    if trace["status"] != "COMPLETED":
        raise RuntimeError(trace.get("error"))
    return trace


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8877")
    ap.add_argument("--out", required=True)
    ap.add_argument("--chrome", default=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    ap.add_argument("--model-runs", default="")
    ap.add_argument("--dataset", default="")
    ap.add_argument("--reliability-run", default="")
    ap.add_argument("--reliability-span-run", default="")
    args = ap.parse_args(argv)
    trace = run(args.base_url, args.out, args.chrome, args.model_runs, args.dataset,
                args.reliability_run, args.reliability_span_run)
    print(json.dumps(trace, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
