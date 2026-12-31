# -*- coding: utf-8 -*-
"""Portable P15 HTTP/API check (Windows and Linux), no browser required."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False)


def post_json(port, path, obj):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path),
                                 data=json.dumps(obj).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))


def post_bytes(port, path, data):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data,
                                 headers={"Content-Type": "application/octet-stream"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))


def get(port, path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def run():
    tmp = tempfile.TemporaryDirectory()
    root = tmp.name
    os.environ["YJ_WORKSPACE"] = os.path.join(root, "ws")
    cfg = {"models": {}, "datasets": {}, "allowed_roots": [root], "data_roots": [root],
           "runs_root": os.path.join(root, "runs")}
    cfg_path = os.path.join(root, "config.json")
    write_json(cfg_path, cfg)
    os.environ["YJ_AGENT_CONFIG"] = cfg_path
    ss._HTML = STUDIO_HTML
    httpd = ss.ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    out = {"schema": "yuejian.p15_http_check.v1", "status": "FAILED", "steps": []}
    try:
        b = get(port, "/api/agent/bootstrap")
        out["steps"].append({"step": "bootstrap", "version": b.get("version"),
                             "datasets": len(b.get("datasets") or [])})
        rows = [
            {"id": "1", "claim": "某市2023年增长6.8%。", "evidence": "某市2023年增长6.8%。", "gold": "supports"},
            {"id": "2", "claim": "某市2023年增长6.8%。", "evidence": "某市2023年增长9.9%。", "gold": "refutes"},
            {"id": "3", "claim": "某公司收入增长。", "evidence": "公司披露收入增长，未给出具体增速。", "gold": "insufficient"},
        ]
        raw = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        up = post_bytes(port, "/api/agent/imports/dataset?alias=demo&filename=demo.jsonl", raw)
        out["steps"].append({"step": "dataset_import", "n_rows": up["dataset"]["n_rows"]})
        preds = "".join(json.dumps({"id": r["id"], "prediction": "supports", "confidence": 0.9},
                                   ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        p = post_bytes(port, "/api/agent/imports/predictions?alias=p&dataset=demo&filename=p.jsonl", preds)
        out["steps"].append({"step": "prediction_import", "coverage": p["prediction"]["coverage"]})
        run = post_json(port, "/api/agent/workbench/run", {"prediction_alias": "p", "dataset": "demo"})
        out["steps"].append({"step": "workbench_run", "metrics": run["result"]["record"]["metrics"]})
        diag = post_json(port, "/api/agent/model-diagnostics", {"run_ids": [run["result"]["run_dir"]]})
        out["steps"].append({"step": "model_diagnostics", "n_rows": diag["report"]["models"][0]["n_rows"],
                             "coverage": diag["report"]["models"][0].get("overall", {}).get("coverage")})
        data = post_json(port, "/api/agent/data-diagnostics", {"dataset": "demo", "dataset_id": "demo", "scan_mode": "quick"})
        out["steps"].append({"step": "data_diagnostics", "schema": data["report"]["schema"],
                             "review_n": data["report"]["review_queue"]["total"],
                             "scan": data["report"]["audit"]["scan"]})
        review = get(port, "/api/agent/review?dataset_id=demo&page=1&page_size=2")
        out["steps"].append({"step": "review_queue", "n": len(review["items"]), "total": review.get("total")})
        claim = post_json(port, "/api/agent/claim-check", {"answer": "某公司2023年营业收入同比增长6.8%。",
                                                           "evidence": "公司发布年度报告，营业收入保持增长。"})
        out["steps"].append({"step": "claim_check", "verdict": claim["report"]["claims"][0]["verdict"],
                             "actual_method": claim["report"]["claims"][0].get("actual_method")})
        yj = get(port, "/api/agent/yuejian/status")
        out["steps"].append({"step": "yuejian_status", "overall": yj["status"]["overall_status"],
                             "stages": len(yj["status"]["stages"])})
        yjrun = post_json(port, "/api/agent/yuejian/run", {
            "claim": "某公司2023年营业收入同比增长6.8%。",
            "evidence": "公司发布年度报告，营业收入保持增长，未披露具体增速。",
            "use_model": False})
        out["steps"].append({"step": "yuejian_run", "verdict": yjrun["report"]["verdict"],
                             "actual_method": yjrun["report"]["actual_method"],
                             "model_status": yjrun["report"]["model_status"]})
        row = get(port, "/api/agent/dataset-row?dataset_id=demo&row_index=0")
        out["steps"].append({"step": "dataset_row", "row_id": row["row"].get("id")})
        out["status"] = "COMPLETED"
    finally:
        httpd.shutdown(); httpd.server_close()
        out["workspace"] = os.environ.get("YJ_WORKSPACE")
        tmp.cleanup()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    result = run()
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"status": result["status"], "steps": [x["step"] for x in result["steps"]]}, ensure_ascii=False))
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
