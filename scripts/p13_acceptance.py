# -*- coding: utf-8 -*-
"""P13-05: repeatable real acceptance through the installed Studio UI.

This script starts the real local Studio server, drives Chrome clicks, and
records the actual reports.  It never substitutes a mock API for the UI flow.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.ui_click_acceptance import run as run_browser


def _wait(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("server did not become ready: %s" % url)


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8901)
    ap.add_argument("--chrome", default=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    ap.add_argument("--server-python", default=sys.executable,
                    help="Python interpreter that owns the installed Studio package")
    ap.add_argument("--server-cwd", default=ROOT,
                    help="Working directory for the Studio process; use a non-source dir for wheel acceptance")
    ap.add_argument("--model-runs", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--reliability-run", required=True)
    ap.add_argument("--reliability-span-run", default=None)
    args = ap.parse_args(argv)
    args.out = os.path.abspath(args.out)
    args.config = os.path.abspath(args.config)
    model_runs = [os.path.abspath(p.strip()) for p in args.model_runs.split(",") if p.strip()]
    reliability_run = os.path.abspath(args.reliability_run)
    reliability_span_run = os.path.abspath(args.reliability_span_run) if args.reliability_span_run else None
    os.makedirs(args.out, exist_ok=True)
    env = dict(os.environ)
    env["YJ_AGENT_CONFIG"] = args.config
    env["PYTHONIOENCODING"] = "utf-8"
    server = subprocess.Popen([args.server_python, "-m", "agent.studio_server", "--port", str(args.port), "--no-open"],
                              cwd=args.server_cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = "http://127.0.0.1:%d" % args.port
    result = {"schema": "yuejian.p13_acceptance.v1", "status": "FAILED"}
    try:
        _wait(base + "/api/agent/bootstrap")
        trace = run_browser(base, os.path.join(args.out, "screenshots"), args.chrome,
                            ",".join(model_runs), args.dataset, reliability_run,
                            reliability_span_run)
        result["ui_trace"] = trace
        result["model_diagnostics"] = _post(base + "/api/agent/model-diagnostics",
                                            {"run_dirs": model_runs})["report"]
        data = _post(base + "/api/agent/data-diagnostics", {"dataset": args.dataset})["report"]
        result["data_diagnostics"] = data
        result["reliability"] = _post(base + "/api/agent/reliability",
                                      {"run_dir": reliability_run,
                                       "span_run": reliability_span_run})["report"]
        result["status"] = "COMPLETED"
    except Exception as exc:
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
    finally:
        try:
            server.terminate(); server.wait(timeout=10)
        except Exception:
            server.kill()
    with open(os.path.join(args.out, "acceptance.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"status": result["status"], "out": os.path.abspath(args.out),
                      "error": result.get("error")}, ensure_ascii=False))
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
