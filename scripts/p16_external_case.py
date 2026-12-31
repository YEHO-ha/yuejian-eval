# -*- coding: utf-8 -*-
"""P16-03 external RAGTruth case through the real local HTTP API.

The script imports an external dataset and two external prediction files into a
fresh isolated workspace, runs model diagnostics / data diagnostics / reliability
and exports the review queue and a JSON report.  It does not use YueJian model
weights or YueJian internal dataset aliases.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import urllib.request

try:
    import agent  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


def _write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _get(port, path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=120) as r:
        body = r.read().decode("utf-8")
        try:
            return json.loads(body)
        except ValueError:
            return body


def _post_json(port, path, obj):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path),
                                 data=json.dumps(obj).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def _post_bytes(port, path, data):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data,
                                 headers={"Content-Type": "application/octet-stream"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def run(args):
    tmp = tempfile.TemporaryDirectory()
    root = tmp.name
    ws = os.path.join(root, "ws")
    os.environ["YJ_WORKSPACE"] = ws
    cfg = {"models": {}, "datasets": {}, "allowed_roots": [root], "data_roots": [root],
           "runs_root": os.path.join(root, "runs")}
    cfg_path = os.path.join(root, "config.json")
    _write_json(cfg_path, cfg)
    os.environ["YJ_AGENT_CONFIG"] = cfg_path
    ss._HTML = STUDIO_HTML
    httpd = ss.ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    out = {"schema": "yuejian.p16.external_case.v1", "status": "FAILED", "steps": []}
    try:
        boot = _get(port, "/api/agent/bootstrap")
        out["steps"].append({"step": "bootstrap", "version": boot.get("version")})

        dataset = open(args.dataset, "rb").read()
        ds = _post_bytes(port, "/api/agent/imports/dataset?alias=ragtruth200&filename=dataset_200.jsonl", dataset)
        out["steps"].append({"step": "dataset_import", "n_rows": ds["dataset"]["n_rows"],
                             "roles": ds["dataset"].get("roles")})

        runs = []
        for alias, path in (("ragtruth_factcg", args.pred_factcg),
                            ("ragtruth_lettuce_v2", args.pred_lettuce_v2)):
            raw = open(path, "rb").read()
            p = _post_bytes(port, "/api/agent/imports/predictions?alias=%s&dataset=ragtruth200&filename=%s.jsonl" % (alias, alias), raw)
            out["steps"].append({"step": "prediction_import", "alias": alias,
                                 "coverage": p["prediction"].get("coverage"),
                                 "n_overlap": p["prediction"].get("n_overlap"),
                                 "alignment_status": p["prediction"].get("alignment_status")})
            run = _post_json(port, "/api/agent/workbench/run", {"prediction_alias": alias, "dataset": "ragtruth200"})
            runs.append({"alias": alias, "run_dir": run["result"]["run_dir"],
                         "metrics": run["result"]["record"].get("metrics")})
            out["steps"].append({"step": "workbench_run", "alias": alias,
                                 "metrics": run["result"]["record"].get("metrics")})
        diag = _post_json(port, "/api/agent/model-diagnostics",
                          {"run_ids": [r["run_dir"] for r in runs]})
        out["steps"].append({"step": "model_diagnostics", "models": [
            {"model": m.get("model"), "n": m.get("n_rows"), "metrics": m.get("overall") or m.get("metrics")}
            for m in (diag.get("report") or {}).get("models", [])]})

        data = _post_json(port, "/api/agent/data-diagnostics",
                          {"dataset": "ragtruth200", "dataset_id": "ragtruth200", "scan_mode": "quick"})
        drep = data.get("report") or {}
        out["steps"].append({"step": "data_diagnostics", "schema": drep.get("schema"),
                             "n_rows": drep.get("n_rows"),
                             "issues": (drep.get("review_queue") or {}).get("total"),
                             "export_path": (drep.get("review_queue") or {}).get("export_path")})

        review = _get(port, "/api/agent/review?dataset_id=ragtruth200&page=1&page_size=5")
        out["steps"].append({"step": "review_queue", "n": len(review.get("items") or []),
                             "total": review.get("total")})
        exported = _get(port, "/api/agent/review?dataset_id=ragtruth200&export=1")
        out["steps"].append({"step": "review_export", "export": exported.get("export")})

        # A real external claim/evidence pair, no model dir: this must expose the
        # rule method explicitly rather than pretend to be model probability.
        first = json.loads(open(args.dataset, encoding="utf-8").readline())
        claim = _post_json(port, "/api/agent/claim-check",
                           {"claim": first.get("claim"), "evidence": first.get("evidence")})
        crep = (claim.get("report") or {}).get("claims", [{}])[0]
        out["steps"].append({"step": "claim_check", "verdict": crep.get("verdict"),
                             "actual_method": crep.get("actual_method"),
                             "confidence": crep.get("confidence")})

        rel = _post_json(port, "/api/agent/reliability", {"run_dir": runs[0]["run_dir"]})
        rel_report = rel.get("report") or {}
        out["steps"].append({"step": "reliability", "keys": sorted(rel_report.keys())})
        report_path = os.path.join(args.report_dir, "external_reliability.json")
        _write_json(report_path, rel_report)
        out["steps"].append({"step": "report_export", "path": report_path})

        out["models"] = runs
        out["external_dataset"] = {"path": os.path.abspath(args.dataset),
                                   "rows": sum(1 for _ in open(args.dataset, encoding="utf-8"))}
        out["status"] = "COMPLETED"
    finally:
        httpd.shutdown()
        httpd.server_close()
        tmp.cleanup()
    _write_json(args.out, out)
    print(json.dumps({"status": out["status"], "steps": [x["step"] for x in out["steps"]],
                      "out": args.out}, ensure_ascii=False))
    return 0 if out["status"] == "COMPLETED" else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--pred-factcg", required=True)
    ap.add_argument("--pred-lettuce-v2", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report-dir", required=True)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
